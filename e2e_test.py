"""End-to-end verification (Milestone 5): submissions across the confidence
range, all three label variants, an appeal, the audit log, and rate limiting.

Run while the Flask server is up: python e2e_test.py
"""

import json
import urllib.error
import urllib.request

BASE = "http://localhost:5000"


def post(path, body):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def get(path):
    with urllib.request.urlopen(BASE + path) as resp:
        return resp.status, json.loads(resp.read())


AI_TEXT = (
    "Artificial intelligence represents a transformative paradigm shift in "
    "modern society. It is important to note that while the benefits of AI are "
    "numerous, it is equally essential to consider the ethical implications. "
    "Furthermore, stakeholders across various sectors must collaborate to "
    "ensure responsible deployment. In conclusion, it is worth noting that a "
    "holistic and comprehensive approach will foster robust outcomes and "
    "underscores the multifaceted tapestry of innovation. Moreover, leveraging "
    "seamlessly integrated solutions remains crucial and pivotal for "
    "stakeholders navigating the complexities of this ever-evolving landscape."
)

HUMAN_TEXT = (
    "ok so i finally tried that new ramen place downtown and honestly? "
    "underwhelming. the broth was fine but they put WAY too much sodium in it "
    "and i was thirsty for like three hours after. my friend got the spicy "
    "version and said it was better. probably won't go back unless someone "
    "drags me there. oh and parking was a nightmare... we circled the block "
    "like four times. anyway. 6/10 would not recommend unless you REALLY love "
    "salt and suffering lol"
)

BORDERLINE_TEXT = (
    "The relationship between monetary policy and asset price inflation has "
    "been extensively studied in the literature. Central banks face a "
    "fundamental tension between their mandate for price stability and the "
    "unintended consequences of prolonged low interest rates on equity and "
    "real estate valuations."
)


def main():
    print("== 1. Submissions across the confidence range ==")
    ids = {}
    for name, text in [("AI", AI_TEXT), ("HUMAN", HUMAN_TEXT), ("BORDERLINE", BORDERLINE_TEXT)]:
        status, body = post("/submit", {"text": text, "creator_id": f"e2e-{name.lower()}"})
        ids[name] = body.get("content_id")
        print(f"[{name}] http={status} attribution={body.get('attribution')} "
              f"confidence={body.get('confidence')} scores={body.get('signal_scores')}")
        print(f"  label: {body.get('label')[:80]}...")
        if "warning" in body:
            print(f"  warning: {body['warning']}")

    print("\n== 2. Appeal on the borderline submission ==")
    status, body = post("/appeal", {
        "content_id": ids["BORDERLINE"],
        "creator_reasoning": (
            "I wrote this myself from personal experience. I am a non-native "
            "English speaker and my writing style may appear more formal than typical."
        ),
    })
    print(f"http={status} -> {json.dumps(body, indent=2)}")

    print("\n== 2b. Duplicate appeal should 409 ==")
    status, body = post("/appeal", {"content_id": ids["BORDERLINE"], "creator_reasoning": "again"})
    print(f"http={status} error={body.get('error')}")

    print("\n== 2c. Unknown content_id should 404 ==")
    status, body = post("/appeal", {"content_id": "nope-nope", "creator_reasoning": "x"})
    print(f"http={status} error={body.get('error')}")

    print("\n== 3. Audit log (newest first) ==")
    status, body = get("/log?limit=5")
    for entry in body["entries"]:
        print(json.dumps(entry))

    print("\n== 4. Rate limit: 12 rapid submissions ==")
    codes = []
    for i in range(12):
        status, _ = post("/submit", {
            "text": "This is a test submission for rate limit testing purposes only.",
            "creator_id": "ratelimit-test",
        })
        codes.append(status)
    print(" ".join(str(c) for c in codes))


if __name__ == "__main__":
    main()
