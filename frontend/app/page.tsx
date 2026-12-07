"use client";

import { useRef, useState, type FormEvent } from "react";
import { analyze, MAX_TEXT, validate, type Outcome } from "./api";

export default function Home() {
  const [text, setText] = useState("");
  const [state, setState] = useState<Outcome | { kind: "idle" | "waiting" | "analyzing" }>({ kind: "idle" });
  const field = useRef<HTMLTextAreaElement>(null);
  const inFlight = useRef(false);
  const requestController = useRef<AbortController | null>(null);
  const count = Array.from(text).length;
  const loading = state.kind === "waiting" || state.kind === "analyzing";
  const invalid = state.kind === "invalid" || count > MAX_TEXT;
  const error = "message" in state ? state.message : undefined;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;
    const message = validate(text, count);
    if (message) {
      setState({ kind: "invalid", message });
      field.current?.focus();
      return;
    }
    inFlight.current = true;
    requestController.current = new AbortController();
    setState({ kind: "waiting" });
    try {
      const outcome = await analyze(
        text,
        process.env.NEXT_PUBLIC_REVIEWGUARD_API_ORIGIN,
        undefined,
        undefined,
        requestController.current.signal,
        () => setState({ kind: "analyzing" }),
      );
      setState(outcome.kind === "cancelled" ? { kind: "idle" } : outcome);
    } finally {
      requestController.current = null;
      inFlight.current = false;
    }
  }

  function cancel() {
    requestController.current?.abort();
  }

  function clear() {
    if (inFlight.current) return;
    setText("");
    setState({ kind: "idle" });
    field.current?.focus();
  }

  return (
    <>
      <header className="site-header">
        <div className="shell flex items-center gap-3">
          <span className="brand-mark" aria-hidden="true"><span /><span /><span /></span>
          <span className="brand">ReviewGuard</span>
        </div>
      </header>
      <main className="shell">
        <div className="intro">
          <h1>Review analysis</h1>
          <p>See whether a review resembles examples labeled truthful or deceptive in an English hotel-review benchmark.</p>
        </div>
        <div className="workspace grid gap-6 lg:grid-cols-[minmax(0,1.8fr)_minmax(0,1fr)]">
          <form className="panel" onSubmit={submit} autoComplete="off">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <label htmlFor="review">Review text</label>
              <span id="count" className={count > MAX_TEXT ? "count over" : "count"}>
                {count.toLocaleString("en-US")} / 10,000 characters
              </span>
            </div>
            <p className="field-help" id="review-help">Paste or type the review you want to analyze.</p>
            <textarea
              id="review"
              ref={field}
              rows={9}
              value={text}
              readOnly={loading}
              spellCheck={false}
              autoComplete="off"
              autoCorrect="off"
              autoCapitalize="off"
              aria-invalid={invalid}
              aria-describedby={state.kind === "invalid" ? "review-help count analysis-error" : "review-help count"}
              onChange={(event) => {
                setText(event.currentTarget.value);
                setState({ kind: "idle" });
              }}
            />
            <p id="analysis-error" role="alert" className="error">{error}</p>
            <div className="actions flex flex-wrap items-center gap-3">
              <button className="primary" type="submit" aria-disabled={loading}>
                {state.kind === "waiting" ? "Waking service…"
                  : state.kind === "analyzing" ? "Analyzing…"
                    : error && state.kind !== "invalid" ? "Retry analysis" : "Analyze review"}
              </button>
              {loading ? (
                <button className="secondary" type="button" onClick={cancel}>Cancel</button>
              ) : (
                <button className="secondary" type="button" onClick={clear} disabled={!text && !error}>Clear</button>
              )}
            </div>
            <p className="privacy">Review text is sent to the analysis service for this request. ReviewGuard does not save it.</p>
          </form>
          <section className="panel result-panel" aria-labelledby="result-heading">
            <h2 id="result-heading">Analysis result</h2>
            <div role="status" aria-atomic="true">
              {state.kind === "success" ? (
                <div className="result-content">
                  <p className="result-label">{state.analysis.label === "deceptive"
                    ? "Resembles deceptive examples"
                    : "Resembles truthful examples"}</p>
                  <p>{state.analysis.limitation}</p>
                  <details>
                    <summary>Model score</summary>
                    <p className="score">{state.analysis.score.toPrecision(6)}</p>
                    <p>The signed margin is the model’s decision score. Positive values favor the deceptive label. Zero or negative values favor the truthful label. The margin does not measure fraud probability.</p>
                  </details>
                </div>
              ) : error ? null : (
                <p className="result-copy">{state.kind === "waiting" ? "Waiting for the analysis service to wake…"
                  : state.kind === "analyzing" ? "Analyzing your review…"
                  : "Your result will appear here after you analyze a review."}</p>
              )}
            </div>
            <div className="scope">
              <h3>How to interpret it</h3>
              <p>The result estimates similarity to labeled examples. It cannot establish fraud or the author’s intent.</p>
              <p>Evaluation covered English hotel reviews. Performance on other domains, markets, and languages remains unverified.</p>
            </div>
          </section>
        </div>
      </main>
      <footer className="shell site-footer">
        <h2>Data and research</h2>
        <p>
          ReviewGuard&apos;s model was trained on the{" "}
          <a href="https://myleott.com/op_spam_v1.4.zip">Deceptive Opinion Spam Corpus v1.4</a>
          {" "}(<a href="https://creativecommons.org/licenses/by-nc-sa/3.0/">CC BY-NC-SA 3.0</a>).
          Research: <a href="https://aclanthology.org/P11-1032/">Ott et al., ACL 2011</a> and{" "}
          <a href="https://aclanthology.org/N13-1053/">Ott et al., NAACL 2013</a>.
          The original reviews are not redistributed here. The corpus authors and source review platforms do not endorse ReviewGuard.
        </p>
      </footer>
    </>
  );
}
