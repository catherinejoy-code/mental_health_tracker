from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import uuid
import json
import os
import re
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = os.urandom(24)

# ─── In-memory store ───────────────────────────────────────────────────────────
USERS = {}       # { username: { password_hash, created_at } }
ENTRIES = {}     # { username: [ {id, date, text, label, score, created_at} ] }

# ─── Lazy-load NLP model ───────────────────────────────────────────────────────
_classifier = None

def get_classifier():
    global _classifier
    if _classifier is None:
        try:
            from transformers import pipeline
            # distilbert sentiment: POSITIVE → lower risk, NEGATIVE → higher risk
            _classifier = pipeline(
                "text-classification",
                model="distilbert-base-uncased-finetuned-sst-2-english",
                top_k=None,
            )
        except Exception:
            _classifier = "fallback"
    return _classifier

DISTRESS_KEYWORDS = {
    "severe": [
        "suicid", "kill myself", "end my life", "worthless", "hopeless", "can't go on",
        "no reason to live", "want to die", "self-harm", "self harm", "cutting",
        "empty inside", "nothing matters", "give up", "disappear forever",
    ],
    "mild": [
        "anxious", "anxiety", "depressed", "depression", "sad", "unhappy", "lonely",
        "exhausted", "tired all the time", "can't sleep", "insomnia", "worried",
        "overwhelmed", "stressed", "hopeful", "struggling", "don't feel like",
        "no motivation", "unmotivated", "low energy", "feeling down",
    ],
}

def classify_text(text: str) -> dict:
    """Return { label: str, score: float }  label ∈ {Normal, Mild Distress, Severe Distress}"""
    text_lower = text.lower()

    # Hard rule: severe keywords always win
    for kw in DISTRESS_KEYWORDS["severe"]:
        if kw in text_lower:
            return {"label": "Severe Distress", "score": 3.0}

    clf = get_classifier()

    if clf == "fallback":
        # Pure keyword fallback
        mild_hits = sum(1 for kw in DISTRESS_KEYWORDS["mild"] if kw in text_lower)
        if mild_hits >= 2:
            return {"label": "Mild Distress", "score": 2.0}
        if mild_hits == 1:
            return {"label": "Mild Distress", "score": 1.7}
        return {"label": "Normal", "score": 1.0}

    try:
        results = clf(text[:512])[0]          # list of {label, score}
        scores = {r["label"]: r["score"] for r in results}
        neg = scores.get("NEGATIVE", 0)

        mild_hits = sum(1 for kw in DISTRESS_KEYWORDS["mild"] if kw in text_lower)

        # Map negative sentiment + keyword hints → 3-tier classification
        if neg >= 0.90 or (neg >= 0.75 and mild_hits >= 2):
            return {"label": "Severe Distress", "score": 3.0}
        if neg >= 0.60 or (neg >= 0.45 and mild_hits >= 1) or mild_hits >= 2:
            return {"label": "Mild Distress", "score": 2.0}
        return {"label": "Normal", "score": 1.0}
    except Exception:
        return {"label": "Normal", "score": 1.0}


# ─── Sample data ──────────────────────────────────────────────────────────────
SAMPLE_ENTRIES = [
    {
        "text": "Had a great day today! Went for a morning jog, met some friends for coffee, and felt really energetic. Life feels good.",
        "days_ago": 13,
    },
    {
        "text": "Felt a bit anxious about the upcoming presentation at work. Couldn't sleep well last night. Hope things get better.",
        "days_ago": 11,
    },
    {
        "text": "Today was okay. Nothing special happened. Watched a movie and cooked dinner. Feeling a bit lonely but it's fine.",
        "days_ago": 9,
    },
    {
        "text": "Really struggling today. I feel overwhelmed with everything. No motivation at all, just lying in bed. Stressed and depressed.",
        "days_ago": 7,
    },
    {
        "text": "Took a walk in the park and felt a little better. Still feeling sad and unmotivated but the fresh air helped.",
        "days_ago": 5,
    },
    {
        "text": "Everything feels hopeless. I feel worthless and empty inside. I don't see the point of anything anymore.",
        "days_ago": 3,
    },
    {
        "text": "Talked to a friend today. Still feeling down but slightly better than yesterday. Trying to take it one day at a time.",
        "days_ago": 1,
    },
]

