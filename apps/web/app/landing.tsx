"use client";

import { useEffect, useState, type MouseEvent } from "react";

function useReducedMotion() {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(query.matches);
    const listener = (event: MediaQueryListEvent) => setReduced(event.matches);
    query.addEventListener("change", listener);
    return () => query.removeEventListener("change", listener);
  }, []);
  return reduced;
}

function HeroPreview() {
  const reduced = useReducedMotion();
  const [tilt, setTilt] = useState({ x: 0, y: 0 });
  const [count, setCount] = useState(0);

  useEffect(() => {
    if (reduced) {
      setCount(12);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / 900);
      setCount(Math.round(progress * 12));
      if (progress < 1) {
        frame = requestAnimationFrame(tick);
      }
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [reduced]);

  function handleMove(event: MouseEvent<HTMLDivElement>) {
    if (reduced) {
      return;
    }
    const rect = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - 0.5;
    const y = (event.clientY - rect.top) / rect.height - 0.5;
    setTilt({ x: y * -4, y: x * 6 });
  }

  return (
    <div
      className="hero-visual"
      onMouseMove={handleMove}
      onMouseLeave={() => setTilt({ x: 0, y: 0 })}
      style={{
        transform: `perspective(1200px) rotateX(${tilt.x}deg) rotateY(${tilt.y}deg)`,
      }}
    >
      <div className="preview-card">
        <div className="preview-head">
          <span className="preview-label">Ask your workspace</span>
          <span className="preview-chip">finance · private</span>
        </div>
        <p className="preview-question">
          What is the travel expense approval policy?
        </p>
        <div className="preview-answer">
          <p>
            Claims above the manager threshold need Finance Operations review
            <span className="inline-cite">S1</span>.
          </p>
          <p className="preview-note">
            Employees cannot approve their own expenses
            <span className="inline-cite">S1</span>.
          </p>
        </div>
        <div className="preview-sources">
          <div className="preview-source">
            <span className="source-tag">S1</span>
            <div>
              <strong>Expense and Reimbursement Policy</strong>
              <span>finance-policy.pdf · chunk 0</span>
            </div>
          </div>
          <div className="preview-source">
            <span className="source-tag">S2</span>
            <div>
              <strong>Approval Threshold Matrix</strong>
              <span>approval-matrix.pdf · chunk 2</span>
            </div>
          </div>
        </div>
        <div className="preview-stats">
          <div>
            <span className="preview-stat-label">Passages indexed</span>
            <strong className="preview-count">{count}</strong>
          </div>
          <div className="preview-bars" aria-hidden="true">
            <i />
            <i />
            <i />
            <i />
            <i />
          </div>
        </div>
      </div>
    </div>
  );
}

export function Landing({ errorMessage }: { errorMessage: string | null }) {
  return (
    <div className="landing">
      <section className="hero" id="top">
        <header className="site-nav">
          <a className="brand brand-light" href="#top">
            <span className="brand-mark" aria-hidden="true">
              N
            </span>
            <span className="brand-name">NYA Intelligence</span>
          </a>
          <nav className="nav-links" aria-label="Main">
            <a href="#how">How it works</a>
            <a href="#faq">FAQ</a>
            <a className="nav-cta" href="/api/auth/login">
              Sign in
            </a>
          </nav>
        </header>

        <div className="hero-inner">
          <div className="hero-copy">
            <p className="tag">Private document workspace</p>
            <h1 className="hero-title">
              Answers from your private documents, without sending a page to
              the cloud.
            </h1>
            <p className="hero-sub">
              NYA Intelligence searches approved PDFs and returns grounded
              answers with citations. Documents stay on your network, and each
              account sees only the workspace and roles it is granted.
            </p>
            <div className="hero-actions">
              <a className="button hero-cta" href="/api/auth/login">
                Sign in to your workspace
              </a>
              <a className="text-link" href="#how">
                See how it works
              </a>
            </div>
            {errorMessage ? (
              <p className="alert on-dark" role="alert">
                {errorMessage}
              </p>
            ) : null}
          </div>
          <HeroPreview />
        </div>
      </section>

      <section className="proof-band" aria-label="Why teams rely on NYA">
        <div className="proof-item">
          <strong>Every answer cites its source</strong>
          <span>Claims link to the exact document and passage.</span>
        </div>
        <div className="proof-item">
          <strong>Documents stay on your network</strong>
          <span>Storage, scanning, and inference run locally.</span>
        </div>
        <div className="proof-item">
          <strong>Access follows your roles</strong>
          <span>Workspace and Keycloak roles set who sees what.</span>
        </div>
        <div className="proof-item">
          <strong>Files are checked before use</strong>
          <span>ClamAV scans each upload before parsing or indexing.</span>
        </div>
      </section>

      <section className="section">
        <div className="panel problem-panel">
          <div>
            <p className="kicker">The hidden cost</p>
            <h2>
              Important answers are buried in PDFs, and public AI tools are the
              wrong place to look.
            </h2>
          </div>
          <div className="cost-list">
            <div className="cost-item">
              <span className="cost-number">01</span>
              <div>
                <strong>Hours lost in folders</strong>
                <p>
                  People re-read long policies and procedures because keyword
                  search misses the passage they mean.
                </p>
              </div>
            </div>
            <div className="cost-item">
              <span className="cost-number">02</span>
              <div>
                <strong>Decisions without evidence</strong>
                <p>
                  An answer with no citation cannot be checked, so teams repeat
                  the work or trust the wrong summary.
                </p>
              </div>
            </div>
            <div className="cost-item">
              <span className="cost-number">03</span>
              <div>
                <strong>Sensitive files in public tools</strong>
                <p>
                  Pasting internal policy into a public chat leaks data and
                  breaks the rules your team must follow.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="section" id="solution">
        <div className="section-heading">
          <p className="kicker">The workspace</p>
          <h2>One private place to ask, find, and verify.</h2>
          <p className="section-lead">
            Each part of NYA Intelligence removes a step between a question and
            a trustworthy answer.
          </p>
        </div>
        <div className="feature-grid">
          <article className="feature-card">
            <div className="feature-visual visual-citation" aria-hidden="true">
              <p>
                Claims need review <span className="inline-cite">S1</span>
              </p>
              <span className="source-tag">S1</span>
            </div>
            <h3>Grounded answers with citations</h3>
            <p>
              Get a short answer that points to the source passage, so you can
              check it in seconds instead of trusting a black box.
            </p>
          </article>
          <article className="feature-card">
            <div className="feature-visual visual-search" aria-hidden="true">
              <span>Search</span>
              <div className="search-demo">
                <i />
                <span>expense approval</span>
              </div>
            </div>
            <h3>Semantic search</h3>
            <p>
              Find the right passage by meaning, even when your words do not
              match the document exactly.
            </p>
          </article>
          <article className="feature-card">
            <div
              className="feature-visual visual-access"
              aria-hidden="true"
            >
              <span className="access-chip">finance</span>
              <span className="access-chip muted-chip">operations</span>
              <span className="access-lock">role scoped</span>
            </div>
            <h3>Workspace and role isolation</h3>
            <p>
              Searches and answers stay inside your workspace. Access follows
              your Keycloak roles and document permissions.
            </p>
          </article>
          <article className="feature-card">
            <div className="feature-visual visual-pipeline" aria-hidden="true">
              <span>Scan</span>
              <i>→</i>
              <span>Parse</span>
              <i>→</i>
              <span>Index</span>
            </div>
            <h3>Scanned PDF intake</h3>
            <p>
              Every upload is checked by ClamAV and parsed in an isolated
              container before it can enter the index.
            </p>
          </article>
          <article className="feature-card">
            <div className="feature-visual visual-local" aria-hidden="true">
              <strong>0</strong>
              <span>public API calls</span>
              <div className="local-bars">
                <i />
                <i />
                <i />
              </div>
            </div>
            <h3>Local inference</h3>
            <p>
              Chat and embeddings use your own Ollama runtime, so document text
              does not leave the network you control.
            </p>
          </article>
          <article className="feature-card">
            <div className="feature-visual visual-log" aria-hidden="true">
              <span>document.upload</span>
              <span>document.answer</span>
              <span>document.delete</span>
            </div>
            <h3>Accountable actions</h3>
            <p>
              Uploads, answers, access changes, and deletions leave an audit
              record for later review.
            </p>
          </article>
        </div>
      </section>

      <section className="section" id="how">
        <div className="panel steps-panel">
          <div className="section-heading">
            <p className="kicker">How it works</p>
            <h2>Three steps from sign-in to a cited answer.</h2>
          </div>
          <ol className="steps">
            <li>
              <span className="step-number">1</span>
              <h3>Sign in with your organization account</h3>
              <p>
                Keycloak confirms who you are and which workspace you belong to.
              </p>
            </li>
            <li>
              <span className="step-number">2</span>
              <h3>Upload approved PDFs</h3>
              <p>
                Files are scanned, parsed, embedded, and indexed on your own
                infrastructure.
              </p>
            </li>
            <li>
              <span className="step-number">3</span>
              <h3>Ask or search, then check the source</h3>
              <p>
                Read the grounded answer and open the cited passage beside it.
              </p>
            </li>
          </ol>
        </div>
      </section>

      <section className="section" id="faq">
        <div className="section-heading">
          <p className="kicker">Questions</p>
          <h2>Frequently asked questions</h2>
        </div>
        <div className="faq-grid">
          <details className="faq-item">
            <summary>Where do my documents live?</summary>
            <p>
              In your own PostgreSQL database and document storage. Document
              text goes only to the inference runtime configured by your
              operator.
            </p>
          </details>
          <details className="faq-item">
            <summary>Does the app use a public AI service?</summary>
            <p>
              No. The API calls the Ollama runtime set in its configuration. In
              the local setup it runs on your machine or inside your network.
            </p>
          </details>
          <details className="faq-item">
            <summary>Who can see a document?</summary>
            <p>
              Access follows your workspace and Keycloak roles. Uploading and
              changing documents needs the writer or admin role. Readers can
              search and ask within their allowed documents.
            </p>
          </details>
          <details className="faq-item">
            <summary>What files can I upload?</summary>
            <p>
              PDF files up to 10 MiB. Scanned or encrypted PDFs are rejected,
              and every file is checked by ClamAV before parsing.
            </p>
          </details>
        </div>
      </section>

      <section className="section">
        <div className="panel cta-panel">
          <p className="kicker on-dark">Start here</p>
          <h2>Put your private documents to work.</h2>
          <p>
            Sign in, upload a policy, and get your first grounded answer with
            its source.
          </p>
          <a className="button hero-cta" href="/api/auth/login">
            Sign in to your workspace
          </a>
        </div>
      </section>

      <footer className="site-footer">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            N
          </span>
          <span>
            <strong>NYA Intelligence</strong>
            <span className="footer-note">
              Private document intelligence for local networks.
            </span>
          </span>
        </div>
        <nav className="footer-links" aria-label="Footer">
          <a href="#how">How it works</a>
          <a href="#faq">FAQ</a>
          <a href="/api/auth/login">Sign in</a>
        </nav>
      </footer>
    </div>
  );
}
