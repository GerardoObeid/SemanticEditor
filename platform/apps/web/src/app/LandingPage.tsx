import { useEffect, useRef, useState, type ReactNode } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { endpoints } from "@semproj/contracts";
import { authApi } from "../lib/editor-api";
import { ApiError } from "../lib/api";
import { LandingDemoGraph, PenmanView, DEMO_PENMAN } from "./LandingDemoGraph";
import { SiteFooter, SiteHeader } from "./SiteChrome";

// Scroll-reveal wrapper: fades/slides content in when it enters the viewport.
function Reveal({ children, delay = 0, className = "" }: { children: ReactNode; delay?: number; className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            el.classList.add("visible");
            observer.disconnect();
          }
        }
      },
      { threshold: 0.15 },
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return (
    <div ref={ref} className={`reveal ${className}`} style={delay ? { transitionDelay: `${delay}ms` } : undefined}>
      {children}
    </div>
  );
}

function useRegister() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authApi.register,
    retry: false,
    // nothing cached for signed-out visitors, but keep the cache coherent anyway
    onSuccess: () => queryClient.removeQueries(),
  });
}

// Public landing page: what the tool is, before any sign-in. One primary CTA
// (sign in) and a create-account form; every account can use the editor right away
// until a manager grants them.
export function LandingPage() {
  return (
    <div className="landing">
      <SiteHeader />

      <section className="hero">
        <div className="hero-copy">
          <p className="hero-eyebrow">Semantic writing, visualized</p>
          <h1>
            Write the words.
            <br />
            <span className="hero-accent">See the meaning.</span>
          </h1>
          <p className="hero-tagline">
            A text editor that turns every sentence into a semantic graph while you write —
            so you edit meaning, not just words.
          </p>
          <div className="hero-actions">
            <a className="button hero-cta" href={endpoints.signIn}>
              Sign in to start writing
            </a>
          </div>
          <p className="hero-alt">
            No account yet? <a href="#create-account">Create one below</a>.
          </p>
        </div>

        <Reveal className="hero-demo" delay={120}>
          <DemoCard />
        </Reveal>
      </section>

      <section className="landing-grid">
        {FEATURES.map((feature, i) => (
          <Reveal key={feature.title} delay={i * 100}>
            <article className="landing-card">
              <div className={`card-icon card-icon-${feature.tone}`} aria-hidden>
                <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  {feature.icon}
                </svg>
              </div>
              <h3>{feature.title}</h3>
              <p>{feature.body}</p>
            </article>
          </Reveal>
        ))}
      </section>

      <section className="journey">
        <Reveal>
          <p className="hero-eyebrow">How it works</p>
          <h2 className="journey-title">From words to structure, in three steps</h2>
        </Reveal>
        <div className="journey-flow" aria-hidden>
          <span className="flow-chip flow-chip-text">your sentence</span>
          <span className="flow-line">
            <span className="flow-dot" />
          </span>
          <span className="flow-chip flow-chip-parse">parser</span>
          <span className="flow-line">
            <span className="flow-dot flow-dot-2" />
          </span>
          <span className="flow-chip flow-chip-graph">semantic graph</span>
        </div>
        <div className="journey-steps">
          <Reveal delay={0}>
            <article className="journey-card">
              <span className="journey-num">01</span>
              <h3>Write or paste</h3>
              <p>Start a document from scratch or paste existing text. The editor splits it into sentences and keeps your place as you work.</p>
            </article>
          </Reveal>
          <Reveal delay={120}>
            <article className="journey-card">
              <span className="journey-num">02</span>
              <h3>The parser builds the graph</h3>
              <p>A parser adapter turns each sentence into a semantic graph — events, entities and roles — stored alongside the text that produced it.</p>
            </article>
          </Reveal>
          <Reveal delay={240}>
            <article className="journey-card">
              <span className="journey-num">03</span>
              <h3>Watch and debug</h3>
              <p>The graph view renders the structure next to your text; debug mode records every decision the editor took, step by step.</p>
            </article>
          </Reveal>
        </div>
        <Reveal delay={150}>
          <p className="journey-note">
            The platform is in early development: the language models behind the parsing pipeline
            are not finished yet, so the editor currently runs a placeholder parser while the
            structure, editor and debug tooling are proven end to end.
          </p>
        </Reveal>
      </section>

      <RegisterCard />

      <SiteFooter note="Every account can use the editor and create documents. Limits (quotas) can be assigned per person later." />
    </div>
  );
}

