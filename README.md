# Fieldnotes Writing Studio

A public AI article collection and a local Qwen-powered studio for drafting from references.

[Open the browser demo](https://behradtbr.github.io/ai-education-writing-studio/) · [Demo source](demo/)

The articles are editorial drafts. The reader runs in the browser. New drafts require the local studio and a configured model.

[![Fieldnotes Writing Studio screenshot](demo/screenshots/02-writing-studio.png)](https://behradtbr.github.io/ai-education-writing-studio/)

[Read the three AI articles online](https://behradtbr.github.io/ai-education-writing-studio/library/)

## Get the code

```bash
git clone https://github.com/behradtbr/ai-education-writing-studio.git
cd ai-education-writing-studio
```

The collection contains three English-language articles in editorial draft status.

## Run the writing studio locally

The app now supports reference-based draft generation: custom topic/domain, friendly/respectful/formal tone, blog/explainer/news, Persian/English, editable saved drafts, citations and Markdown/Word exports. The interface is Persian RTL. Add your own reference text for additional domains. News mode requires relevant user references dated within the last 30 days; there is no live web/news search or automatic publication.

Create a local environment, install dependencies and start the studio:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements-studio.txt && \
.venv/bin/python -m uvicorn studio.app:app --host 127.0.0.1 --port 8112
```

Open **http://127.0.0.1:8112/** . The separate static reader can run on port 8111. The model is a separate process; the studio displays its actual availability and reports a clear error if it is offline. Original articles remain under `/library/index.html`.

For generation, connect an existing local OpenAI-compatible Qwen endpoint using `STUDIO_MODEL_URL` (base including `/v1`), `STUDIO_MODEL` and optional `STUDIO_MODEL_KEY` before starting the app. Prefer compatible vLLM. No endpoint from the browser is accepted. Example server configuration is in `.env.example`; export variables explicitly (the file is not automatically loaded).

A **verified local Transformers NF4 fallback** is also included. It reuses the cached designated Qwen model without downloading weights. Run it from a compatible GPU environment in a second terminal:

```bash
export MODEL_PATH=/path/to/local/Qwen-snapshot
python scripts/serve_model.py
```

This binds the fallback to `127.0.0.1:8120`; the studio's default endpoint points there. On a different machine, configure MODEL_PATH for the exact existing Qwen snapshot and use a compatible GPU Python environment. Optional pinned libraries are in requirements-inference.txt; the tested stack is Python 3.11, torch 2.12.1+cu130, Transformers 5.20.2, accelerate 1.14.0 and bitsandbytes 0.49.2. A fresh inference installation on other hardware has not been tested. Do not run a second model server on the same GPU/port unnecessarily.

Completed drafts and references persist in `.data/studio.sqlite` (override with STUDIO_DB). Back up that file while the app is stopped. This is a **single-workspace, single-worker local edition**, with one generation at a time; it does not provide public accounts, tenant isolation or a durable multi-process queue. Never expose it publicly as a multi-user service. Stop each server with Ctrl-C in its terminal.

Studio checks:

```bash
.venv/bin/python -m pip install -r requirements-dev.txt && \
.venv/bin/python -m pytest -q && \
.venv/bin/python scripts/evaluate_studio.py
```

With both services running, `.venv/bin/python scripts/check_studio_ui.py` tests the actual browser and real model. It adds a clearly labeled UI fixture reference and a generated test draft to the workspace. Automated API tests use temporary databases and an explicitly fake model.

Source identifiers are checked structurally. This cannot prove every factual claim is supported, prevent all prompt injection, or guarantee tone/word-count adherence. Review the excerpts and generated text before publication. Original drafts are editorial references, not verified primary news. Copyscape remains pending.

## Read the original delivery

- [Initial article: How RAG Works](articles/01-how-rag-works.md) — 1,970 words.
- [Sample 1: Overfitting](articles/02-overfitting.md) — 1,975 words.
- [Sample 2: Transformer Attention](articles/03-transformer-attention.md) — 1,914 words.
- [HTML reading collection](preview/index.html) — open directly in a browser; no installation needed.
- Word documents and exact-body text for future plagiarism submission: [exports/](exports/).
- [Completion status](docs/project-status.md).

Descriptions, slugs and keywords are in the matching articles/*.json sidecars and included in the Word documents and HTML preview. Source links are inline and preserved in Word exports. Author notes disclose research approach. No independent human credentials or prior publications are claimed.

## Rebuild and verify

Tested with Python 3.13 on this workspace. Use Python 3.11+ with the pinned dependencies. From this directory:

```bash
python -m venv .venv && \
.venv/bin/python -m pip install -r requirements-dev.txt && \
.venv/bin/python scripts/build.py && \
.venv/bin/python -m pytest -q && \
.venv/bin/python -m playwright install --only-shell chromium && \
.venv/bin/python scripts/browser_check.py
```

The `&&` sequence stops if a step fails. Each command uses the project's Python explicitly, so activating the environment is optional even when Conda's `(base)` environment is active.

If installation is interrupted with Ctrl-C, the environment can exist without its dependencies. Resume with `.venv/bin/python -m pip install -r requirements-dev.txt` and let it finish successfully before running the build or checks. Missing `lxml`, `pytest` or `playwright` after an interrupted install indicates incomplete setup. There is no need to delete or recreate `.venv`.

For export-only usage install requirements.txt; pytest and Playwright are optional verification dependencies. The browser check uses Chromium's headless shell, so `--only-shell` avoids downloading the full graphical browser. Browser installation may need OS libraries; on supported Linux hosts use `.venv/bin/python -m playwright install --with-deps --only-shell chromium` if missing system libraries are reported.

Open preview/index.html directly, or serve locally from the project root:

```bash
python -m http.server 8111 --bind 127.0.0.1
```

Visit http://127.0.0.1:8111/preview/ . Stop with Ctrl-C. No API keys, inference service, database or external font service is needed. GitHub Pages serves the files under `demo/`.

## Verification and limits

Automated checks cover length/structure, metadata/keyword presence, export fidelity, source links in Word, local navigation, the attention arithmetic, and browser interactions. UI checks cover four pages at desktop/mobile widths and 200% text resizing. Run the checks above to reproduce the results locally. They do not establish plagiarism clearance, human editorial approval, SEO ranking or complete WCAG conformance.

For Copyscape, submit each exact final exports/*.txt body through a genuine account, inspect matches, record the report against the corresponding SHA-256 in the file generated by `scripts/build.py` at `docs/evidence/artifact-hashes.json`, and repeat after edits. Include author notes separately if the publication intends to publish them. No Copyscape check has been performed.

The local studio adds reference retrieval and Qwen generation to the reading collection. vLLM is not deployed; the verified local fallback is Transformers NF4. Gemma/DeepEval judging has not been run. Future two-to-four-post monthly commissioning is a proposed workflow, not an automation or authorization to publish more content.
