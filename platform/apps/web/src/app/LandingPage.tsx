import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { endpoints } from "@semproj/contracts";
import { authApi } from "../lib/editor-api";
import { ApiError } from "../lib/api";
import { LandingDemoGraph, PenmanView } from "./LandingDemoGraph";
import { SiteFooter, SiteHeader } from "./SiteChrome";

// Public landing page: the project, one example, the ways in, the data, and the
// account form. Figures are from the project READMEs as of 2026-12-06; each one
// says what it counts.

function useRegister() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: authApi.register,
    retry: false,
    // nothing cached for signed-out visitors, but keep the cache coherent anyway
    onSuccess: () => queryClient.removeQueries(),
  });
}

export function LandingPage() {
  const options = useQuery({
    queryKey: ["auth-options"],
    queryFn: authApi.options,
    staleTime: 600_000,
  });
  // Until the answer arrives (or if it fails) the account form stays hidden: sign-in always works.
  const selfRegister = options.data?.selfRegister === true;
  return (
    <div className="landing">
      <SiteHeader showSignIn={false} />

      <main className="landing-main">
        <section className="hero" aria-labelledby="hero-title">
          <div className="hero-copy">
            <h1 id="hero-title">Edit the meaning of a text, not only its words.</h1>
            <p className="hero-lead">
              The editor parses each sentence into a semantic graph. You change the graph, and only
              the part you asked about changes.
            </p>
            <div className="hero-actions">
              <a className="btn-primary" href={endpoints.signIn}>
                Sign in to write
              </a>
              {selfRegister && (
                <a className="text-link" href="#create-account">
                  Create an account
                </a>
              )}
            </div>
          </div>

          <figure className="hero-figure">
            <LandingDemoGraph />
            <figcaption>
              The graph of one sentence from our documents: “Once upon a time there was a big green
              caterpillar.” Each box is a concept or an entity, each arrow a role.
            </figcaption>
          </figure>
        </section>

        <section className="landing-section" aria-labelledby="project-title">
          <h2 id="project-title">What the project is</h2>
          <p className="lede">
            This is a semester project at EURECOM. The goal is a small language model that edits a
            document by editing a graph of its meaning, so a rewrite cannot change more than was
            asked.
          </p>
          <p>
            That needs three parts: a parser that turns each sentence into a graph, a document layer
            that links the sentences, and editing tools that check the result. A sentence goes to
            the parser, the graph is aligned to the words, and document links join the sentences.
            Editing the graph is the step that is not built yet.
          </p>
        </section>

        <section className="landing-section" aria-labelledby="anatomy-title">
          <h2 id="anatomy-title">One sentence, three layers</h2>
          <p className="lede">
            Shown on sentences from one of our documents (d0185). The graph holds the meaning, the
            alignment ties it to the words, and the document layer links it to the sentences around
            it.
          </p>

          <div className="anatomy-block">
            <h3>The sentence and its alignment</h3>
            <p className="sentence-line">
              Once upon a <span className="aligned">time</span> there was a{" "}
              <span className="aligned">big</span> <span className="aligned">green</span>{" "}
              <span className="aligned">caterpillar</span>.
            </p>
            <p className="note">
              Underlined words are aligned to a node. Word positions below are counted from 1;
              position 0 means the node has no word of its own.
            </p>
            <table className="align-table">
              <thead>
                <tr>
                  <th scope="col">Node</th>
                  <th scope="col">Position</th>
                  <th scope="col">Word</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>
                    <code>s1c</code>
                  </td>
                  <td>
                    <code>10-10</code>
                  </td>
                  <td>caterpillar</td>
                </tr>
                <tr>
                  <td>
                    <code>s1b</code>
                  </td>
                  <td>
                    <code>8-8</code>
                  </td>
                  <td>big</td>
                </tr>
                <tr>
                  <td>
                    <code>s1g</code>
                  </td>
                  <td>
                    <code>9-9</code>
                  </td>
                  <td>green</td>
                </tr>
                <tr>
                  <td>
                    <code>s1t</code>
                  </td>
                  <td>
                    <code>4-4</code>
                  </td>
                  <td>time</td>
                </tr>
                <tr>
                  <td>
                    <code>s1e</code>
                  </td>
                  <td>
                    <code>0-0</code>
                  </td>
                  <td>no word: the existence itself</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div className="anatomy-block">
            <h3>The sentence graph in PENMAN</h3>
            <PenmanView code={EXAMPLE_S1} />
          </div>

          <div className="anatomy-block">
            <h3>Links between sentences</h3>
            <p className="note">
              The document layer says how sentence 2 (“He was very comfortable living in his big
              green house.”) relates to sentence 1. Its person is the same entity as the
              caterpillar, and its events come after the first sentence. These links are silver:
              generated and checked, not yet reviewed by a person.
            </p>
            <PenmanView code={EXAMPLE_DOC_LEVEL} />
          </div>

          <div className="anatomy-block">
            <h3>Reading the syntax</h3>
            <dl className="syntax-list">
              <dt>
                <code>(s1c / caterpillar</code>
              </dt>
              <dd>
                A node named <code>s1c</code> with the concept <code>caterpillar</code>. The name is
                a label inside this graph only.
              </dd>
              <dt>
                <code>:ARG2</code>, <code>:mod</code>, <code>:temporal</code>
              </dt>
              <dd>
                Roles on the edges. <code>:ARG</code> roles are numbered arguments of a PropBank
                frame; <code>:mod</code> adds a modifier.
              </dd>
              <dt>
                <code>:aspect state</code>
              </dt>
              <dd>
                Whether the event is a state, a performance, a habit and so on. This is one of the
                parser's weakest values.
              </dd>
              <dt>
                <code>:modal-strength full-affirmative</code>
              </dt>
              <dd>The author presents the event as true. Negation and doubt use other values.</dd>
              <dt>
                <code>:same-entity</code>, <code>:after</code>
              </dt>
              <dd>
                Document-level relations: the same entity in two sentences, and the time order of
                two events.
              </dd>
            </dl>
          </div>
        </section>

        <section className="landing-section" aria-labelledby="modes-title">
          <h2 id="modes-title">Who uses what</h2>
          <p className="lede">
            Access is granted per person. Three modes are planned. Only the second one exists today.
          </p>
          <table className="modes-table">
            <thead>
              <tr>
                <th scope="col">Mode</th>
                <th scope="col">Status</th>
                <th scope="col">What you see</th>
                <th scope="col">For whom</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td data-label="Mode">
                  <strong>Writer</strong>
                </td>
                <td data-label="Status" className="status-planned">
                  Planned
                </td>
                <td data-label="What you see">The text only: no graph, no PENMAN</td>
                <td data-label="For whom">People who edit documents</td>
              </tr>
              <tr>
                <td data-label="Mode">
                  <strong>Writer with graph</strong>
                </td>
                <td data-label="Status" className="status-available">
                  Available today
                </td>
                <td data-label="What you see">
                  The text, a graph per sentence, the PENMAN source, and with the debug permission,
                  the decision trace
                </td>
                <td data-label="For whom">People who want to see the structure of their writing</td>
              </tr>
              <tr>
                <td data-label="Mode">
                  <strong>Developer</strong>
                </td>
                <td data-label="Status" className="status-planned">
                  Planned
                </td>
                <td data-label="What you see">
                  Our documents, with graphs, alignments and document links, which can be annotated
                </td>
                <td data-label="For whom">Team members building the dataset</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section className="landing-section" aria-labelledby="data-title">
          <h2 id="data-title">Where the data comes from</h2>
          <div className="stat-row">
            <div className="stat">
              <span className="stat-num">490</span>
              <span className="stat-label">
                documents in the open-licence corpus, 20,843 sentences
              </span>
            </div>
            <div className="stat">
              <span className="stat-num">40</span>
              <span className="stat-label">
                training documents, 864 sentences; 20 of them not fully reviewed yet
              </span>
            </div>
            <div className="stat">
              <span className="stat-num">60</span>
              <span className="stat-label">
                new documents, 1,418 sentences, parsed; not reviewed yet
              </span>
            </div>
          </div>

          <div className="two-col">
            <div>
              <h3>The UMR release we started from</h3>
              <p className="note">Licence CC BY-SA 4.0. Used as the base; not edited.</p>
              <ul className="limit-list">
                <li>
                  287 gold training sentences from 24 documents; about half come from one
                  conversation.
                </li>
                <li>
                  1,502 silver sentences, converted automatically from AMR. They have almost no
                  aspect values and no manual check.
                </li>
                <li>
                  Dev has 62 gold sentences and test 61. Differences of one or two points between
                  runs are noise.
                </li>
                <li>Only 7 documents have a document-level annotation.</li>
              </ul>
            </div>
            <div>
              <h3>What the baseline gets wrong</h3>
              <p className="note">
                BART-large trained on the release: dev Smatch 0.506, test 0.467.
              </p>
              <ul className="limit-list">
                <li>
                  <strong>Missing content:</strong> recall is below precision on both splits.
                </li>
                <li>
                  <strong>Extra say-01 roots:</strong> 12 predicted against 6 gold on dev.
                </li>
                <li>
                  <strong>Extra person nodes:</strong> +13% on dev, +23% on test.
                </li>
                <li>
                  <strong>Aspect defaults to state:</strong> 28% more state nodes than gold on test.
                </li>
                <li>
                  <strong>Negation doubled:</strong> the same negation sits on two verbs.
                </li>
                <li>
                  <strong>Unstable across paraphrases:</strong> “I want to go home” and “I don't
                  want to go home” give the same verb different roles.
                </li>
              </ul>
            </div>
          </div>

          <p className="data-note">
            Only what a person has reviewed counts as gold. The chosen parser (Qwen3-1.7B with a
            LoRA adapter) scored Smatch 0.717 on our own 170 test sentences. That is a different
            test set from the release, so the two numbers cannot be compared directly.
          </p>
        </section>

        {selfRegister && <RegisterCard />}
      </main>

      <SiteFooter note="Every account can use the editor and create documents. Limits can be assigned per person later." />
    </div>
  );
}

// The example of docs/EXAMPLE_DOC_d0185.txt: sentence 1 graph, and the document
// layer for sentences 1 and 2.
const EXAMPLE_S1 = `(s1e / exist-91
    :ARG2 (s1c / caterpillar
        :mod (s1b / big)
        :mod (s1g / green))
    :temporal (s1t / time
        :mod (s1p / past))
    :aspect state
    :modal-strength full-affirmative)`;

const EXAMPLE_DOC_LEVEL = `; sentence 1
(s1s0 / sentence
    :modal ((root :modal author)
            (author :full-affirmative s1e)))

; sentence 2
(s2s0 / sentence
    :temporal ((s2c :after s1e)
            (s2l :overlap s2c))
    :modal ((author :full-affirmative s2c)
            (author :full-affirmative s2l))
    :coref ((s2p :same-entity s1c)))`;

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
        onError: (err) =>
          setError(err instanceof ApiError ? err.message : "Could not create the account"),
      },
    );
  };

  return (
    <section
      className="landing-section register-section"
      id="create-account"
      aria-labelledby="register-title"
    >
      <h2 id="register-title">Create an account</h2>
      <p className="lede">Any account can use the editor and create documents right away.</p>
      {register.data ? (
        <p className="register-done">
          Account created. <a href={endpoints.signIn}>Sign in</a> to continue.
        </p>
      ) : (
        <form
          className="register-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (email && displayName && !register.isPending) submit();
          }}
        >
          <label className="field">
            <span className="field-label">Email</span>
            <input
              className="input"
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label className="field">
            <span className="field-label">Name</span>
            <input
              className="input"
              placeholder="Your name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
            />
          </label>
          <button
            className="btn-primary"
            type="submit"
            disabled={register.isPending || !email || !displayName}
          >
            Create account
          </button>
          {error && (
            <p className="error-text register-error" role="alert">
              {error}
            </p>
          )}
        </form>
      )}
    </section>
  );
}
