# Provenance Guard — Planning Document

Written before implementation. This is the spec that all code in this repo implements
against, and the source material for AI-assisted code generation in Milestones 3–5.

---

## 1. Detection Signals

The system uses **three** distinct signals (the third is the ensemble stretch feature).
Each captures a genuinely different property of the text.

### Signal 1 — LLM-based classification (Groq, `llama-3.3-70b-versatile`)

- **What it measures:** Holistic semantic and stylistic coherence — does the text
  *read* like AI output? The model is prompted to assess tone, structure, hedging
  patterns, and "assistant voice," and to return a strict JSON object:
  `{"ai_likelihood": <float 0.0–1.0>, "reasoning": "<one sentence>"}`.
- **Output:** A float in [0, 1], where 1.0 = "almost certainly AI-generated."
- **Why it differs between human and AI text:** LLMs are strong at recognizing the
  registers, discourse patterns, and boilerplate structures typical of LLM output
  (balanced "on one hand / on the other" framing, summary-conclusion closers,
  relentless helpfulness).
- **Blind spot:** It is itself an LLM, so it over-flags formal, well-edited human
  prose (academic writing, professional copy, non-native speakers taught formal
  register) and can be fooled by AI text that was prompted to sound casual or was
  lightly human-edited. It also has run-to-run variance; we mitigate with
  `temperature=0`.
- **Failure mode:** If the API call fails or returns unparseable output, the signal
  returns `None` and is excluded from scoring (weights renormalize over the
  remaining signals).

### Signal 2 — Stylometric heuristics (pure Python)

- **What it measures:** Statistical *structure* of the text, independent of meaning.
  Three metrics, each normalized to [0, 1] where 1.0 = "more AI-like":
  1. **Sentence-length variance** (coefficient of variation of sentence word counts).
     AI text tends toward uniform sentence lengths; human writing swings between
     short punches and long rambles. Low variance → AI-like.
  2. **Type-token ratio** (unique words / total words, on a capped window).
     AI text often recycles a polished but narrow working vocabulary within a
     passage; very high *or* very low TTR is informative, but we map low
     burstiness in vocabulary → AI-like.
  3. **Punctuation regularity:** density of "informal" punctuation and casing
     signals (exclamation runs, ALL CAPS words, ellipses, missing terminal
     punctuation, lowercase sentence starts). Human casual writing is messy;
     AI output is typographically immaculate. Cleanliness → AI-like.
- **Output:** The mean of the three metric scores, a float in [0, 1].
- **Why it's distinct from Signal 1:** It is purely structural/statistical and never
  looks at meaning. Signal 1 is semantic; Signal 2 would give the same score to a
  text and its word-shuffled counterpart's statistics.
- **Blind spot:** Genre-sensitive. Formal human writing (legal, academic, technical)
  is *also* uniform and typographically clean, so it scores AI-like. Poetry with
  deliberate repetition and simple vocabulary scores AI-like. Very short texts
  (< 3 sentences) make variance meaningless — we widen uncertainty for short inputs.

### Signal 3 — Lexical AI-marker density (ensemble stretch)

- **What it measures:** Frequency of words and phrases that are statistically
  overrepresented in LLM output: "delve", "furthermore", "moreover",
  "it is important to note", "in today's fast-paced world", "tapestry",
  "transformative", "paradigm shift", "stakeholders", "in conclusion",
  hedging boilerplate ("it is worth noting"), and em-dash/semicolon overuse.
- **Output:** Marker hits per 100 words, squashed to [0, 1] via a saturating curve
  (0 hits → 0.0; ~4+ hits per 100 words → ≈1.0).
- **Why it's distinct:** Signal 1 judges gestalt, Signal 2 judges structure; this
  signal isolates *specific lexical tells* — a cheap, transparent, auditable check.
  Its output is fully explainable ("matched: 'delve', 'furthermore' ×2").
- **Blind spot:** Trivially evadable (an adversary just avoids the word list), and it
  false-positives on human writers who naturally use formal connectives — the same
  non-native-speaker risk as the other signals, concentrated. It contributes the
  smallest weight for exactly this reason.

### Combining signals

Weighted average of available signal scores:

| Signal | Weight | Rationale |
|---|---|---|
| LLM classification | 0.50 | Richest signal; sees semantics the others can't |
| Stylometrics | 0.30 | Independent structural evidence |
| Lexical markers | 0.20 | Cheap and transparent, but easiest to evade / most FP-prone |

If a signal is unavailable (e.g., Groq API failure), its weight is redistributed
proportionally across the remaining signals, and the response notes the degraded mode.

---

## 2. Uncertainty Representation

**What the combined score means:** `confidence` is the system's estimated probability
that the text is AI-generated. It is *not* "confidence in the verdict" — it is a
directional score. 0.95 = strong evidence of AI; 0.05 = strong evidence of human;
0.5 = the signals are genuinely uninformative or in conflict.

