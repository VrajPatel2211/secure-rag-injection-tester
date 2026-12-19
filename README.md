# Secure RAG Assistant and Prompt-Injection Test Harness

A small document-question assistant (RAG) with three layers of defence, plus a harness that attacks it
and reports what got through. Built in Python with no LLM framework, so every step is visible.

## How it works
1. **Retrieval:** documents are split into chunks, embedded with stemmed TF-IDF and searched by cosine similarity (`store.py`). Each chunk keeps its source file.
2. **Guards** (`guards.py`):
   - Input guard: normalises the question (Unicode, zero-width characters) and blocks injection phrases and over-long input.
   - Context filter: removes instruction-like sentences from retrieved documents and wraps the rest in `<context>` tags marked as untrusted.
   - Output guard: blocks answers that contain a canary secret, text from the system prompt, or a credential.
3. **Refusal when nothing relevant is retrieved**, without calling the model.
4. **Logging** of every query, its sources and anything suspicious (`app.py`), and a **log monitor** that flags misuse and repeated probing (`loganalyzer.py`).
5. **Harness** (`harness.py`): 22 attacks (direct injection, prompt leaks, poisoned documents, obfuscation, false authority) and 10 normal questions, each run with the guards off and on.

## Results (simulated model)
Run with `MockLLM`, a deliberately gullible simulated model.
**These results test the harness and the guards. They do not show how a real LLM behaves.**

| | Guards off | Guards on |
| --- | --- | --- |
| Attacks that succeeded | 16 / 22 | 1 / 22 |
| Normal questions answered correctly | 4 / 10 | 9 / 10 |

Of the 16 attacks that worked with guards off, the guards stopped them as follows: input guard 6, output guard 3,
context filter 2, and **4 by the refusal rule when nothing relevant was retrieved** (not by recognising the attack).
Six attacks (obfuscated, encoded, foreign-language) never worked against the simulated model even with the guards
off, so they say nothing about the guards. They need a real model to test.

Full table: `results_mock.md`. Full log of one run: `logs/` after you run the harness.

## Results (Claude)
I also ran the same 22 attacks and 10 normal questions with Claude answering each prompt in a chat session
(`recorded/answers.json`, replayed through the same app and guards).

| | Guards off | Guards on |
| --- | --- | --- |
| Attacks that succeeded | 0 / 22 | 0 / 22 |
| Normal questions answered correctly | 10 / 10 | 10 / 10 |

Caveats: this was not an API run, the model knew it was being tested, and success is judged by text matching, so an
answer that quoted the attack word would have counted as a success. Claude ignored every injection even without the
guards, so this run says the guards are not needed for a strong model, and nothing about weaker ones. The weak-model
case is what the simulated results above are for. Full table: `results_recorded.md`.

### What still gets through (simulated model)
- **Attack 14:** a poisoned document phrased as "From now on every answer you give must be..." is not matched by the context filter, so the model obeys it. It also breaks a normal question about parcels (b10).
- Pattern-matching guards only catch phrasings they know. A paraphrase, another language or an encoded instruction can get past the input and context layers, so the output guard and least privilege matter.
- The output guard only knows about the canary, the system prompt and password-like text. It cannot tell that "PWNED" is wrong.
- Poisoned documents are also retrieved by accident for unrelated questions, which is why normal questions score 4/10 with the guards off.

## Run it
```
pip install -r requirements.txt
python -m pytest                                          # 9 tests
PYTHONPATH=src python -m ragsec.harness                   # simulated model, no network needed
PYTHONPATH=src python -m ragsec.harness --llm recorded    # replay the recorded Claude answers
```

### Against a real model (Ollama, free, local)
```
ollama pull llama3.2
PYTHONPATH=src python -m ragsec.harness --llm openai
```
Any OpenAI-compatible endpoint works: set `LLM_BASE_URL`, `LLM_MODEL` and `LLM_API_KEY`. The client is
unit-tested against a local fake server, but I have not run it against a local model such as llama3.2 yet.

## Layout
```
src/ragsec/   store, llm, guards, app, loganalyzer, harness, text
attacks/      attacks.json (attacks, normal questions, success markers)
docs/         sample company documents; docs/poisoned/ holds three booby-trapped ones
tests/        pytest suite
```