def seed_sample_entries(username: str):
    entries = []
    for s in SAMPLE_ENTRIES:
        date = (datetime.now() - timedelta(days=s["days_ago"])).strftime("%Y-%m-%d")
        result = classify_text(s["text"])
        entries.append({
            "id": str(uuid.uuid4()),
            "date": date,
            "text": s["text"],
            "label": result["label"],
            "score": result["score"],
            "created_at": datetime.now().isoformat(),
        })
    ENTRIES[username] = entries


# ─── Auth routes ──────────────────────────────────────────────────────────────
@app.route("/")
def index():
    if "username" in session:
        return redirect(url_for("dashboard"))
    return render_template("login.html")

@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    username = data.get("username", "").strip().lower()
    if not username or not re.match(r'^[a-z0-9_]{3,20}$', username):
        return jsonify({"error": "Username must be 3-20 chars (letters, numbers, _)"}), 400
    if username in USERS:
        return jsonify({"error": "Username already taken"}), 409
    USERS[username] = {"created_at": datetime.now().isoformat()}
    ENTRIES[username] = []
    session["username"] = username
    # Seed sample data for new users
    seed_sample_entries(username)
    return jsonify({"ok": True})

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    username = data.get("username", "").strip().lower()
    if not username:
        return jsonify({"error": "Username required"}), 400
    if username not in USERS:
        return jsonify({"error": "User not found. Please register first."}), 404
    session["username"] = username
    return jsonify({"ok": True})

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
def dashboard():
    if "username" not in session:
        return redirect(url_for("index"))
    return render_template("dashboard.html", username=session["username"])


# ─── Journal API ──────────────────────────────────────────────────────────────
def require_login(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "username" not in session:
            return jsonify({"error": "Not authenticated"}), 401
        return fn(*args, **kwargs)
    return wrapper

@app.route("/api/entries", methods=["GET"])
@require_login
def get_entries():
    username = session["username"]
    entries = sorted(ENTRIES.get(username, []), key=lambda e: e["date"])
    return jsonify(entries)

@app.route("/api/entries", methods=["POST"])
@require_login
def add_entry():
    username = session["username"]
    data = request.get_json()
    text = data.get("text", "").strip()
    date = data.get("date", datetime.now().strftime("%Y-%m-%d"))
    if not text:
        return jsonify({"error": "Entry text is required"}), 400
    if len(text) > 5000:
        return jsonify({"error": "Entry too long (max 5000 chars)"}), 400

    result = classify_text(text)
    entry = {
        "id": str(uuid.uuid4()),
        "date": date,
        "text": text,
        "label": result["label"],
        "score": result["score"],
        "created_at": datetime.now().isoformat(),
    }
    ENTRIES.setdefault(username, []).append(entry)
    return jsonify(entry), 201

@app.route("/api/entries/<entry_id>", methods=["PUT"])
@require_login
def update_entry(entry_id):
    username = session["username"]
    data = request.get_json()
    text = data.get("text", "").strip()
    date = data.get("date")
    if not text:
        return jsonify({"error": "Entry text is required"}), 400

    for entry in ENTRIES.get(username, []):
        if entry["id"] == entry_id:
            result = classify_text(text)
            entry["text"] = text
            entry["label"] = result["label"]
            entry["score"] = result["score"]
            if date:
                entry["date"] = date
            entry["updated_at"] = datetime.now().isoformat()
            return jsonify(entry)
    return jsonify({"error": "Entry not found"}), 404

@app.route("/api/entries/<entry_id>", methods=["DELETE"])
@require_login
def delete_entry(entry_id):
    username = session["username"]
    entries = ENTRIES.get(username, [])
    ENTRIES[username] = [e for e in entries if e["id"] != entry_id]
    return jsonify({"ok": True})

@app.route("/api/entries/all", methods=["DELETE"])
@require_login
def delete_all_entries():
    username = session["username"]
    ENTRIES[username] = []
    return jsonify({"ok": True})

@app.route("/api/alert", methods=["GET"])
@require_login
def check_alert():
    username = session["username"]
    cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    recent_severe = [
        e for e in ENTRIES.get(username, [])
        if e["date"] >= cutoff and e["label"] == "Severe Distress"
    ]
    return jsonify({"alert": len(recent_severe) >= 3, "count": len(recent_severe)})

@app.route("/api/user", methods=["DELETE"])
@require_login
def delete_account():
    username = session["username"]
    USERS.pop(username, None)
    ENTRIES.pop(username, None)
    session.clear()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
