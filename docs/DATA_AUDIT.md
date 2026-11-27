# Dataset acquisition and audit

## Status

Audit result: **PASS** (0 errors, 0 warnings). This report describes the archive and validation only; no model was trained.

## Identity and provenance

- Dataset: Deceptive Opinion Spam Corpus v1.4
- Requested URL: https://myleott.com/op_spam_v1.4.zip
- Final URL: https://myleott.com/op_spam_v1.4.zip
- Retrieved (UTC): 2026-11-27T07:20:52.8678845Z
- HTTP status: 200
- Acquisition runtime: {"shell": "PowerShell", "version": "7.6.9", "edition": "Core", "dotnet": "10.0.14", "method": "System.Net.Http.HttpClient"}
- Relevant response headers: `{"Content-Length": ["1172634"], "Content-Type": ["application/x-zip-compressed"], "Date": ["Fri, 27 Nov 2026 07:21:45 GMT"], "ETag": ["\"6935bfa6-11e49a\""], "Last-Modified": ["Sun, 07 Dec 2025 17:55:50 GMT"]}`
- Archive size: 1172634 bytes
- SHA-256: `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa`
- ZIP valid: True
- Archive entries: 1629 (complete path/size inventory is in `artifacts/dataset_audit/audit.json`)
- Directories: 27; files: 1602; review `.txt` files: 1600

The original archive is retained unchanged at the ignored local path `data\raw\op_spam_v1.4.zip`. Reviews are read directly from ZIP entries; no extraction or redistribution was performed.

## README and licence

The archive README states: “This work is licensed under the Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported License.” Its attribution instruction reads: “If you use any of this data in your work, please cite the appropriate associated paper (described above).” The bundled `LICENSE` is the authoritative full text. Whether the non-commercial terms permit use in the planned public-facing service is unresolved; confirm before product use. No dataset content is redistributed by this repository.

The README says positive truthful reviews came from TripAdvisor; positive deceptive reviews from Mechanical Turk; negative truthful reviews from Expedia, Hotels.com, Orbitz, Priceline, TripAdvisor, and Yelp; and negative deceptive reviews from Mechanical Turk. It states preprocessing was made consistent where possible but notes differences; consult the papers for details.

## Expected versus observed composition

The README expects 400 reviews per subgroup, 20 reviews for each of 20 hotels per subgroup.

| Subgroup | Expected | Observed |
|---|---:|---:|
| positive deceptive | 400 | 400 |
| positive truthful | 400 | 400 |
| negative deceptive | 400 | 400 |
| negative truthful | 400 | 400 |

Observed combined label totals: {'deceptive': 800, 'truthful': 800}; sentiment totals: {'negative': 800, 'positive': 800}.

Hotel coverage and per-hotel observed counts are in the JSON report. Counts are observed from archive entries; they are not inferred from expected values.

## Original folds and evaluation design

The README says `fold*` directories correspond to cross-validation folds in the papers. Observed fold counts:

- **positive_deceptive:** {'fold1': 80, 'fold2': 80, 'fold3': 80, 'fold4': 80, 'fold5': 80}
- **positive_truthful:** {'fold1': 80, 'fold2': 80, 'fold3': 80, 'fold4': 80, 'fold5': 80}
- **negative_deceptive:** {'fold1': 80, 'fold2': 80, 'fold3': 80, 'fold4': 80, 'fold5': 80}
- **negative_truthful:** {'fold1': 80, 'fold2': 80, 'fold3': 80, 'fold4': 80, 'fold5': 80}

Ott et al. (ACL 2011) describe five-fold nested cross-validation, with each test fold containing reviews from four hotels; models are therefore evaluated on unseen hotels. Ott et al. (NAACL 2013) state the same 5-fold procedure, training on 16 hotels and testing on the remaining four. This audit checks the archive's hotel membership against that design; it does not train or evaluate models.

Observed hotel membership by fold (shared by all four subgroups):

- **fold1:** hilton, james, monaco, sofitel
- **fold2:** affinia, ambassador, hardrock, talbott
- **fold3:** conrad, fairmont, hyatt, omni
- **fold4:** homewood, knickerbocker, sheraton, swissotel
- **fold5:** allegro, amalfi, intercontinental, palmer

The audit confirms the same four hotel IDs per fold across all four subgroups, so the provided group assignment can be preserved.

## Text integrity and duplicates

The archive layout is `op_spam_v1.4/{positive_polarity,negative_polarity}/{documented collection directory}/fold1..fold5/{t,d}_hotel_index.txt`, with README and LICENSE at the root. The audit read all 1600 review files as strict UTF-8. Encoding counts: `{"utf-8": 1600}`. Empty: 0; whitespace-only: 0; control-character reviews: 0. Character length min/mean/max: 151/806.391/4159.

Exact duplicate groups: 4; groups spanning subgroups: 0. Normalized duplicate groups: 4; groups spanning subgroups: 0. Exact comparison uses decoded-text SHA-256. Normalized comparison applies NFC, casefolding, and whitespace collapse only; punctuation is retained. No duplicates are removed. Near-duplicates were not computed because no defensible threshold was selected. Per-file hashes and duplicate paths are in JSON; raw review contents are excluded.

