import json
import os

from flask import Flask, render_template, jsonify, redirect, url_for

import db
import classifier
import actions

app = Flask(__name__)

INBOX_PATH = os.path.join(os.path.dirname(__file__), "data", "mock_inbox.json")


def load_inbox():
    with open(INBOX_PATH) as f:
        return json.load(f)


def process_inbox():
    """Runs the full classify -> act -> log pipeline for every email."""
    db.reset_db()
    for email in load_inbox():
        classification = classifier.classify(email["subject"], email["body"])
        action_result = actions.take_action(classification["intent"], email)
        db.insert_record(email, classification, action_result)


@app.route("/")
def dashboard():
    records = db.all_records()
    counts = {}
    for r in records:
        counts[r["intent"]] = counts.get(r["intent"], 0) + 1
    return render_template("dashboard.html", records=records, counts=counts)


@app.route("/run", methods=["POST", "GET"])
def run_pipeline():
    process_inbox()
    return redirect(url_for("dashboard"))


@app.route("/api/records")
def api_records():
    return jsonify(db.all_records())


if __name__ == "__main__":
    db.init_db()
    if not db.all_records():
        process_inbox()
    app.run(debug=True, host="0.0.0.0", port=5000)
