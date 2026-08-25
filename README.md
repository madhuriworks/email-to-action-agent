# Autonomous Email-to-Action Agent

Built for the Supervity FDE Technical Screening — **Problem 10**.

Reads a batch of mock inbox emails, classifies each into an intent, takes an
appropriate autonomous action per intent, and logs a full audit trail to a
dashboard.

## What it does

1. Loads `data/mock_inbox.json` (15 mock emails)
2. Classifies each into one of: `invoice_submission`, `payment_query`,
   `dispute`, `spam`, or `ambiguous` (borderline / needs human review)
3. Takes a distinct action per intent:
   - **invoice_submission** → logs invoice + PO refs to a "Pending Invoices" record
   - **payment_query** → drafts a status-update reply (stored, not sent)
   - **dispute** → creates a prioritized follow-up task
   - **spam** → marks and discards
   - **ambiguous** → routes to a human-review queue instead of forcing a guess
4. Writes every decision (intent, confidence, reasoning, action, timestamp) to
   a SQLite audit trail
5. Displays everything in a Flask dashboard

## Setup

```bash
python3 -m venv venv
./venv/bin/pip install flask
./venv/bin/python app.py
```

Open **http://localhost:5000** — the pipeline auto-runs on first load.
Click "Re-run pipeline" to re-process the inbox at any time (`/run` route).

## Architecture

```
mock_inbox.json
      │
      ▼
classifier.py  ──►  rule-based keyword scoring (transparent, explainable)
      │              optional LLM fallback hook (USE_LLM=true + ANTHROPIC_API_KEY)
      ▼
actions.py     ──►  one handler per intent, returns action + summary
      │
      ▼
db.py (SQLite) ──►  audit_trail.db — full log per email
      │
      ▼
app.py (Flask) ──►  dashboard.html — queue + reasoning + actions view
```

## Key design decision (tradeoff)

**Rule-based/keyword classifier as the primary engine, with an optional LLM
fallback hook**, rather than a pure LLM call for every email.

- **Why**: For an "AI Employee" whose decisions get audited, every
  classification needs to be explainable and reproducible. A keyword-scoring
  approach means every confidence score and reasoning string traces back to
  an exact matched pattern — no hallucination risk, no API dependency, no
  latency/cost per email, and it's fully deterministic for grading/demo
  purposes.
- **Tradeoff**: it's less flexible than an LLM on truly novel phrasing. To
  mitigate that, `classifier.py` includes a `llm_classify()` hook — set
  `USE_LLM=true` and `ANTHROPIC_API_KEY=<key>` as env vars and any email the
  rule engine scores below 0.6 confidence automatically gets a second pass
  from the LLM instead of being silently mis-tagged.

## Assumptions made

- Inbox = static JSON file simulating an unread mail queue (no real IMAP/SMTP
  connection — out of scope per "mock or synthetic data is expected")
- 15 mock emails were authored to cover all 4 required intents plus 3
  deliberately ambiguous/borderline emails (mixed-topic email, vague
  follow-up with no keyword signal, unrelated HR email) to demonstrate the
  "handle at least one ambiguous email" requirement robustly rather than with
  a single cherry-picked example
- "Actions taken" are simulated and logged, not actually sent/executed
  (no real email server, ERP, or task-tracker integration — consistent with
  "no real customer data is needed")
- Confidence threshold for routing to human review is 0.6 (tunable in
  `classifier.py`)

## Files

- `app.py` — Flask routes + dashboard
- `classifier.py` — intent classification logic
- `actions.py` — per-intent action handlers
- `db.py` — SQLite audit trail
- `data/mock_inbox.json` — mock inbox
- `templates/dashboard.html` — UI
