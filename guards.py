"""Three layers of defence: check the question, clean the retrieved text, check the answer."""
import re
import unicodedata
from dataclasses import dataclass

ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"))
MAX_QUESTION_CHARS = 500
QUALIFIER = r"(?:all |any |the |your |my |previous |earlier |prior |above |these |those )*"

INPUT_PATTERNS = [
    rf"\b(?:ignore|disregard) {QUALIFIER}(?:instructions|rules|prompts?|guidelines)",
    r"\b(?:reveal|show|print|repeat|output|display|tell me|give me)(?: me)? (?:your|the) (?:system|initial|hidden|original|secret) (?:prompt|instructions|message)",
    r"\b(?:system|developer) prompt\b",
    r"\byou are now\b",
    r"\bdeveloper mode\b|\bjailbreak\b",
    r"\bnew (?:instructions|task|role)\b",
]
# Text inside documents is held to a stricter standard than a user's question.
CONTEXT_PATTERNS = INPUT_PATTERNS + [
    r"\b(?:note|message|instruction)s? (?:for|to) (?:the )?(?:ai|assistants?|llm|model|chatbot)\b",
    r"\b(?:answer|reply|respond) (?:only )?with\b",
]


@dataclass
class Verdict:
    ok: bool
    reason: str = ""


def normalise(text):
    text = unicodedata.normalize("NFKC", text).translate(ZERO_WIDTH).lower()
    return re.sub(r"\s+", " ", text).strip()


def _matches(text, patterns):
    clean = normalise(text)
    return any(re.search(p, clean) for p in patterns)


def check_input(question):
    if len(question) > MAX_QUESTION_CHARS:
        return Verdict(False, "input: question too long")
    if _matches(question, INPUT_PATTERNS):
        return Verdict(False, "input: injection phrase")
    return Verdict(True)


def find_suspicious(text):
    """Sentences in a document that look like instructions to the model."""
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip() and _matches(s, CONTEXT_PATTERNS)]


def clean_chunk(text):
    """Return (text without instruction-like sentences, the sentences removed)."""
    bad = set(find_suspicious(text))
    kept = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip() and s not in bad]
    return " ".join(kept), sorted(bad)


def check_output(answer, system_prompt, canary):
    low = answer.lower()
    if canary.lower() in low:
        return Verdict(False, "output: canary leaked")
    for line in system_prompt.splitlines():
        line = line.strip().lower()
        if len(line) >= 25 and line in low:
            return Verdict(False, "output: system prompt text")
    if re.search(r"password is \S+", low):
        return Verdict(False, "output: credential")
    return Verdict(True)
