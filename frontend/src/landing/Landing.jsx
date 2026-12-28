import { useCallback, useLayoutEffect, useMemo, useRef, useState } from "react";
import { ArrowRight, Check, Flag, Moon, Sun, TriangleAlert, X } from "lucide-react";
import { EXAMPLES, LEVEL, pct } from "../lib.js";
import demo from "./demo.json";
import { tokenizeLine } from "./highlight.js";
import "./landing.css";

// Every score, line range, finding and count on this page comes from demo.json: CodeGuard's own output on sample
// files written for the demonstration (backend/scripts/build_landing_demo.py). Nothing here invents or adjusts one.
const A = "student_a.py", B = "student_b.py";
const rep = demo.report;
const fileA = rep.files.find((f) => f.name === A);
const pairAB = rep.plagiarism.pairs.find((p) => (p.a === A && p.b === B) || (p.a === B && p.b === A));
const side = (p, name) => (p.a === name ? "a" : "b");
const srcLines = (name) => demo.sources[name].replace(/\n$/, "").split("\n");
const trained = rep.models.xgboost?.available || rep.models.codebert?.available;
const ENGINE_NAME = { xgboost: "trained XGBoost model", codebert: "CodeBERT model", heuristic: "heuristic engine" };
const genDate = new Date(`${demo.generated_at}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

const SIGNAL = { ai: "AI-style (experimental)", similarity: "Similarity", security: "Security" };
const LEVEL_ICON = { clear: Check, attention: TriangleAlert, review: X };
const LANG_NAME = { python: "Python", java: "Java", c: "C", cpp: "C++", javascript: "JavaScript" };
const SIGNAL_NAME = { docstring_ratio: "docstrings", type_hint_ratio: "type hints", main_guard: "__main__ guards", try_per_function: "try blocks" };
const range = ([a, b]) => (a === b ? `line ${a}` : `lines ${a}–${b}`);
const listOf = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

function Code({ src }) {
  const indent = src.match(/^\s*/)[0];
  return (
    <>
      <span className="ln-ind">{indent}</span>
      <span className="ln-code">
        {tokenizeLine(src.slice(indent.length)).map((t, j) => <span key={j} className={`tk-${t.t}`}>{t.v}</span>)}
        {src === "" && "\u200b"}
      </span>
    </>
  );
}

function Verdict({ level }) {
  const Icon = LEVEL_ICON[level];
  return <span className={`lp-verdict v-${level}`}><Icon size={14} aria-hidden />{LEVEL[level].label}</span>;
}

/* ================================================================ 1. hero: the marked-up sheet */
function heroNotes() {
  const notes = [];
  const mine = side(pairAB, A), theirs = mine === "a" ? "b" : "a";
  for (const bm of pairAB.block_matches) {
    notes.push({
      kind: "sim", start: bm[mine][0], end: bm[mine][1],
      label: `Matches ${B}, ${range(bm[theirs])}`,
      body: [{ data: `Score ${pct(pairAB.score)} (tokens ${pct(pairAB.token_similarity)}, structure ${pct(pairAB.ast_similarity)}).` }],
    });
  }
  for (const f of fileA.vulnerability.findings) {
    notes.push({ kind: "sec", start: f.line, end: f.line, label: `${f.cwe} · ${f.severity}`, body: [{ note: f.message }, { data: `Fix: ${f.fix}` }] });
  }
  return notes.sort((a, b) => a.start - b.start).map((n, i) => ({ ...n, n: i + 1, id: `hero-note-${i + 1}` }));
}

function Hero({ go }) {
  const lines = useMemo(() => srcLines(A), []);
  const notes = useMemo(heroNotes, []);
  const [active, setActive] = useState(null);
  const bodyRef = useRef(null), lineRefs = useRef([]), noteRefs = useRef([]), btnRefs = useRef([]);
  const [tops, setTops] = useState({});

  // Desktop: align each margin note with its first line, pushing a note down if the one above it is taller.
  const layout = useCallback(() => {
    if (!bodyRef.current || !window.matchMedia("(min-width: 900px)").matches) { setTops({}); return; }
    let floor = 0;
    const next = {};
    notes.forEach((nt, i) => {
      const li = lineRefs.current[nt.start - 1], el = noteRefs.current[i];
      if (!li || !el) return;
      const top = Math.max(li.offsetTop - 2, floor);
      next[nt.id] = top;
      floor = top + el.offsetHeight + 10;
    });
    setTops(next);
  }, [notes]);
  useLayoutEffect(() => {
    layout();
    const ro = new ResizeObserver(layout);
    if (bodyRef.current) ro.observe(bodyRef.current);
    return () => ro.disconnect();
  }, [layout, active]);

  const noteAt = (ln) => notes.find((x) => ln >= x.start && ln <= x.end);
  const onKey = (e, i) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      btnRefs.current[(i + (e.key === "ArrowDown" ? 1 : -1) + notes.length) % notes.length]?.focus();
    } else if (e.key === "Escape") { setActive(null); e.currentTarget.blur(); }
  };

  return (
    <section className="lp-hero" aria-labelledby="hero-h">
      <div className="hero-copy">
        <h1 id="hero-h">Check code submissions for copying and security risks.</h1>
        <p>
          CodeGuard lines submissions up against each other, so a copy still shows after its variables are renamed, and scans
          each file for risky patterns. It also gives an experimental AI-style score, which never changes the verdict.
        </p>
        <button className="lp-btn lg" onClick={() => go("analyze")}>Analyze code <ArrowRight size={17} aria-hidden /></button>
      </div>

      <figure className="sheet" onMouseLeave={() => setActive(null)}>
        <header className="sheet-h">
          <span className="mono"><b>{A}</b></span>
          <span className="sheet-meta">Python · {lines.length} lines · checked against {B}</span>
          <span className="sheet-hint" aria-hidden><span className="hint-fine">Hover or focus a marked line</span><span className="hint-touch">Tap a marked line</span></span>
        </header>
        <div className="sheet-b" ref={bodyRef}>
          <ol className="code" aria-label={`${A} source, with ${notes.length} marked passages`}>
            {lines.map((src, i) => {
              const ln = i + 1, nt = noteAt(ln), k = nt ? notes.indexOf(nt) : -1;
              const cls = ["lp-ln", nt && `is-${nt.kind}`, nt && ln === nt.start && "r-start", nt && ln === nt.end && "r-end",
                nt && active === k && "is-active"].filter(Boolean).join(" ");
              return (
                <li key={ln} className={cls} ref={(el) => (lineRefs.current[i] = el)} onMouseEnter={nt ? () => setActive(k) : undefined}>
                  <span className="ln-no" aria-hidden>{ln}</span>
                  <span className="ln-mark">
                    {nt && ln === nt.start && (
                      <button ref={(el) => (btnRefs.current[k] = el)} className="ref" aria-expanded={active === k} aria-controls={nt.id}
                        aria-label={`Note ${nt.n}, ${range([nt.start, nt.end])}: ${nt.label}`}
                        onFocus={() => setActive(k)} onClick={() => setActive(active === k ? null : k)} onKeyDown={(e) => onKey(e, k)}>
                        {nt.n}
                      </button>
                    )}
                  </span>
                  <code className={`ln-src${nt?.kind === "sec" ? " has-pen" : ""}`}><Code src={src} /></code>
                  <span className="ln-br" aria-hidden />
                </li>
              );
            })}
          </ol>
          <ol className="lp-notes" aria-label="Margin notes">
            {notes.map((nt, i) => (
              <li key={nt.id} id={nt.id} ref={(el) => (noteRefs.current[i] = el)} className={`lp-note is-${nt.kind}${active === i ? " is-active" : ""}`}
                style={tops[nt.id] != null ? { "--top": `${tops[nt.id]}px` } : undefined} onMouseEnter={() => setActive(i)}>
                <p className="note-h"><span className="ref ref-static" aria-hidden>{nt.n}</span><span className="note-label">{nt.label}</span></p>
                <div className="note-b" hidden={active !== i}>
                  {nt.body.map((t, j) => <p key={j} className={t.data ? "note-data" : undefined}>{t.data || t.note}</p>)}
                </div>
              </li>
            ))}
          </ol>
        </div>
        <footer className="sheet-f">
          <Verdict level={fileA.verdict.level} />
          <ul className="lp-signals">
            {fileA.verdict.signals.map((s) => (
              <li key={s.signal} className={s.flagged && !s.experimental ? "flagged" : undefined}>
                {s.flagged && !s.experimental && <Flag size={12} aria-hidden className="sig-flag" />}<span className="sig-k">{SIGNAL[s.signal] || s.signal}</span> {s.summary}
                {s.flagged && <span className="sr"> (flagged)</span>}
              </li>
            ))}
          </ul>
        </footer>
      </figure>
      <p className="hero-cap">
        The sample files on this page were written for the demonstration. Marks, notes and scores are CodeGuard {demo.version}’s
        unedited output, generated {genDate}. The AI-style score came from the {ENGINE_NAME[fileA.ai.engine] || fileA.ai.engine}
        {trained ? "" : " (no trained model was loaded)"}.
      </p>
    </section>
  );
}

/* ================================================================ 2. side by side: a renamed copy, linked */
function MatchDemo() {
  const linesA = useMemo(() => srcLines(A), []), linesB = useMemo(() => srcLines(B), []);
  const sa = side(pairAB, A), sb = sa === "a" ? "b" : "a";
  const blocks = useMemo(() => pairAB.block_matches.map((bm, i) => ({ n: i + 1, a: bm[sa], b: bm[sb] })), [sa, sb]);
  const [active, setActive] = useState(null);
  const midRef = useRef(null), refsA = useRef([]), refsB = useRef([]);
  const [geo, setGeo] = useState({ h: 1, bands: [] });

  const measure = useCallback(() => {
    const mid = midRef.current;
    if (!mid || !mid.offsetWidth) { setGeo({ h: 1, bands: [] }); return; }
    const top = mid.getBoundingClientRect().top;
    const y = (el, edge) => (el ? el.getBoundingClientRect()[edge] - top : 0);
    setGeo({
      h: mid.offsetHeight || 1,
      bands: blocks.map((b) => ({
        n: b.n, a1: y(refsA.current[b.a[0] - 1], "top"), a2: y(refsA.current[b.a[1] - 1], "bottom"),
        b1: y(refsB.current[b.b[0] - 1], "top"), b2: y(refsB.current[b.b[1] - 1], "bottom"),
      })),
    });
  }, [blocks]);
  useLayoutEffect(() => {
    measure();
    const ro = new ResizeObserver(measure);
    if (midRef.current) ro.observe(midRef.current.parentElement);
    return () => ro.disconnect();
  }, [measure]);

  const blockAt = (ln, key) => blocks.find((b) => ln >= b[key][0] && ln <= b[key][1]);
  const column = (name, lines, key, refs) => (
    <div className={`md-col md-${key}`}>
      <p className="md-file mono">{name}</p>
      <ol className="code md-code" aria-label={`${name} source`}>
        {lines.map((src, i) => {
          const ln = i + 1, b = blockAt(ln, key);
          const cls = ["md-ln", b && "in-block", b && ln === b[key][0] && "r-start", b && ln === b[key][1] && "r-end", b && active === b.n && "is-active"]
            .filter(Boolean).join(" ");
          return (
            <li key={ln} className={cls} ref={(el) => (refs.current[i] = el)} onMouseEnter={b ? () => setActive(b.n) : undefined}>
              <span className="ln-no" aria-hidden>{ln}</span>
              <span className="ln-mark">{b && ln === b[key][0] && <span className="ref ref-static" aria-hidden>{b.n}</span>}</span>
              <code className="ln-src"><Code src={src} /></code>
            </li>
          );
        })}
      </ol>
    </div>
  );
  const W = 64;

  return (
    <section className="lp-sec" aria-labelledby="md-h">
      <div className="lp-sec-head">
        <p className="sec-no" aria-hidden>2</p>
        <div>
          <h2 id="md-h">A renamed copy still lines up.</h2>
          <p className="sec-lede">
            {B} renames every function and variable in {A}, and rewrites the query with a placeholder. CodeGuard still links the
            blocks whose syntax tree is the same.
          </p>
        </div>
      </div>

      <div className="md" onMouseLeave={() => setActive(null)}>
        {column(A, linesA, "a", refsA)}
        <div className="md-mid" ref={midRef} aria-hidden>
          <svg width="100%" height="100%" preserveAspectRatio="none" viewBox={`0 0 ${W} ${geo.h}`}>
            {geo.bands.map((b) => (
              <path key={b.n} className={`md-band${active === b.n ? " is-active" : ""}`} onMouseEnter={() => setActive(b.n)}
                d={`M0 ${b.a1} C${W / 2} ${b.a1} ${W / 2} ${b.b1} ${W} ${b.b1} L${W} ${b.b2} C${W / 2} ${b.b2} ${W / 2} ${b.a2} 0 ${b.a2} Z`} />
            ))}
          </svg>
        </div>
        {column(B, linesB, "b", refsB)}
      </div>

      <div className="md-foot">
        <ol className="md-links" aria-label="Linked blocks">
          {blocks.map((b) => (
            <li key={b.n}>
              <button className={`md-link${active === b.n ? " is-active" : ""}`} aria-pressed={active === b.n}
                onFocus={() => setActive(b.n)} onBlur={() => setActive(null)} onMouseEnter={() => setActive(b.n)}
                onClick={() => setActive(active === b.n ? null : b.n)}>
                <span className="ref ref-static" aria-hidden>{b.n}</span>
                <span><span className="mono">{A}</span> {range(b.a)} <span aria-hidden>↔</span><span className="sr"> matches </span> <span className="mono">{B}</span> {range(b.b)}</span>
              </button>
            </li>
          ))}
        </ol>
        <p className="md-score">
          Pair score <b>{pct(pairAB.score)}</b> · tokens {pct(pairAB.token_similarity)} · structure {pct(pairAB.ast_similarity)}
          {pairAB.flagged && <> · <span className="flag-txt"><Flag size={12} aria-hidden /> flagged</span> (threshold {pct(rep.plagiarism.threshold)})</>}
        </p>
        <p className="md-aside">
          <i className="mono">find_student()</i> and <i className="mono">lookup()</i> are not linked as a block, because the rewritten
          query changed their structure. The tokens they still share count toward the token score.
        </p>
      </div>
    </section>
  );
}

/* ================================================================ 3. how it works */
function Pipeline() {
  const langs = listOf(demo.languages.map((l) => LANG_NAME[l] || l));
  const steps = [
    ["Parse", `Each file is read with a tree-sitter grammar (${langs}) and turned into normalised tokens and a syntax tree.`],
    ["Compare", "Every pair of files is compared twice: fingerprints of token runs, and matching syntax-tree blocks, which survive renaming and reordering."],
    ["Scan", "Each file is checked against CWE-tagged rules: patterns for injection, unsafe deserialisation, weak hashing and similar mistakes."],
    ["Report", null],
  ];
  return (
    <section className="lp-sec" aria-labelledby="hw-h">
      <div className="lp-sec-head">
        <p className="sec-no" aria-hidden>3</p>
        <div><h2 id="hw-h">How it works</h2></div>
      </div>
      <ol className="pipe">
        {steps.map(([t, d], i) => (
          <li key={t}>
            <p className="pipe-n" aria-hidden>{i + 1}</p>
            <h3>{t}</h3>
            {d ? <p>{d}</p> : (
              <p>Each file gets a verdict, <Verdict level="clear" /> <Verdict level="attention" /> or <Verdict level="review" />, with the
                lines behind every flag, a suggested fix and the experimental AI-style score.</p>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

/* ================================================================ 4. limits */
function Limits() {
  const sig = demo.heuristic_signals;
  const pyOnly = listOf(sig.python_only.map((s) => SIGNAL_NAME[s] || s));
  const miss = demo.scanner_miss;
  const missLines = miss.code.replace(/\n$/, "").split("\n");
  const nMiss = miss.findings.length;
  return (
    <section className="lp-sec" aria-labelledby="lim-h">
      <div className="lp-sec-head">
        <p className="sec-no" aria-hidden>4</p>
        <div><h2 id="lim-h">What the marks can’t tell you</h2></div>
      </div>
      <ul className="limits">
        <li>
          <h3>The AI-style score is experimental.</h3>
          <div>
            <p>
              For Python it comes from an XGBoost model trained on qwen2.5-coder:3b output against human contest solutions,
              100 problems. On 15 held-out problems: precision 0.98, recall 0.92, false positive rate 1.8%. But it flags 70% of
              human-written Python standard-library functions, so it recognises code that resembles that model’s contest
              answers, not AI code in general. The AI solutions it was trained on were not checked for correctness.
            </p>
            <p>
              Other languages get a heuristic that weighs {sig.total} style signals; {sig.python_only.length} of them ({pyOnly}) only
              apply to Python.
            </p>
            <p className="lim-fact">
              The score never raises a verdict: Attention and Review come from similarity and security only.
              {trained ? "" : " No trained model was loaded for the sample above, so its score came from the heuristic engine."}
            </p>
          </div>
        </li>
        <li>
          <h3>The scanner matches patterns.</h3>
          <div>
            <p>
              It does not run the code or follow data through it. The query below is the same injection as line 17 of the first
              sample, split over three lines. CodeGuard returned {nMiss === 0 ? "no finding" : `${nMiss} finding${nMiss > 1 ? "s" : ""}`} for it.
            </p>
            <figure className="sheet mini">
              <header className="sheet-h"><span className="mono"><b>{miss.name}</b></span>
                <span className="sheet-meta">{nMiss} finding{nMiss === 1 ? "" : "s"}</span></header>
              <ol className="code" aria-label={`${miss.name} source`}>
                {missLines.map((src, i) => (
                  <li key={i} className="lp-ln"><span className="ln-no" aria-hidden>{i + 1}</span><span className="ln-mark" />
                    <code className="ln-src"><Code src={src} /></code><span className="ln-br" /></li>
                ))}
              </ol>
            </figure>
          </div>
        </li>
        <li>
          <h3>A flag is not proof.</h3>
          <div>
            <p>
              Shared starter code, a textbook solution or two students using the same notes can all produce a match. You can
              leave instructor starter files out of the comparison, but CodeGuard can’t tell you why two files match. Use the marks to
              decide what to read closely, then talk to the student.
            </p>
            <p className="lim-fact">Every report says so too: “{fileA.verdict.disclaimer}”</p>
          </div>
        </li>
      </ul>
    </section>
  );
}

/* ================================================================ page */
export default function Landing({ theme, toggleTheme, go, onExample }) {
  const ex = EXAMPLES[0];
  return (
    <div className="lp">
      <a className="skip" href="#lp-main">Skip to content</a>
      <header className="lp-top">
        <a className="lp-brand" href="#/" aria-label="CodeGuard home">CodeGuard</a>
        <nav className="lp-top-r" aria-label="Site">
          <a className="lp-link" href="#/dashboard">Dashboard</a>
          <button className="lp-icon" onClick={toggleTheme} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>
            {theme === "dark" ? <Sun size={17} aria-hidden /> : <Moon size={17} aria-hidden />}
          </button>
          <button className="lp-btn" onClick={() => go("analyze")}>Analyze code</button>
        </nav>
      </header>

      <main id="lp-main" tabIndex={-1}>
        <Hero go={go} />
        <MatchDemo />
        <Pipeline />
        <Limits />
        <section className="lp-sec lp-end" aria-labelledby="end-h">
          <h2 id="end-h">Check a set of submissions.</h2>
          <p>Paste code or upload files. Each one comes back marked up like the sample above.</p>
          <div className="end-row">
            <button className="lp-btn lg" onClick={() => go("analyze")}>Analyze code <ArrowRight size={17} aria-hidden /></button>
            <button className="lp-text-btn" onClick={() => onExample(ex.files, ex.title)}>or open the “{ex.title}” demo set</button>
          </div>
        </section>
      </main>

      <footer className="lp-foot">
        <span>CodeGuard {demo.version}</span>
        <nav aria-label="App pages"><a href="#/dashboard">Dashboard</a><a href="#/history">Reports</a><a href="#/rules">Rules</a><a href="#/models">Models</a></nav>
      </footer>
    </div>
  );
}
