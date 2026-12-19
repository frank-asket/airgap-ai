"use client";

import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";

import type { Session } from "@/lib/auth";

interface SearchItem {
  document_id: string;
  title?: string;
  filename?: string;
  chunk_index?: number;
  snippet?: string;
  similarity?: number;
}

interface AnswerSource {
  citation: string;
  document_id: string;
  title: string;
  filename: string;
  chunk_index: number;
  snippet: string;
}

interface GroundedAnswer {
  answer: string;
  model: string;
  sources: AnswerSource[];
}

interface UploadResult {
  id: string;
  title: string;
  filename: string;
  chunks: number;
}

async function errorDetail(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: unknown };
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
    if (Array.isArray(payload.detail)) {
      return payload.detail
        .map((item: { msg?: string }) => item.msg ?? "Invalid input")
        .join("; ");
    }
  } catch {
    // Use the status text when the response is not JSON.
  }
  return response.statusText || "Request failed";
}

export function Dashboard({ session }: { session: Session }) {
  const [readiness, setReadiness] = useState<{
    ready: boolean;
    message: string;
  } | null>(null);

  const uploadForm = useRef<HTMLFormElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploaded, setUploaded] = useState<UploadResult | null>(null);

  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [results, setResults] = useState<SearchItem[] | null>(null);

  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<GroundedAnswer | null>(null);

  const checkReadiness = useCallback(async () => {
    try {
      const response = await fetch("/api/backend/ready", { cache: "no-store" });
      if (response.ok) {
        setReadiness({ ready: true, message: "API and models are ready" });
      } else {
        setReadiness({ ready: false, message: await errorDetail(response) });
      }
    } catch {
      setReadiness({ ready: false, message: "API is unreachable" });
    }
  }, []);

  useEffect(() => {
    void checkReadiness();
  }, [checkReadiness]);

  async function handleUpload(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      setUploadError("Choose a PDF file first.");
      return;
    }
    setUploading(true);
    setUploadError(null);
    setUploaded(null);
    const form = new FormData();
    form.append("file", file);
    const params = new URLSearchParams();
    if (title.trim()) {
      params.set("title", title.trim());
    }
    try {
      const response = await fetch(
        `/api/backend/v1/documents?${params.toString()}`,
        { method: "POST", body: form },
      );
      if (!response.ok) {
        setUploadError(await errorDetail(response));
        return;
      }
      const payload = (await response.json()) as UploadResult;
      setUploaded(payload);
      setFile(null);
      setTitle("");
      uploadForm.current?.reset();
    } catch {
      setUploadError("Upload failed. Check the API connection.");
    } finally {
      setUploading(false);
    }
  }

  async function handleSearch(event: FormEvent) {
    event.preventDefault();
    if (!query.trim()) {
      return;
    }
    setSearching(true);
    setSearchError(null);
    setResults(null);
    try {
      const params = new URLSearchParams({ q: query.trim() });
      const response = await fetch(
        `/api/backend/v1/documents/search?${params.toString()}`,
        { cache: "no-store" },
      );
      if (!response.ok) {
        setSearchError(await errorDetail(response));
        return;
      }
      const payload = (await response.json()) as { results: SearchItem[] };
      setResults(payload.results);
    } catch {
      setSearchError("Search failed. Check the API connection.");
    } finally {
      setSearching(false);
    }
  }

  async function handleAsk(event: FormEvent) {
    event.preventDefault();
    if (!question.trim()) {
      return;
    }
    setAsking(true);
    setAskError(null);
    setAnswer(null);
    try {
      const response = await fetch("/api/backend/v1/documents/answer", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: question.trim() }),
      });
      if (!response.ok) {
        setAskError(await errorDetail(response));
        return;
      }
      setAnswer((await response.json()) as GroundedAnswer);
    } catch {
      setAskError("Answer failed. Check the API connection.");
    } finally {
      setAsking(false);
    }
  }

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            N
          </span>
          <div>
            <p className="eyebrow">NYA Intelligence</p>
            <h1>Document workspace</h1>
          </div>
        </div>
        <div className="account">
          <div className="account-meta">
            <strong>{session.name ?? session.email ?? session.subject}</strong>
            <span>
              {session.workspaceId}
              {session.roles.some((role) => role.startsWith("document_"))
                ? ` · ${session.roles
                    .filter((role) => role.startsWith("document_"))
                    .sort()
                    .join(", ")}`
                : ""}
            </span>
          </div>
          <a className="button ghost" href="/api/auth/logout">
            Sign out
          </a>
        </div>
      </header>

      <div className="status-row">
        <span
          className={`badge ${readiness?.ready ? "ok" : readiness ? "bad" : ""}`}
        >
          <span className="dot" aria-hidden="true" />
          {readiness
            ? readiness.ready
              ? "API ready"
              : "API not ready"
            : "Checking API"}
        </span>
        {readiness && !readiness.ready ? (
          <span className="muted small">{readiness.message}</span>
        ) : null}
        <button className="link-button" type="button" onClick={checkReadiness}>
          Check again
        </button>
      </div>

      <main className="grid">
        <section className="card ask-card">
          <div className="section-head">
            <span className="icon-box" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path
                  d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z"
                  strokeWidth="1.7"
                  strokeLinejoin="round"
                />
                <path d="M19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9L19 15z" strokeWidth="1.7" strokeLinejoin="round" />
              </svg>
            </span>
            <div>
              <h2>Ask a question</h2>
              <p className="muted small">
                Answers use only documents you can access.
              </p>
            </div>
          </div>
          <form onSubmit={handleAsk} className="stack">
            <label htmlFor="question">Question</label>
            <textarea
              id="question"
              rows={3}
              maxLength={4000}
              required
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="What is the travel expense approval policy?"
            />
            <button className="button primary" type="submit" disabled={asking}>
              {asking ? "Generating..." : "Get grounded answer"}
            </button>
          </form>
          {askError ? (
            <p className="alert" role="alert">
              {askError}
            </p>
          ) : null}
          {answer ? (
            <div className="answer-block" aria-live="polite">
              <h3>Answer</h3>
              <p className="answer-text">{answer.answer}</p>
              {answer.sources.length > 0 ? (
                <>
                  <h3>Sources</h3>
                  <ul className="source-list">
                    {answer.sources.map((source) => (
                      <li key={source.citation} className="source-item">
                        <div className="source-head">
                          <span className="source-title">
                            <span className="citation">[{source.citation}]</span>
                            <strong>{source.title || source.filename}</strong>
                          </span>
                        </div>
                        <span className="muted small">
                          {source.filename} · chunk {source.chunk_index}
                        </span>
                        <p className="snippet">{source.snippet}</p>
                      </li>
                    ))}
                  </ul>
                </>
              ) : null}
            </div>
          ) : null}
        </section>

        <section className="card">
          <div className="section-head">
            <span className="icon-box" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <circle cx="11" cy="11" r="6.5" strokeWidth="1.7" />
                <path d="M16 16l4.5 4.5" strokeWidth="1.7" strokeLinecap="round" />
              </svg>
            </span>
            <div>
              <h2>Search documents</h2>
              <p className="muted small">Find matching passages by meaning.</p>
            </div>
          </div>
          <form onSubmit={handleSearch} className="stack">
            <label htmlFor="query">Search</label>
            <input
              id="query"
              type="search"
              maxLength={4000}
              required
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="retention policy"
            />
            <button className="button primary" type="submit" disabled={searching}>
              {searching ? "Searching..." : "Search"}
            </button>
          </form>
          {searchError ? (
            <p className="alert" role="alert">
              {searchError}
            </p>
          ) : null}
          {results ? (
            results.length === 0 ? (
              <p className="muted empty">No matching passages found.</p>
            ) : (
              <ul className="source-list">
                {results.map((item, index) => (
                  <li
                    key={`${item.document_id}-${item.chunk_index ?? index}`}
                    className="source-item"
                  >
                    <div className="source-head">
                      <strong>{item.title || item.filename || "Document"}</strong>
                      {typeof item.similarity === "number" ? (
                        <span className="score">
                          {item.similarity.toFixed(2)}
                        </span>
                      ) : null}
                    </div>
                    <span className="muted small">
                      {item.filename ?? "Unknown file"}
                      {typeof item.chunk_index === "number"
                        ? ` · chunk ${item.chunk_index}`
                        : ""}
                    </span>
                    <p className="snippet">{item.snippet}</p>
                  </li>
                ))}
              </ul>
            )
          ) : null}
        </section>

        <section className="card wide">
          <div className="section-head">
            <span className="icon-box" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor">
                <path
                  d="M7 3.5h7l4 4V20a.5.5 0 01-.5.5h-10A.5.5 0 017 20V4a.5.5 0 010-.5z"
                  strokeWidth="1.7"
                  strokeLinejoin="round"
                />
                <path d="M14 3.5V8h4" strokeWidth="1.7" strokeLinejoin="round" />
                <path d="M12 11.5v5M9.5 14h5" strokeWidth="1.7" strokeLinecap="round" />
              </svg>
            </span>
            <div>
              <h2>Upload a document</h2>
              <p className="muted small">
                PDF only, up to 10 MiB. Files are scanned and indexed locally.
              </p>
            </div>
          </div>
          <form ref={uploadForm} onSubmit={handleUpload} className="upload-grid">
            <div className="field">
              <label htmlFor="title">Title (optional)</label>
              <input
                id="title"
                type="text"
                maxLength={200}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="Travel policy"
              />
            </div>
            <div className="field">
              <label htmlFor="file">PDF file</label>
              <input
                id="file"
                className="file-input"
                type="file"
                accept="application/pdf,.pdf"
                onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              />
            </div>
            <div className="upload-action">
              <button className="button primary" type="submit" disabled={uploading}>
                {uploading ? "Uploading and indexing..." : "Upload document"}
              </button>
            </div>
          </form>
          {uploadError ? (
            <p className="alert" role="alert">
              {uploadError}
            </p>
          ) : null}
          {uploaded ? (
            <p className="success" aria-live="polite">
              Uploaded “{uploaded.title}” ({uploaded.filename}) with{" "}
              {uploaded.chunks} text chunks.
            </p>
          ) : null}
        </section>
      </main>
    </div>
  );
}