Observed source-group text statistics (descriptive only; not a significance test):

| Subgroup | Min chars | Mean chars | Max chars | Mean words |
|---|---:|---:|---:|---:|
| positive deceptive | 151 | 636.015 | 2375 | 117.222 |
| positive truthful | 168 | 677.71 | 2447 | 124.76 |
| negative deceptive | 179 | 947.52 | 4075 | 179.985 |
| negative truthful | 216 | 964.32 | 4159 | 181.528 |

## Source differences, confounders, and limitations

- The README and papers document a source-label association: truthful reviews are sourced from review sites, while deceptive reviews were elicited through Mechanical Turk. A classifier may learn collection/source or writing-style differences that correlate with labels rather than deception. This is a documented risk, not a measured conclusion from this audit.
- ACL 2011 describes selecting positive truthful reviews from five-star TripAdvisor reviews and filtering out non-English, very short, and first-time-author reviews before length-balanced sampling. Positive deceptive reviews were requested from Mechanical Turk workers and screened; the paper reports that collection took about two weeks. The exact calendar dates are not encoded in this corpus.
- NAACL 2013 describes negative truthful examples as one- or two-star reviews from six sites and explicitly notes they are not gold-standard truthful. They were sampled to match deceptive-review length characteristics. Negative deceptive examples were elicited through Mechanical Turk using a competitor-disparagement prompt and manually checked; the paper describes replacing a small fraction that did not follow the intended negative sentiment. It does not provide a comparable calendar collection period in the dataset description.
- The README and review files do not provide comparable source-review event dates, so the dates covered by positive and negative truthful reviews cannot be established from this archive.
- The truthful negative collection is drawn from six review communities; this differs from the truthful positive source (TripAdvisor). The NAACL 2013 paper says web-sourced negative truthful reviews cannot be treated as gold-standard truth and that truthful reviews were length-sampled to balance the deceptive collection. The paper reports average accepted deceptive-negative review length above the positive deceptive average. These differences may introduce confounding.
- The per-subgroup character and word summaries above show descriptive differences in this archive. They are not causal evidence: for negative truthful examples, the specific source site is not identified per review, so site-level comparisons cannot be made from the files alone.
- Positive deceptive reviews were elicited as positive hotel reviews; negative deceptive reviews were elicited as negative reviews intended to disparage a competing hotel. Collection task and sentiment therefore differ.
- The dataset covers 20 Chicago hotels and constructed deceptive reviews. It does not establish performance on current reviews, other domains, or real-world fraud prevalence. Human review labels and web-sourced “truthful” labels have limitations described in the papers.

## Evaluation feasibility (design only)

- **Original benchmark:** five folds appear in the archive and the papers describe hotel-held-out 4-of-20 test folds. The audit confirms matching four-hotel membership in each fold across all four subgroups, so the provided assignment can be preserved.
- **Hotel-held-out:** the documented 20 hotel groups and four balanced subgroups can support group-held-out evaluation if audit confirms every hotel has all subgroup labels. Keep all reviews for a hotel together. GroupKFold/leave-one-hotel-out are possible design choices; final protocol and balance checks belong in the approved evaluation milestone.
- These objectives remain separate. No splits were created for model execution and no model evaluation was run.

## Findings

- None.

## Reproduction

```powershell
python scripts/audit_dataset.py acquire --archive data/raw/op_spam_v1.4.zip --metadata artifacts/dataset_audit/acquisition_inventory.json
python scripts/audit_dataset.py audit --archive data/raw/op_spam_v1.4.zip --metadata artifacts/dataset_audit/acquisition_inventory.json --output artifacts/dataset_audit --report docs/DATA_AUDIT.md
python -m unittest discover -s tests -v
```

