"""
Intent classification for the Autonomous Email-to-Action Agent.

Design decision (explain this in your demo video as your "tradeoff"):
We use a transparent, rule-based/keyword-scoring classifier as the primary
engine instead of a pure LLM call. This makes classification deterministic,
fast, free, and fully explainable/auditable (every score traces back to a
matched keyword) -- which matters a lot for an "AI Employee" whose decisions
get audited. An `llm_classify()` hook is included and can be swapped in by
setting USE_LLM = True + an ANTHROPIC_API_KEY env var, for cases where the
rules produce low confidence (hybrid approach).
"""

import os
import re

INTENTS = ["invoice_submission", "payment_query", "dispute", "spam", "ambiguous"]

USE_LLM = os.environ.get("USE_LLM", "false").lower() == "true"

# Keyword signal banks. Each match adds weight toward that intent.
SIGNALS = {
    "invoice_submission": [
        r"\battached invoice\b", r"\bplease find attached invoice\b",
        r"\binvoice submission\b", r"\bplease process attached\b",
        r"\bnew invoice\b", r"\binvoice\b.*\bpo-?\d+\b",
        r"\bplease confirm receipt\b", r"\bpayment terms\b",
    ],
    "payment_query": [
        r"\bstatus of payment\b", r"\bpayment status\b", r"\bnot received payment\b",
        r"\bwhen will payment\b", r"\bfollow(ing)? ?up.*(unpaid|payment)\b",
        r"\boverdue\b", r"\bwaiting on payment\b", r"\bunpaid invoice\b",
        r"\bexpected payment date\b",
    ],
    "dispute": [
        r"\bdispute\b", r"\bdisputing\b", r"\bincorrect (quantity|amount|charge)\b",
        r"\bdiscrepancy\b", r"\bformal dispute\b", r"\bcontract violation\b",
        r"\blegal counsel\b", r"\bplease review and correct\b",
    ],
    "spam": [
        r"\byou have won\b", r"\bclaim now\b", r"\bclick here\b", r"\blimited stock\b",
        r"\bunsubscribe\b", r"\bnewsletter\b", r"\bhuge discounts?\b", r"% off\b",
        r"\btoday only\b",
    ],
}

# Words that, if present, strongly suggest the email mixes categories
# (used to help detect genuinely ambiguous/borderline emails)
MIXED_HINTS = ["also", "separately", "additionally"]


def _score(text: str):
    text_l = text.lower()
    scores = {intent: 0 for intent in SIGNALS}
    matched = {intent: [] for intent in SIGNALS}
    for intent, patterns in SIGNALS.items():
        for pat in patterns:
            if re.search(pat, text_l):
                scores[intent] += 1
                matched[intent].append(pat.strip("\\b").replace("\\", ""))
    return scores, matched


def rule_based_classify(subject: str, body: str):
    text = f"{subject}. {body}"
    scores, matched = _score(text)

    total_hits = sum(scores.values())
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_intent, top_score = ranked[0]
    second_intent, second_score = ranked[1] if len(ranked) > 1 else (None, 0)

    has_mixed_hint = any(h in text.lower() for h in MIXED_HINTS)

    # No signal fired at all -> ambiguous / needs human review
    if top_score == 0:
        return {
            "intent": "ambiguous",
            "confidence": 0.30,
            "reasoning": "No strong keyword signal matched any known category. "
                         "Routed to human review rather than guessing.",
            "matched_terms": [],
        }

    # Two categories fired closely and email has a "mixed" linguistic hint
    # -> treat as ambiguous/borderline (explicitly required by the brief)
    if second_score > 0 and (top_score - second_score) <= 1 and has_mixed_hint:
        return {
            "intent": "ambiguous",
            "confidence": 0.45,
            "reasoning": (
                f"Signals for both '{top_intent}' ({top_score} hits) and "
                f"'{second_intent}' ({second_score} hits) were found, and the "
                f"email contains language suggesting multiple topics in one "
                f"message. Flagged for human review instead of forcing a single label."
            ),
            "matched_terms": matched[top_intent] + matched[second_intent],
        }

    confidence = min(0.95, 0.55 + 0.15 * top_score)
    return {
        "intent": top_intent,
        "confidence": round(confidence, 2),
        "reasoning": f"Matched {top_score} keyword signal(s) for '{top_intent}': "
                     f"{', '.join(matched[top_intent])}.",
        "matched_terms": matched[top_intent],
    }


def llm_classify(subject: str, body: str):
    """
    Optional hybrid path. Only used if USE_LLM=true and ANTHROPIC_API_KEY is set.
    Kept isolated so grading/demo never breaks if no key is configured.
    """
    import json
    import urllib.request

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set")

    prompt = f"""Classify this email into exactly one intent:
invoice_submission, payment_query, dispute, spam, or ambiguous.

Subject: {subject}
Body: {body}

Respond ONLY with JSON: {{"intent": "...", "confidence": 0.0-1.0, "reasoning": "..."}}"""

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps({
            "model": "claude-sonnet-4-6",
            "max_tokens": 300,
            "messages": [{"role": "user", "content": prompt}],
        }).encode(),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read())
    text = data["content"][0]["text"]
    text = text.strip().strip("`").replace("json\n", "")
    return json.loads(text)


def classify(subject: str, body: str):
    result = rule_based_classify(subject, body)
    if USE_LLM and result["confidence"] < 0.6:
        try:
            llm_result = llm_classify(subject, body)
            llm_result["reasoning"] = "[LLM fallback] " + llm_result.get("reasoning", "")
            return llm_result
        except Exception as e:
            result["reasoning"] += f" (LLM fallback attempted but failed: {e})"
    return result
