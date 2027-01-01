"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { KnowledgeGraphView } from "@/components/KnowledgeGraphView";
import type {
  ClaimFinding,
  EvidenceItem,
  FactCheckReference,
  InvestigationResponse,
} from "@/types";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001").replace(/\/$/, "");
const HISTORY_KEY = "truthtrace:investigations";
const MAX_MESSAGE_LENGTH = 5000;
const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
const ACCEPTED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];

type InputMode = "text" | "image";
type LoadingStage = "extracting" | "searching" | "ranking" | "judging" | "saving";
const LOADING_STEPS: { id: LoadingStage; label: string }[] = [
  { id: "extracting", label: "Extract claims" },
  { id: "searching", label: "Find research" },
  { id: "ranking", label: "Rank abstracts" },
  { id: "judging", label: "Check evidence" },
  { id: "saving", label: "Save report" },
];

type RecentItem = {
  id: string;
  label: string;
  createdAt: string;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isEvidenceItem(value: unknown): value is EvidenceItem {
  if (!isRecord(value)) return false;
  return (
    typeof value.id === "string" &&
    typeof value.work_id === "string" &&
    (value.stance === "supports" || value.stance === "contradicts") &&
    typeof value.quote === "string" &&
    typeof value.title === "string" &&
    typeof value.authors === "string" &&
    typeof value.venue === "string" &&
    (typeof value.year === "number" || value.year === null) &&
    (typeof value.doi === "string" || value.doi === null) &&
    typeof value.url === "string" &&
    typeof value.publication_type === "string" &&
    typeof value.citation_count === "number" &&
    typeof value.similarity === "number" &&
    Array.isArray(value.source_signals) &&
    value.source_signals.every((signal) => typeof signal === "string")
  );
}

function isFactCheckReference(value: unknown): value is FactCheckReference {
  if (!isRecord(value)) return false;
  return (
    typeof value.claim_text === "string" &&
    (typeof value.claimant === "string" || value.claimant === null) &&
    (typeof value.claim_date === "string" || value.claim_date === null) &&
    typeof value.publisher === "string" &&
    typeof value.url === "string" &&
    typeof value.title === "string" &&
    (typeof value.review_date === "string" || value.review_date === null) &&
    (typeof value.textual_rating === "string" || value.textual_rating === null) &&
    (typeof value.language_code === "string" || value.language_code === null)
  );
}

function isClaimFinding(value: unknown): value is ClaimFinding {
  if (!isRecord(value) || !isRecord(value.knowledge_graph)) return false;
  return (
    typeof value.id === "string" &&
    typeof value.original === "string" &&
    typeof value.english === "string" &&
    typeof value.query === "string" &&
    ["Supported", "Contradicted", "Mixed", "Insufficient evidence"].includes(String(value.verdict)) &&
    typeof value.confidence_score === "number" &&
    ["Low", "Moderate", "High"].includes(String(value.confidence_band)) &&
    typeof value.explanation === "string" &&
    typeof value.candidate_count === "number" &&
    typeof value.reviewed_count === "number" &&
    typeof value.rejected_quote_count === "number" &&
    Array.isArray(value.evidence) &&
    value.evidence.every(isEvidenceItem) &&
    ["not_configured", "searched", "unavailable"].includes(String(value.fact_check_status)) &&
    Array.isArray(value.fact_checks) &&
    value.fact_checks.every(isFactCheckReference) &&
    Array.isArray(value.knowledge_graph.nodes) &&
    Array.isArray(value.knowledge_graph.edges)
  );
}

function isInvestigation(value: unknown): value is InvestigationResponse {
  if (!isRecord(value)) return false;
  return (
    typeof value.id === "string" &&
    typeof value.created_at === "string" &&
    (value.input_type === "text" || value.input_type === "image") &&
    Array.isArray(value.claims) &&
    value.claims.every(isClaimFinding)
  );
}

async function readInvestigationStream(
  response: Response,
  onProgress: (stage: LoadingStage, message: string) => void,
): Promise<InvestigationResponse> {
  if (!response.body) throw new Error("The server did not start the investigation stream.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result: unknown;

  function readEvent(frame: string) {
    let eventName = "";
    const dataLines: string[] = [];
    for (const line of frame.split(/\r?\n/)) {
      if (line.startsWith("event:")) eventName = line.slice(6).trim();
      if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
    }
    if (!dataLines.length) return;

    let payload: unknown;
    try {
      payload = JSON.parse(dataLines.join("\n"));
    } catch {
      throw new Error("The server sent an unreadable progress update.");
    }

    if (eventName === "progress" && isRecord(payload)) {
      const step = LOADING_STEPS.find((candidate) => candidate.id === payload.stage);
      if (step && typeof payload.message === "string") {
        onProgress(step.id, payload.message);
      }
    } else if (eventName === "result") {
      result = payload;
    } else if (eventName === "error" && isRecord(payload)) {
      throw new Error(
        typeof payload.detail === "string"
          ? payload.detail
          : "The investigation could not be completed.",
      );
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? "";
      for (const frame of frames) readEvent(frame);
      if (done) break;
    }
    if (buffer.trim()) readEvent(buffer);
  } finally {
    reader.releaseLock();
  }

  if (!isInvestigation(result)) {
    throw new Error("The investigation stream ended without a valid report.");
  }
  return result;
}

function headline(claims: ClaimFinding[]) {
  if (!claims.length) return "No checkable claims found";
  return claims[0].original;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export default function Home() {
  const [mode, setMode] = useState<InputMode>("text");
  const [message, setMessage] = useState("");
  const [image, setImage] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [pending, setPending] = useState(false);
  const [loadingStage, setLoadingStage] = useState<LoadingStage | null>(null);
  const [status, setStatus] = useState("");
  const [statusKind, setStatusKind] = useState<"info" | "error">("info");
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [result, setResult] = useState<InvestigationResponse | null>(null);
  const [recent, setRecent] = useState<RecentItem[]>([]);
  const uploadRef = useRef<HTMLInputElement>(null);

  const loadInvestigation = useCallback(async (id: string) => {
    const response = await fetch(`${API_BASE}/api/investigations/${encodeURIComponent(id)}`);
    if (!response.ok) throw new Error("This saved investigation could not be loaded.");
    const data: unknown = await response.json();
    if (!isInvestigation(data)) throw new Error("The server returned an invalid investigation.");
    setResult(data);
    return data;
  }, []);

  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/api/health`)
      .then((response) => {
        if (active) setApiOnline(response.ok);
      })
      .catch(() => {
        if (active) setApiOnline(false);
      });

    const queryId = new URLSearchParams(window.location.search).get("id");
    const stored = window.localStorage.getItem(HISTORY_KEY);
    let ids: string[] = [];
    try {
      const decoded: unknown = stored ? JSON.parse(stored) : [];
      if (Array.isArray(decoded)) ids = decoded.filter((id): id is string => typeof id === "string").slice(0, 5);
    } catch {
      window.localStorage.removeItem(HISTORY_KEY);
    }

    const idsToLoad = queryId ? [queryId, ...ids.filter((id) => id !== queryId)] : ids;
    Promise.allSettled(idsToLoad.slice(0, 5).map((id) =>
      fetch(`${API_BASE}/api/investigations/${encodeURIComponent(id)}`)
        .then(async (response) => {
          if (!response.ok) return null;
          const data: unknown = await response.json();
          return isInvestigation(data) ? data : null;
        }),
    )).then((outcomes) => {
      if (!active) return;
      const saved = outcomes.flatMap((outcome) =>
        outcome.status === "fulfilled" && outcome.value
          ? [{
              id: outcome.value.id,
              label: headline(outcome.value.claims),
              createdAt: outcome.value.created_at,
            }]
          : [],
      );
      setRecent(saved);
      if (queryId) {
        const selected = outcomes.find(
          (outcome) => outcome.status === "fulfilled" && outcome.value?.id === queryId,
        );
        if (selected?.status === "fulfilled" && selected.value) setResult(selected.value);
      }
    });

    return () => {
      active = false;
    };
  }, []);

  function chooseImage(file?: File) {
    if (!file) return;
    if (!ACCEPTED_IMAGE_TYPES.includes(file.type)) {
      setStatus("Choose a JPEG, PNG, or WebP screenshot.");
      setStatusKind("error");
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setStatus("Screenshots must be 10 MB or smaller.");
      setStatusKind("error");
      return;
    }
    setImage(file);
    setStatus("");
    setStatusKind("info");
  }

  function rememberInvestigation(investigation: InvestigationResponse) {
    const item = {
      id: investigation.id,
      label: headline(investigation.claims),
      createdAt: investigation.created_at,
    };
    setRecent((current) => [item, ...current.filter((entry) => entry.id !== item.id)].slice(0, 5));
    try {
      const stored = window.localStorage.getItem(HISTORY_KEY);
      const existing: unknown = stored ? JSON.parse(stored) : [];
      const ids = Array.isArray(existing)
        ? existing.filter((id): id is string => typeof id === "string")
        : [];
      window.localStorage.setItem(
        HISTORY_KEY,
        JSON.stringify([investigation.id, ...ids.filter((id) => id !== investigation.id)].slice(0, 5)),
      );
      return true;
    } catch {
      return false;
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (mode === "text" && message.trim().length < 5) {
      setStatus("Enter at least five characters.");
      setStatusKind("error");
      return;
    }
    if (mode === "image" && !image) {
      setStatus("Choose a screenshot to investigate.");
      setStatusKind("error");
      return;
    }

    const body = new FormData();
    if (mode === "text") body.set("message", message.trim());
    else if (image) body.set("image", image);

    setPending(true);
    setLoadingStage("extracting");
    setResult(null);
    setStatus("Starting investigation…");
    setStatusKind("info");
    try {
      const response = await fetch(`${API_BASE}/api/investigations/stream`, {
        method: "POST",
        body,
      });
      if (!response.ok) {
        const errorBody: unknown = await response.json().catch(() => null);
        const detail = isRecord(errorBody) && typeof errorBody.detail === "string"
          ? errorBody.detail
          : `Investigation failed (HTTP ${response.status}).`;
        throw new Error(detail);
      }
      const data = await readInvestigationStream(response, (stage, detail) => {
        setLoadingStage(stage);
        setStatus(detail);
      });
      setResult(data);
      const historySaved = rememberInvestigation(data);
      setStatus(historySaved
        ? `Investigation complete · ${data.claims.length} claim${data.claims.length === 1 ? "" : "s"} analyzed.`
        : "Investigation saved, but browser history could not be updated.");
      setStatusKind(historySaved ? "info" : "error");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Investigation failed. Try again.");
      setStatusKind("error");
    } finally {
      setPending(false);
      setLoadingStage(null);
    }
  }

  async function copyShareLink(id: string) {
    const link = `${window.location.origin}/?id=${encodeURIComponent(id)}`;
    try {
      await navigator.clipboard.writeText(link);
      setStatus("Investigation link copied.");
      setStatusKind("info");
    } catch {
      setStatus("Clipboard access was blocked by your browser.");
      setStatusKind("error");
    }
  }

  async function selectRecent(id: string) {
    setStatus("Loading saved investigation…");
    setStatusKind("info");
    try {
      await loadInvestigation(id);
      window.history.replaceState({}, "", `/?id=${encodeURIComponent(id)}`);
      setStatus("Saved investigation loaded.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Could not load investigation.");
      setStatusKind("error");
    }
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <Link className="brand" href="/" aria-label="TruthTrace home">
          <span className="brand-mark" aria-hidden="true">T</span>
          <span>TruthTrace</span>
        </Link>
        <nav className="top-nav" aria-label="Main navigation">
          <a href="/methodology">Methodology</a>
          <span className={`api-indicator ${apiOnline === false ? "offline" : ""}`}>
            <i aria-hidden="true" />
            {apiOnline === null ? "Connecting" : apiOnline ? "API online" : "API offline"}
          </span>
        </nav>
      </header>

      <section className="hero">
        <p className="eyebrow">SCHOLARLY CLAIM REVIEW</p>
        <h1>Check a claim.<br /><span>Read the evidence.</span></h1>
        <p className="hero-copy">
          Submit a message or screenshot. TruthTrace identifies checkable claims
          and compares them with scholarly abstracts.
        </p>
      </section>

      <section className="workspace">
        <div className="section-heading">
          <div>
            <span className="step-label">SUBMISSION</span>
            <h2>What should we investigate?</h2>
          </div>
          <span className="limit-label">Up to 3 factual claims</span>
        </div>

        <div className="mode-switch" role="group" aria-label="Submission type">
          <button
            type="button"
            aria-pressed={mode === "text"}
            className={mode === "text" ? "mode-tab active" : "mode-tab"}
            onClick={() => setMode("text")}
          >
            <span aria-hidden="true">Aa</span> Text message
          </button>
          <button
            type="button"
            aria-pressed={mode === "image"}
            className={mode === "image" ? "mode-tab active" : "mode-tab"}
            onClick={() => setMode("image")}
          >
            <span aria-hidden="true">▧</span> Screenshot
          </button>
        </div>

        <form onSubmit={submit}>
          {mode === "text" ? (
            <div className="text-input-wrap">
              <label className="sr-only" htmlFor="claim-message">Message or claim</label>
              <textarea
                id="claim-message"
                maxLength={MAX_MESSAGE_LENGTH}
                minLength={5}
                placeholder="Paste a claim or forwarded message here…"
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                disabled={pending}
              />
              <span className="character-count">{message.length.toLocaleString()} / {MAX_MESSAGE_LENGTH}</span>
            </div>
          ) : (
            <div
              className={`drop-zone ${dragging ? "dragging" : ""}`}
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                chooseImage(event.dataTransfer.files[0]);
              }}
            >
              <input
                ref={uploadRef}
                className="sr-only"
                type="file"
                accept={ACCEPTED_IMAGE_TYPES.join(",")}
                onChange={(event) => chooseImage(event.target.files?.[0])}
                disabled={pending}
              />
              <span className="upload-glyph" aria-hidden="true">↥</span>
              <strong>{image ? image.name : "Drop a screenshot here"}</strong>
              <span>{image ? `${(image.size / 1024 / 1024).toFixed(2)} MB · not saved` : "or choose a JPEG, PNG, or WebP · max 10 MB"}</span>
              <button
                className="button-secondary"
                type="button"
                onClick={() => uploadRef.current?.click()}
                disabled={pending}
              >
                {image ? "Choose another" : "Browse files"}
              </button>
            </div>
          )}

          <div className="privacy-note">
            Extracted claims and findings are saved to the configured database.
            Original submissions and uploaded images are not stored. Avoid
            including personal information.
          </div>
          <div className="form-footer">
            <button
              className="button-primary"
              type="submit"
              disabled={pending || (mode === "text" ? message.trim().length < 5 : !image)}
            >
              {pending ? <><span className="spinner" /> Investigating</> : "Investigate claim"}
            </button>
            <span className="provider-note">Gemini analysis · OpenAlex research</span>
          </div>
        </form>
        {pending && loadingStage && (
          <ol className="loading-steps" aria-label="Investigation progress">
            {LOADING_STEPS.map((step, index) => {
              const activeIndex = LOADING_STEPS.findIndex((item) => item.id === loadingStage);
              const state = index < activeIndex ? "complete" : index === activeIndex ? "active" : "";
              return (
                <li className={state} key={step.id} aria-current={state === "active" ? "step" : undefined}>
                  <span>{index < activeIndex ? "✓" : `0${index + 1}`}</span>
                  {step.label}
                </li>
              );
            })}
          </ol>
        )}
        {status && <p className={`status-message ${statusKind}`} role="status" aria-live="polite">{status}</p>}
      </section>

      {recent.length > 0 && (
        <section className="recent-section">
          <div className="section-heading compact">
            <div>
              <span className="step-label">LOCAL HISTORY</span>
              <h2>Recent investigations</h2>
            </div>
            <span className="limit-label">Saved findings only</span>
          </div>
          <div className="recent-list">
            {recent.map((item) => (
              <button
                className="recent-item"
                key={item.id}
                type="button"
                onClick={() => selectRecent(item.id)}
              >
                <span>{item.label}</span>
                <time dateTime={item.createdAt}>{formatDate(item.createdAt)}</time>
              </button>
            ))}
          </div>
        </section>
      )}

      {result && (
        <section className="results-section" aria-labelledby="results-heading">
          <div className="section-heading">
            <div>
              <span className="step-label">EVIDENCE REPORT</span>
              <h2 id="results-heading">Evidence report</h2>
            </div>
            <button className="button-secondary" type="button" onClick={() => copyShareLink(result.id)}>
              Copy share link
            </button>
          </div>
          <div className="report-meta">
            <span>Investigation {result.id.slice(0, 8)}</span>
            <span>{formatDate(result.created_at)}</span>
            <span>{result.input_type === "image" ? "Screenshot submission" : "Text submission"}</span>
          </div>

          {result.claims.length === 0 ? (
            <div className="empty-report">
              <span aria-hidden="true">∅</span>
              <h3>No verifiable factual claims found</h3>
              <p>Try a specific, testable statement. Opinions and predictions are skipped.</p>
            </div>
          ) : (
            <div className="claim-results">
              {result.claims.map((claim, index) => (
                <ClaimCard key={claim.id} claim={claim} index={index} />
              ))}
            </div>
          )}
          <p className="report-disclaimer">
            Verdicts summarize quote-verified scholarly abstracts, not objective truth.
            Prior fact-check publisher ratings are shown separately and do not determine
            the verdict. TruthTrace reports the counted evidence rather than estimating
            the probability that a claim is true.
          </p>
        </section>
      )}

      <footer className="site-footer">
        <span>TruthTrace · Research-backed claim investigation</span>
        <a href="/methodology">How evidence and source signals work</a>
      </footer>
    </main>
  );
}

function ClaimCard({ claim, index }: { claim: ClaimFinding; index: number }) {
  const [filter, setFilter] = useState<"all" | "supports" | "contradicts">("all");
  const visibleEvidence = claim.evidence.filter((item) =>
    filter === "all" || item.stance === filter,
  );

  return (
    <article className="claim-card">
      <div className="claim-card-top">
        <span className="claim-number">CLAIM 0{index + 1}</span>
        <span className={`verdict-badge ${claim.verdict.toLowerCase().replaceAll(" ", "-")}`}>
          {claim.verdict}
        </span>
      </div>
      <h3 className="claim-original">{claim.original}</h3>
      {claim.english !== claim.original && (
        <p className="claim-translation">English translation: {claim.english}</p>
      )}
      <p className="claim-explanation">{claim.explanation}</p>
      <section className="fact-check-section" aria-label="Existing fact-check reviews">
        <div className="subsection-heading">
          <div>
            <span className="step-label">PRIOR CHECKS</span>
            <h4>Published fact-check reviews</h4>
          </div>
          <span className="limit-label">Reference only · not part of verdict</span>
        </div>
        {claim.fact_checks.length > 0 ? (
          <div className="fact-check-list">
            {claim.fact_checks.map((review) => (
              <article className="fact-check-card" key={review.url}>
                <p>{review.claim_text}</p>
                <a href={review.url} target="_blank" rel="noopener noreferrer">
                  {review.title} ↗
                </a>
                <p className="source-byline">
                  {review.publisher}
                  {review.review_date ? ` · ${review.review_date}` : ""}
                  {review.language_code ? ` · ${review.language_code}` : ""}
                </p>
                {review.textual_rating && (
                  <p><strong>Publisher rating:</strong> {review.textual_rating}</p>
                )}
              </article>
            ))}
          </div>
        ) : (
          <p className="no-evidence">
            {claim.fact_check_status === "not_configured"
              ? "Prior fact-check lookup is not configured."
              : claim.fact_check_status === "unavailable"
                ? "Prior fact-check lookup is temporarily unavailable."
                : "No matching published fact-check review was found."}
          </p>
        )}
      </section>

      <div className="confidence-row">
        <div>
          <span className="confidence-label">Counted evidence</span>
          <span className="confidence-hint">Quote-verified abstracts · not a probability</span>
        </div>
        <strong>
          {claim.evidence.filter((item) => item.stance === "supports").length}
          <small> support</small>
          {" · "}
          {claim.evidence.filter((item) => item.stance === "contradicts").length}
          <small> contradict</small>
        </strong>
      </div>

      <div className="report-stats">
        <span><strong>{claim.candidate_count}</strong> candidates</span>
        <span><strong>{claim.reviewed_count}</strong> abstracts reviewed</span>
        <span><strong>{claim.evidence.length}</strong> counted evidence</span>
        {claim.rejected_quote_count > 0 && (
          <span className="warning-stat">{claim.rejected_quote_count} quote(s) rejected</span>
        )}
      </div>

      <div className="graph-section">
        <div className="subsection-heading">
          <div>
            <span className="step-label">CLAIM ↔ EVIDENCE</span>
            <h4>Knowledge graph</h4>
          </div>
          <span className="limit-label">Source-verified links</span>
        </div>
        <KnowledgeGraphView claim={claim} />
      </div>

      <div className="evidence-section">
        <div className="subsection-heading">
          <div>
            <span className="step-label">RETRIEVED SOURCES</span>
            <h4>Evidence details</h4>
          </div>
          <div className="evidence-filters" aria-label="Filter evidence">
            {(["all", "supports", "contradicts"] as const).map((stance) => {
              const count = stance === "all"
                ? claim.evidence.length
                : claim.evidence.filter((item) => item.stance === stance).length;
              return (
                <button
                  key={stance}
                  type="button"
                  className={filter === stance ? "filter-chip selected" : "filter-chip"}
                  aria-pressed={filter === stance}
                  disabled={count === 0}
                  onClick={() => setFilter(stance)}
                >
                  {stance === "all" ? "All" : stance} {count}
                </button>
              );
            })}
          </div>
        </div>
        {visibleEvidence.length === 0 ? (
          <p className="no-evidence">No quote-verified evidence passed the checks.</p>
        ) : (
          <div className="evidence-list">
            {visibleEvidence.map((item) => (
              <article className={`evidence-card ${item.stance}`} key={item.id}>
                <div className="evidence-card-top">
                  <span className={`stance-tag ${item.stance}`}>{item.stance}</span>
                  <span className="similarity-tag">Cosine similarity {item.similarity.toFixed(2)}</span>
                </div>
                <blockquote>“{item.quote}”</blockquote>
                <a href={item.url} target="_blank" rel="noopener noreferrer" className="source-title">
                  {item.title} <span aria-hidden="true">↗</span>
                </a>
                <p className="source-byline">
                  {[item.authors, item.venue, item.year].filter(Boolean).join(" · ")}
                </p>
                <div className="source-signals">
                  {item.source_signals.map((signal) => (
                    <span key={signal}>{signal}</span>
                  ))}
                  <span>{item.citation_count.toLocaleString()} citations</span>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </article>
  );
}