Python runtime: 3.12.10. Audit configuration is recorded in `audit.json`. The original papers are [ACL 2011](https://aclanthology.org/P11-1032/) and [NAACL 2013](https://aclanthology.org/N13-1053/).


## Follow-up addendum — duplicate boundaries and licence review

This addendum preserves the original audit results above and records the focused follow-up. Duplicate membership below is generated from the audit; paths are stable archive identifiers.

### Exact duplicate group membership

| Group SHA-256 | Occurrences | Archive paths | Subgroup | Hotel | Original fold | Crosses fold or hotel? |
|---|---:|---|---|---|---|---|
| `1bf44202277b17382292b5a39d2c0aeffebec52fca4dfeee29f5ea1a17077dac` | 2 | `op_spam_v1.4/negative_polarity/truthful_from_Web/fold3/t_omni_5.txt`; `op_spam_v1.4/negative_polarity/truthful_from_Web/fold3/t_omni_9.txt` | negative_truthful | omni | fold3 | No |
| `2c0335bb2b48d7e271a4c42fba7e695790f1280e0d65e660b4b960369b94a857` | 2 | `op_spam_v1.4/negative_polarity/truthful_from_Web/fold3/t_omni_10.txt`; `op_spam_v1.4/negative_polarity/truthful_from_Web/fold3/t_omni_13.txt` | negative_truthful | omni | fold3 | No |
| `2df7701af935f26bf77a6d5f57bd1376efe2b600233098a887ce04e36a4852e1` | 2 | `op_spam_v1.4/negative_polarity/truthful_from_Web/fold2/t_affinia_14.txt`; `op_spam_v1.4/negative_polarity/truthful_from_Web/fold2/t_affinia_19.txt` | negative_truthful | affinia | fold2 | No |
| `b543936abcfdb0c698cd8da1909d607c54b6ee3ef81ede2a41b63843faa7f6e2` | 2 | `op_spam_v1.4/negative_polarity/truthful_from_Web/fold1/t_monaco_17.txt`; `op_spam_v1.4/negative_polarity/truthful_from_Web/fold1/t_monaco_20.txt` | negative_truthful | monaco | fold1 | No |

For every group, the members listed share the same hotel and fold if the boundary flags are false. In this corpus, no exact group crosses a subgroup, hotel, or original fold.

**Evaluation implications (analysis, not a measured model result):** In the original five-fold benchmark, members of each pair remain together: both are in a test fold or both are in its training portion. Hotel-held-out splits also keep each pair together when all reviews for a hotel stay in one partition. These exact pairs therefore do not by themselves create train/test leakage under those grouped protocols. A random review-level split could separate identical texts and leak across train and test. Grouped evaluation can still over-weight repeated text in training or count repeated items twice in a held-out-fold metric. Preserve all original records; any future sensitivity analysis should be separately labeled and its protocol approved.

### Licence text review and limits

**Explicit text:** The archive README names Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported (CC BY-NC-SA 3.0) and asks users to cite the associated paper. The bundled licence (Sections 3–4) grants reproduction, adaptation, distribution, and public-performance rights subject to conditions. Section 4(c) restricts exercising these rights in a manner primarily intended for or directed toward commercial advantage or private monetary compensation. Section 4(d) requires attribution when distributing or publicly performing the work, adaptations, or collections, including supplied author/attribution-party name and title, a specified URI when reasonably practicable, and an indication of adaptation; it disallows implying endorsement. Section 4(b) requires a distributed or publicly performed adaptation to use the same or a compatible BY-NC-SA licence. The text contains no explicit research-only exemption and does not expressly mention machine-learning training, model weights/checkpoints, embeddings, prediction APIs, or prediction outputs.

| Topic | Explicit text | Interpretation / uncertainty |
|---|---|---|
| Research and local experimentation | Reproduction and adaptation are granted subject to the restrictions; no research or local-experimentation exemption is stated. | Local experiments may fit only if the use meets the non-commercial and other applicable conditions. The supplied licence does not resolve all legal or third-party-rights questions. |
| Adaptations and derivatives | Adaptation includes a work based on or recognizably derived from the work. Creation is allowed; distribution/public performance of adaptations carries marking, attribution, and share-alike conditions. | Whether preprocessing products or a specific transformation is an adaptation is context-dependent. |
| Model training and artifacts | Training, weights, checkpoints, embeddings, and other model artifacts are not expressly addressed. | Whether training exercises licensed rights or an artifact is an adaptation, collection, or neither is unresolved. Seek counsel/rightsholder clarification before distributing artifacts or relying on the license for a service. |
| Public hosting and predictions | Public performance includes making works available for individually chosen access; distribution/public performance of the work and adaptations has conditions. Prediction services are not specifically described. | Hosting corpus text or recognizable reviews raises a redistribution/public-access question; treatment of trained models and prediction endpoints is unresolved. Free access alone does not establish non-commercial purpose or use. |
| Attribution and share-alike | The README requests citation. Sections 4(d) and 4(b) set attribution and share-alike conditions for applicable distribution/public performance. | Observe both where applicable. Whether model artifacts trigger share-alike depends on their unresolved legal status. |
| Commercial use | Section 4(c) excludes uses primarily intended for or directed toward commercial advantage or private monetary compensation. | A free-to-access service cannot be classified solely by price; purpose and context matter. |

**Questions for counsel or the dataset rights holder (not contacted):** Does the licence cover training for the proposed service? Are particular weights, embeddings, or outputs adaptations or otherwise restricted? Does a public prediction endpoint constitute public performance or another licensed use? What attribution/share-alike obligations apply? Is the contemplated use non-commercial under Section 4(c), including where access is free? Does the licensor have authority to license all corpus rights? No legal conclusion is made here.

### Follow-up verification

- Archive SHA-256 before and after audit: `e3a61b3709ccaca842aeec7f525e273988cf3b1bab35151712cf89759a6724fa` (unchanged from the original audit).
- The focused follow-up re-ran all tests: 23 passed (21 baseline tests plus two duplicate boundary tests); the corpus audit passed with 0 errors and 0 warnings.
- The audit reads ZIP entries and writes reports/metadata only. No original review was modified. No model training or application development has started.
