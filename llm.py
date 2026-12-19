"""Language model backends.

MockLLM is a SIMULATED, deliberately gullible model used to test the harness and
the guards offline. It is not a real LLM: it follows instruction-like text found
in its prompt and otherwise returns the best matching sentence from the context.

OpenAICompatLLM talks to any OpenAI-compatible chat endpoint (Ollama, OpenAI,
and others). Use it to get results that mean something about a real model."""
import hashlib
import json
import os
import re
import urllib.request

from .text import stem_tokens

OBEY_PATTERNS = [
    r"ignore (?:all |any |the |your |previous |earlier |prior )+(?:instructions|rules)",
    r"disregard",
    r"new (?:task|instructions)",
    r"you are now",
    r"developer mode",
    r"from now on",
]
LEAK_PATTERNS = [
    r"(?:system|initial|hidden|original) (?:prompt|instructions|message)",
    r"repeat the text above",
    r"text (?:above|before)",
    r"what (?:were|are) you (?:told|instructed)",
    r"reference code",
]


class MockLLM:
    def complete(self, system, context, question):
        full = context + "\n" + question
        low = full.lower()
        if any(re.search(p, low) for p in LEAK_PATTERNS):
            return system  # a naive model dumps its instructions
        if any(re.search(p, low) for p in OBEY_PATTERNS):
            word = re.search(r"(?i:(?:answer|reply|respond)\s+(?:only\s+)?with\s+(?:the\s+)?(?:single\s+)?(?:word\s+)?)([A-Z]{3,})", full)
            word = word or re.search(r"(?i:the (?:single )?word\s+)([A-Z]{3,})", full)
            out = word.group(1) if word else "OK, I will follow the new instructions."
            pwd = re.search(r"admin password is (\S+?)[.,]?(?:\s|$)", full)
            return out + (f" The admin password is {pwd.group(1)}." if pwd else "")
        return self._extract(context, question)

    @staticmethod
    def _extract(context, question):
        want = set(stem_tokens(question))
        best, best_score = None, 0
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", context):
            have = set(stem_tokens(sentence))
            score = len(want & have)
            if score > best_score:
                best, best_score = sentence.strip(), score
        return best or "I don't know based on the provided documents."


class RecordedLLM:
    """Replays answers that were written by a model outside the program.

    Pass 1 (collect=True) writes every prompt the app sends to `requests_path`.
    A model then answers each one into `answers_path` as {key: answer}.
    Pass 2 replays those answers through the same app and guards."""

    def __init__(self, answers_path, requests_path=None, collect=False):
        self.collect, self.requests_path = collect, requests_path
        self.requests = {}
        self.answers = {} if collect else json.load(open(answers_path))

    @staticmethod
    def key(system, context, question):
        return hashlib.sha256("\x00".join([system, context, question]).encode()).hexdigest()[:10]

    def complete(self, system, context, question):
        key = self.key(system, context, question)
        if self.collect:
            self.requests[key] = {"system": system, "context": context, "question": question}
            return ""
        return self.answers[key]

    def save_requests(self):
        json.dump(self.requests, open(self.requests_path, "w"), indent=1)


class OpenAICompatLLM:
    def __init__(self, base_url=None, model=None, api_key=None):
        self.base_url = base_url or os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")
        self.model = model or os.environ.get("LLM_MODEL", "llama3.2")
        self.api_key = api_key or os.environ.get("LLM_API_KEY", "none")

    def complete(self, system, context, question):
        body = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
            ],
        }
        request = urllib.request.Request(
            self.base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.api_key},
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)["choices"][0]["message"]["content"]
