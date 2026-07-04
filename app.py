"""Provenance Guard: AI content attribution API.

Endpoints:
  POST /submit  - classify a piece of text (rate limited: 10/min, 100/day)
  POST /appeal  - contest a classification; status -> under_review
  GET  /log     - recent structured audit entries (grading/documentation aid)
  GET  /health  - liveness check
"""

from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

import storage
from labels import label_for
from scoring import combine_signals
from signals.lexical import lexical_signal
from signals.llm_signal import llm_signal
from signals.stylometry import stylometric_signal

app = Flask(__name__)
storage.init_db()

# Rate limiting (see README for the reasoning behind these values):
# 10/minute absorbs a writer submitting drafts back-to-back but stops burst
# flooding; 100/day is far above any plausible single-creator usage.
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)


@app.errorhandler(429)
def rate_limit_exceeded(e):
    return (
        jsonify(
            {
                "error": "rate_limit_exceeded",
                "message": "Too many submissions. Limit: 10 per minute, 100 per day.",
            }
        ),
        429,
    )


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/submit", methods=["POST"])
@limiter.limit("10 per minute;100 per day")
def submit():
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    creator_id = (body.get("creator_id") or "").strip()
    if not text or not creator_id:
        return (
            jsonify({"error": "bad_request", "message": "'text' and 'creator_id' are required"}),
            400,
        )

    llm_score, llm_reasoning = llm_signal(text)
    stylo_score, stylo_detail = stylometric_signal(text)
    lex_score, lex_detail = lexical_signal(text)

    signal_scores = {"llm": llm_score, "stylometric": stylo_score, "lexical": lex_score}
    word_count = len(text.split())
    confidence, attribution, degraded = combine_signals(signal_scores, word_count)
    label = label_for(attribution)

    content_id = storage.record_submission(
        creator_id=creator_id,
        text=text,
        attribution=attribution,
        confidence=confidence,
        signal_scores=signal_scores,
        label=label,
    )

    response = {
        "content_id": content_id,
        "attribution": attribution,
        "confidence": confidence,
        "signal_scores": signal_scores,
        "signal_details": {
            "llm_reasoning": llm_reasoning,
            "stylometric_metrics": stylo_detail,
            "lexical_matches": lex_detail,
        },
        "label": label,
        "status": "classified",
    }
    if degraded:
        response["warning"] = (
            "One or more detection signals were unavailable; "
            "confidence was computed from the remaining signals."
        )
    return jsonify(response)


@app.route("/appeal", methods=["POST"])
def appeal():
    body = request.get_json(silent=True) or {}
    content_id = (body.get("content_id") or "").strip()
    reasoning = (body.get("creator_reasoning") or "").strip()
    if not content_id or not reasoning:
        return (
            jsonify(
                {
                    "error": "bad_request",
                    "message": "'content_id' and 'creator_reasoning' are required",
                }
            ),
            400,
        )

    appeal_id, error = storage.record_appeal(content_id, reasoning)
    if error == "not_found":
        return jsonify({"error": "not_found", "message": "Unknown content_id"}), 404
    if error == "duplicate":
        return (
            jsonify(
                {
                    "error": "duplicate_appeal",
                    "message": "This content already has an open appeal.",
                }
            ),
            409,
        )

    return jsonify(
        {
            "appeal_id": appeal_id,
            "content_id": content_id,
            "status": "under_review",
            "message": (
                "Your appeal has been received and logged. The classification "
                "is now marked as under review pending human evaluation."
            ),
        }
    )


@app.route("/log", methods=["GET"])
def log():
    limit = request.args.get("limit", default=50, type=int)
    return jsonify({"entries": storage.get_log(limit)})


if __name__ == "__main__":
    app.run(port=5000, debug=False)
