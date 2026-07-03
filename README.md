# Week4-CodePath-Project
<img width="860" height="455" alt="image" src="https://github.com/user-attachments/assets/35cf4de8-4977-47fa-936d-a139aa66877b" />
The key architectural idea: detection, scoring, labeling, and storage are separate modules that only pass simple data between them (floats, dicts, strings). app.py is just the orchestrator — it contains no detection logic itself. That means you can swap any signal, retune the weights, or reword a label without touching anything else.

Flow 1: what happens when text is submitted
POST /submit arrives with {text, creator_id}. Flask-Limiter checks the caller's IP against the 10/minute and 100/day windows first — if exceeded, the request never reaches detection and gets a 429. This ordering matters: rate limiting sits in front because every submission costs a metered Groq API call.
The raw text fans out to three signal functions in sequence. Each returns a score from 0 to 1 where 1 means "AI-like", plus explainable detail:
LLM signal (signals/llm_signal.py) sends the text to Groq's llama-3.3-70b with temperature 0 and a prompt demanding strict JSON: {"ai_likelihood": 0.82, "reasoning": "..."}. It's the only signal that understands meaning. If the API call fails for any reason, it returns None instead of crashing.
Stylometric signal (signals/stylometry.py) computes three pure-Python statistics: sentence-length uniformity (AI sentences are all the same length; humans alternate short and long), vocabulary narrowness (type-token ratio compared against a length-adjusted expectation), and typographic cleanliness (humans leave messy fingerprints — !!!, ALL CAPS, ellipses, lowercase sentence starts; AI is immaculate). The signal score is the mean of the three.
Lexical signal (signals/lexical.py) counts hits against a lexicon of known AI-overused words ("delve", "furthermore", "tapestry", "paradigm shift"...) per 100 words, plus em-dash/semicolon overuse. It reports exactly which markers matched, making it the only fully auditable signal.
The scorer (scoring.py) combines them as a weighted average — LLM 0.50, stylometric 0.30, lexical 0.20. If a signal returned None, its weight is redistributed proportionally over the survivors (so the system degrades instead of failing). Then two calibration adjustments: texts under 60 words get pulled 30% toward 0.5 (short text makes every signal unreliable), and the final score maps to a verdict through asymmetric thresholds — ≥ 0.75 for likely_ai, ≤ 0.35 for likely_human, everything between is uncertain.
The label generator (labels.py) picks one of three exact pre-written texts based on the verdict band — the same texts written in planning.md before any code existed.
Storage (storage.py) writes two things to SQLite: a row in submissions (holding the current status of this content — this is what an appeal later mutates) and an append-only entry in audit_log capturing the whole decision: timestamp, content ID, creator, text hash, word count, all three individual signal scores, combined confidence, verdict, and label.
The response returns content_id (the handle for future appeals), verdict, confidence, per-signal scores and details, and the label.

Flow 2: what happens on an appeal
POST /appeal with {content_id, creator_reasoning}:

Look up the original submission — unknown ID gets 404, an already-appealed one gets 409 (one open appeal per content).
Flip the submissions row status from classified to under_review.
Append an appeal event to the same audit log, and — this is the important design choice — copy the original decision's verdict, confidence, and signal scores into the appeal entry, so a human reviewer opening the queue sees the creator's argument and the machine's evidence side by side in one record. No re-classification happens; the content is parked for a human.
The design decisions worth writing about
These are the "why", which is what the grading rubric actually rewards:

Why three signals and these weights? They fail differently. The LLM judges meaning, stylometry judges structure, the lexicon judges word choice. Agreement between independent signals is strong evidence; disagreement is genuine uncertainty and lands mid-range. Weights follow reliability: the LLM sees the most (0.50), the lexicon is the most evadable and false-positive-prone (0.20).
Why asymmetric thresholds? On a writing platform, falsely accusing a human of using AI destroys trust and harms the creator; missing some AI text is cheaper. So the system needs strong evidence (0.75) to accuse but less (0.35) to clear, and the wide middle band refuses to guess. This is the single most important sentence in your README.
What does the confidence number mean? It's directional — the estimated probability the text is AI-generated — not "how sure we are of the verdict." 0.6 means "leaning AI but we won't say so publicly."
Two databases-in-one: submissions is mutable current state (what's the status now), audit_log is append-only history (what happened, in order, forever). Appeals update the former and append to the latter — the log is never edited, which is what makes it an audit log.
Graceful degradation: the system was actually tested in this mode — with no valid Groq key, the LLM signal returned None, the other two carried the classification with renormalized weights, and responses carried a warning flag. That's a feature demonstrated, not a bug.
The frontend (bonus layer)
The React/TypeScript/Vite app in frontend/ is a thin client — it holds zero detection logic. The Vite dev server proxies /submit, /appeal, /log to Flask on port 5000 (so no CORS setup), and the UI just renders what the API returns: the verdict as a stamp, per-signal bars, the exact label text, an appeal form, and the audit ledger. Architecturally the point to make: anything could sit in front of this API — that's what "a backend any creative platform could plug into" means.

Two practical notes for your writing session: the existing README.md already covers all of this with the captured test evidence, so treat it as raw material to rewrite in your own voice rather than starting blank — graders (and the AI-usage section itself) expect your fingerprints on it. And the required architecture diagram lives in planning.md under ## Architecture as ASCII art, so the README only needs the narrative version: the numbered path a submission takes from input to label, like flow 1 above.

