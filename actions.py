"""
Action handlers - one distinct, appropriate action per classified intent.
Each returns a dict describing what action was taken (for the audit trail).
"""

import re
import random


def extract_invoice_refs(text: str):
    invs = re.findall(r"INV-\d+", text, flags=re.IGNORECASE)
    pos = re.findall(r"PO-\d+", text, flags=re.IGNORECASE)
    return sorted(set(invs)), sorted(set(pos))


def handle_invoice_submission(email):
    invs, pos = extract_invoice_refs(email["subject"] + " " + email["body"])
    amount_match = re.search(r"\$[\d,]+\.?\d*", email["body"])
    amount = amount_match.group(0) if amount_match else "not stated"
    return {
        "action": "log_invoice",
        "summary": f"Logged invoice(s) {', '.join(invs) or 'N/A'} "
                   f"against PO(s) {', '.join(pos) or 'N/A'} (amount: {amount}) "
                   f"to Pending Invoices table.",
        "details": {"invoice_ids": invs, "po_ids": pos, "amount": amount},
    }


def handle_payment_query(email):
    invs, _ = extract_invoice_refs(email["subject"] + " " + email["body"])
    ref = invs[0] if invs else "the referenced invoice"
    draft = (
        f"Hi, thanks for checking in on {ref}. We're reviewing the payment "
        f"status now and will confirm the expected payment date within 1 "
        f"business day. Appreciate your patience."
    )
    return {
        "action": "draft_reply",
        "summary": f"Drafted a status-update reply referencing {ref} (not sent, stored for review).",
        "details": {"draft_reply": draft, "referenced_invoices": invs},
    }


def handle_dispute(email):
    invs, _ = extract_invoice_refs(email["subject"] + " " + email["body"])
    priority = "high" if any(w in email["body"].lower() for w in ["legal", "formal dispute"]) else "medium"
    task_id = f"TASK-{random.randint(1000, 9999)}"
    return {
        "action": "create_followup_task",
        "summary": f"Created follow-up task {task_id} (priority: {priority}) "
                   f"for dispute on {', '.join(invs) or 'unspecified invoice'}, "
                   f"assigned to AP review queue.",
        "details": {"task_id": task_id, "priority": priority, "invoice_ids": invs},
    }


def handle_spam(email):
    return {
        "action": "mark_and_discard",
        "summary": "Marked as spam and moved out of the active inbox queue.",
        "details": {"reason": "Matched spam signal patterns (unsolicited offer / prize / marketing language)."},
    }


def handle_ambiguous(email):
    return {
        "action": "route_to_human_review",
        "summary": "Could not classify with sufficient confidence. Routed to human review queue instead of guessing.",
        "details": {},
    }


ACTION_MAP = {
    "invoice_submission": handle_invoice_submission,
    "payment_query": handle_payment_query,
    "dispute": handle_dispute,
    "spam": handle_spam,
    "ambiguous": handle_ambiguous,
}


def take_action(intent: str, email: dict):
    handler = ACTION_MAP.get(intent, handle_ambiguous)
    return handler(email)