// The demo card: the same sentence shown as a graph or as its PENMAN source,
// switchable with one click.
function DemoCard() {
  const [view, setView] = useState<"graph" | "penman">("graph");
  return (
    <div className="demo-card">
      <div className="demo-head">
        <div className="demo-sentence">
          <span className="demo-quote-mark" aria-hidden>“</span>
          Pay attention to recent hits, timeless classics, and even lesser-known gems
          that could surprise and delight the audience.
        </div>
        <div className="demo-toggle" role="tablist" aria-label="Demo view">
          <button
            role="tab"
            aria-selected={view === "graph"}
            className={view === "graph" ? "demo-tab active" : "demo-tab"}
            onClick={() => setView("graph")}
          >
            Graph
          </button>
          <button
            role="tab"
            aria-selected={view === "penman"}
            className={view === "penman" ? "demo-tab active" : "demo-tab"}
            onClick={() => setView("penman")}
          >
            PENMAN
          </button>
        </div>
      </div>
      {view === "graph" ? (
        <LandingDemoGraph />
      ) : (
        <PenmanView code={DEMO_PENMAN} />
      )}
      <div className="demo-caption">
        <span className="demo-caption-title">
          {view === "graph" ? "What the editor sees" : "What the editor stores"}
        </span>
        {view === "graph"
          ? "One graph per sentence — roles, number, person, aspect and mode: everything the parse finds is kept."
          : "The PENMAN source behind the graph — the same structure, in the form the models read."}
      </div>
    </div>
  );
}

const FEATURES = [
  {
    title: "Write or paste",
    body: "Start a document from scratch or paste existing text. The editor splits it into sentences and keeps your place as you work.",
    tone: "blue",
    icon: (
      <>
        <path d="M12 20h9" />
        <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />
      </>
    ),
  },
  {
    title: "See the graph",
    body: "Each sentence is parsed into a graph: events and entities as nodes, their roles as edges. You watch the structure build as you type, and re-parse on demand.",
    tone: "green",
    icon: (
      <>
        <circle cx="5" cy="6" r="2.5" />
        <circle cx="19" cy="6" r="2.5" />
        <circle cx="12" cy="18" r="2.5" />
        <path d="M6.5 8 10.5 16M17.5 8 13.5 16M7.5 6h9" />
      </>
    ),
  },
  {
    title: "Debug the decisions",
    body: "Debug mode shows how the editor reasons: which model handled the sentence, what it decided at each stage, and why a parse succeeded or failed.",
    tone: "red",
    icon: (
      <>
        <path d="M4 17V7M4 17h16M9 17v-6M14 17V9M19 17v-4" />
      </>
    ),
  },
] as const;

function RegisterCard() {
  const register = useRegister();
  const [email, setEmail] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = () => {
    setError(null);
    register.mutate(
      { email, displayName },
      {
        onError: (err) => setError(err instanceof ApiError ? err.message : "Could not create the account"),
      },
    );
  };

  return (
    <section className="register-panel" id="create-account">
      <Reveal className="register-inner">
        <div className="register-copy">
          <h2>Create your account</h2>
          <p>
            Register in seconds and start writing right away. Every account can use the editor and
            create documents.
          </p>
        </div>
        {register.data ? (
          <p className="register-done">
            Account created. Now <a href={endpoints.signIn}>sign in</a> and start writing.
          </p>
        ) : (
          <div className="register-form">
            <input
              className="input input-dark"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <input
              className="input input-dark"
              placeholder="Your name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
            <button
              className="button hero-cta register-submit"
              onClick={submit}
              disabled={register.isPending || !email || !displayName}
            >
              Create account
            </button>
            {error && <p className="error-text register-error">{error}</p>}
          </div>
        )}
      </Reveal>
    </section>
  );
}