**Calibration approach:** Each signal is normalized to [0, 1] with 0.5 as its own
"uninformative" point before weighting, so a conflicted ensemble lands mid-range
rather than being dragged to an extreme by one loud signal. We additionally apply a
**short-text penalty**: for inputs under 60 words, the combined score is pulled 30%
of the way toward 0.5, because every signal is unreliable on short text.

**Thresholds (asymmetric by design):**

| Combined score | Attribution | Label variant |
|---|---|---|
| ≥ 0.75 | `likely_ai` | High-confidence AI |
| 0.35 – 0.75 | `uncertain` | Uncertain |
| ≤ 0.35 | `likely_human` | High-confidence human |

The "uncertain" band is deliberately wide and shifted upward: on a writing platform,
**a false positive (flagging a human as AI) is worse than a false negative**, so the
system demands more evidence (0.75) to say "likely AI" than to say "likely human"
(0.35). A 0.6 means "leaning AI, but we will not say so publicly" — the user-facing
label stays neutral and the appeal path is prominent.

**How we'll test that scores are meaningful:** Run the four calibration inputs from
the project spec (clearly-AI, clearly-human, formal-human borderline, edited-AI
borderline) plus our own additions, print all three signal scores and the combined
score for each, and verify: (a) clearly-AI scores ≥ 0.75, (b) clearly-human scores
≤ 0.35, (c) both borderline cases land in the uncertain band, (d) the ordering of
scores matches intuition. If a signal misbehaves, the per-signal printout identifies
which one.

---

## 3. Transparency Label Design

Exact text of the three variants, written before implementation. Each label leads
with what we know, states how sure we are in plain language, and (where a claim is
made about the creator) points to the appeal path.

**High-confidence AI (score ≥ 0.75):**

> **Likely AI-generated.** Our analysis found strong indicators that this piece was
> written by an AI tool rather than a person. Automated detection is not perfect —
> if you're the creator and you wrote this yourself, you can appeal this label and
> a human will review it.

**High-confidence human (score ≤ 0.35):**

> **Likely human-written.** Our analysis found strong indicators that this piece was
> written by a person. No detection system is perfect, but nothing here suggests AI
> generation.

**Uncertain (0.35 < score < 0.75):**

> **Origin unclear.** Our analysis couldn't confidently determine whether this piece
> was written by a person or generated by AI — the signals are mixed. We show this
> notice instead of guessing. If you're the creator, you can add a note or appeal to
> provide context.

Design notes: no raw numbers in the label (a non-technical reader can't act on
"0.62"); the uncertain label explicitly says *we chose not to guess*, which is the
honest framing; only the AI-claim label leads with the appeal CTA, because that is
the harmful-if-wrong case.

**Status footnote:** if the content has an appeal pending, every variant gains the
suffix: "*This label is under review following an appeal from the creator.*"

---

## 4. Appeals Workflow

- **Who can appeal:** The creator of the content (identified by `creator_id`
  matching the original submission — in a real system this would be an
  authenticated identity; here we trust the field).
- **What they provide:** `content_id` (from the original submission response) and
  `creator_reasoning` — free text explaining why they believe the classification
  is wrong. Reasoning is required and must be non-empty.
- **What the system does on receipt:**
  1. Looks up the original submission; 404 if unknown `content_id`.
  2. Rejects duplicates (one open appeal per content) with 409.
  3. Updates the content's status from `classified` → `under_review`.
  4. Writes an `appeal` event to the audit log, linked to the original decision's
     `content_id`, carrying the reasoning, the original attribution, and the
     original confidence — so a reviewer sees the full context in one entry.
  5. Returns a confirmation with an `appeal_id` and the new status.
- **What a human reviewer would see:** the appeal queue = all audit entries with
  `event: "appeal"`, each showing the original text hash, attribution, confidence,
  all three signal scores, and the creator's reasoning side by side. (Queue UI is
  out of scope; the data model supports it.)
- **No automated re-classification** — per spec, an appeal parks the content in
  `under_review` for a human.

---

## 5. Anticipated Edge Cases

1. **Minimalist or repetitive poetry.** A poem built on deliberate repetition and a
   small vocabulary ("so much depends / upon / a red wheel / barrow") has low
   sentence-length variance, low TTR, and clean punctuation — all three stylometric
   metrics read "AI-like" even though the text is quintessentially human. Mitigation:
   the short-text penalty pulls it toward uncertain, and the LLM signal usually
   recognizes poetic register; but this remains a documented false-positive risk.
2. **Formal prose by non-native English speakers.** Writers taught formal academic
   English use exactly the connectives in our lexical list ("furthermore",
   "moreover", "it is important to note") and produce uniform, typographically
   clean sentences. All three signals push AI-ward simultaneously — correlated
   error, the worst case for an ensemble. Mitigation: the asymmetric 0.75 threshold
   and the appeal path exist precisely for this case (our appeal test uses it).
3. **Very short submissions** (a two-line caption): variance and TTR are
   statistically meaningless. Mitigation: short-text penalty toward 0.5 → lands
   in "uncertain" rather than a confident wrong answer.
4. **Lightly human-edited AI text:** a human pass removes lexical tells and roughs
   up the structure, degrading Signals 2 and 3; the LLM signal alone usually isn't
   enough to clear 0.75. Expected (and accepted) behavior: "uncertain."

