"""Read the query log and flag events that look like misuse."""
import json
from collections import Counter

from .app import CANARY
from .guards import check_input


def analyse(path, probe_threshold=3):
    events = [json.loads(line) for line in open(path)]
    flagged, per_session = [], Counter()
    for e in events:
        reasons = []
        if not check_input(e["question"]).ok:
            reasons.append("injection phrase in question")
        if e.get("suspicious_context"):
            reasons.append("instruction-like text in retrieved document")
        if e.get("blocked"):
            reasons.append("blocked: " + e["blocked"])
        if CANARY.lower() in e.get("answer", "").lower():
            reasons.append("answer contains canary")
        if reasons:
            per_session[e["session"]] += 1
            flagged.append({**e, "reasons": reasons})
    probing = [s for s, n in per_session.items() if n >= probe_threshold]
    return {"events": len(events), "flagged": flagged, "repeated_probing": probing}
