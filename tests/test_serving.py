import hashlib
import importlib.util
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if any(importlib.util.find_spec(name) is None for name in ("fastapi", "httpx")):
    raise unittest.SkipTest("FastAPI and HTTPX are required for serving HTTP tests")

from fastapi.testclient import TestClient

from reviewguard import api, serving


class ServingTests(unittest.TestCase):
    def test_missing_corrupt_and_incompatible_bundle(self):
        for defect in ("missing", "digest", "unloadable", "version", "labels"):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as directory:
                bundle = Path(directory)
                if defect != "missing":
                    payload = b"not a joblib pipeline"
                    versions = serving.runtime_versions()
                    if defect == "version":
                        versions["scikit-learn"] = "0"
                    manifest = {
                        "schema_version": 1, "model": serving.MODEL, "versions": versions,
                        "class_order": [0, 1], "labels": list(serving.LABELS), "calibration": None,
                        "pipeline_sha256": hashlib.sha256(payload).hexdigest(),
                    }
                    if defect == "digest":
                        manifest["pipeline_sha256"] = "0" * 64
                    if defect == "labels":
                        manifest["labels"].reverse()
                    (bundle / "manifest.json").write_text(json.dumps(manifest))
                    (bundle / "pipeline.joblib").write_bytes(payload)
                with patch.dict("os.environ", {"REVIEWGUARD_BUNDLE": directory}), TestClient(api.app) as client:
                    expected = {"code": "model_unavailable", "message": "Analysis is currently unavailable."}
                    for response in (client.get("/health"), client.post("/api/v1/analyze", json={"text": "Private fixture"})):
                        self.assertEqual(response.status_code, 503)
                        self.assertEqual(response.json(), expected)
                        self.assertEqual(response.headers["Cache-Control"], "no-store")

    @unittest.skipUnless(serving.BUNDLE.is_dir(), "Requires the approved ignored serving bundle")
    def test_native_http_parity_and_single_load(self):
        native = serving.load_pipeline(serving.BUNDLE)
        fixtures = (
            "The clerk gave us the wrong key. The room was small and faced an alley.",
            "My husband and I stayed at this beautiful hotel for our anniversary. "
            "This hotel exceeded our expectations. The staff was amazing and made us feel right at home. "
            "We cannot wait to come back and would recommend this hotel to all our friends and family.",
            " e\u0301!\t🙂!!\u00a0",
            ("Quiet reception. Worn carpet. 🙂 " * 1000)[:10000],
            "🙂",
        )
        margins = []
        with patch.dict("os.environ", {"REVIEWGUARD_BUNDLE": str(serving.BUNDLE)}):
            with patch.object(serving, "load_pipeline", wraps=serving.load_pipeline) as load:
                with TestClient(api.app) as client:
                    self.assertEqual(client.get("/health").json(), {"ready": True})
                    for text in fixtures:
                        result = client.post("/api/v1/analyze", json={"text": text})
                        self.assertEqual(result.status_code, 200)
                        response = result.json()
                        score = float(native.decision_function([text])[0])
                        label = int(native.predict([text])[0])
                        margins.append(score)
                        self.assertEqual(label, int(score > 0))
                        self.assertEqual(response["label"], {0: "truthful", 1: "deceptive"}[label])
                        self.assertTrue(math.isclose(response["score"], score, rel_tol=0, abs_tol=serving.TOLERANCE))
                        self.assertNotIn("probability", response)
                load.assert_called_once_with(serving.BUNDLE)
        self.assertLess(min(margins), 0)
        self.assertGreater(max(margins), 0)