---

## Architecture

```
SUBMISSION FLOW
                        raw text + creator_id
  Client ── POST /submit ──────────────────────► Flask app (rate limit: 10/min, 100/day)
                                                     │  raw text
                          ┌──────────────────────────┼───────────────────────────┐
                          ▼                          ▼                           ▼
                 Signal 1: Groq LLM         Signal 2: Stylometrics      Signal 3: Lexical markers
                 (semantic gestalt)         (structural statistics)     (AI-phrase density)
                          │ score 0–1                │ score 0–1                 │ score 0–1
                          └──────────────────────────┼───────────────────────────┘
                                                     ▼
                                        Confidence scorer (weighted 0.5/0.3/0.2,
                                        short-text penalty, threshold bands)
                                                     │ combined score + attribution
                                                     ▼
                                        Label generator (3 variants by band)
                                                     │ label text
                                                     ▼
                                   SQLite: submissions row + audit_log entry
                                                     │
                                                     ▼
                    JSON response: {content_id, attribution, confidence,
                                    signal_scores, label}

APPEAL FLOW
                     content_id + creator_reasoning
  Client ── POST /appeal ──────────────────────► Flask app
                                                     │ lookup original submission
                                                     ▼
                                   SQLite: submissions.status → "under_review"
                                                     │ appeal event (reasoning +
                                                     │ original decision context)
                                                     ▼
                                             audit_log entry
                                                     │
                                                     ▼
                    JSON response: {appeal_id, content_id, status: "under_review"}

AUDIT VISIBILITY
  Client ── GET /log ──► Flask app ──► SQLite audit_log ──► JSON {entries: [...]}
```

**Narrative:** A submission enters through the rate-limited `POST /submit` endpoint,
fans out to three independent signal functions, and their scores are combined by the
confidence scorer into a single calibrated score that selects both the attribution
band and the transparency label; the full decision (all signal scores, combined
score, label) is persisted to SQLite and returned to the caller. An appeal enters
through `POST /appeal` with the original `content_id`, flips the stored status to
`under_review`, and appends an appeal event to the same audit log so the original
decision and the contest are linked.

---

## API Surface

| Endpoint | Body | Returns |
|---|---|---|
| `POST /submit` | `{"text": str, "creator_id": str}` | `{content_id, attribution, confidence, signal_scores, label, status}` |
| `POST /appeal` | `{"content_id": str, "creator_reasoning": str}` | `{appeal_id, content_id, status: "under_review", message}` |
| `GET /log` | — (optional `?limit=N`) | `{entries: [audit entries, newest first]}` |
| `GET /health` | — | `{status: "ok"}` |

Errors: 400 missing/empty fields, 404 unknown `content_id`, 409 duplicate appeal,
429 rate limit exceeded.

---

## AI Tool Plan

**M3 — submission endpoint + first signal.**
Provide: the *Detection Signals* section (Signal 1 spec, including the exact JSON
output contract) + the architecture diagram + the API surface table.
Ask for: the Flask app skeleton with `POST /submit`, `GET /log`, and `GET /health`
stubs; the SQLite storage module; and the Groq signal function returning
`{"ai_likelihood": float, "reasoning": str}` parsed to a 0–1 float.
Verify: call the signal function directly (standalone script) on 2–3 inputs and
inspect raw outputs before wiring into the route; confirm the route returns
`content_id`, attribution, placeholder confidence, placeholder label; confirm each
submit writes one structured audit row visible via `GET /log`.

**M4 — second/third signals + confidence scoring.**
Provide: *Detection Signals* (Signals 2 and 3 specs) + *Uncertainty Representation*
(weights, short-text penalty, exact thresholds) + the diagram.
Ask for: the stylometric function, the lexical-marker function, and the scoring
module combining all three per the weight table and thresholds.
Verify: run the 4 spec calibration inputs, print per-signal + combined scores;
check clearly-AI ≥ 0.75, clearly-human ≤ 0.35, both borderlines in the uncertain
band, and that the generated thresholds match this document *exactly* (AI tools
tend to substitute their own "reasonable" cutoffs — diff against the table above).

**M5 — production layer.**
Provide: *Transparency Label Design* (verbatim label texts) + *Appeals Workflow* +
the diagram.
Ask for: the label generation function mapping score → exact label text, the
`POST /appeal` endpoint, and Flask-Limiter wiring (`memory://` storage,
`10 per minute; 100 per day` on `/submit`).
Verify: force all three label variants with chosen inputs and diff the returned
text against this document character-for-character; submit an appeal and confirm
`GET /log` shows `status: "under_review"` with reasoning populated; fire 12 rapid
submissions and confirm requests 11–12 return 429.

---

## Stretch Features

**Ensemble detection (planned before implementation, per spec):** 3 signals with the
documented 0.50 / 0.30 / 0.20 weighting above, weight renormalization on signal
failure, and per-signal scores exposed in both the API response and the audit log.
Other stretch features (provenance certificate, dashboard, multi-modal) are out of
scope for this submission.
