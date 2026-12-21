# EDITH – AI-Powered Document Assistant Using RAG

EDITH is a Streamlit app for asking questions about one or more text PDFs. It links each accepted answer unit to a filename, a physical page number and an exact excerpt. Use it to review a report, study a concept or prepare interview questions.

**Two modes work with the same library.** Local search shows matching passages using BM25 on the app server. Gemini mode adds semantic search, follow-up answers, summaries, explanations, notes and interview Q&A. It needs a Google Gemini API key. Neither mode needs Ollama, a GPU, a separate database service or a running laptop after cloud deployment.

## Run on Windows

Use Python 3.12 and PowerShell from the directory containing `app.py`. For a fresh checkout or extracted ZIP, run the first two commands once.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1 --server.port=8501
```

Open [EDITH on localhost](http://127.0.0.1:8501). Stop the server with Ctrl+C in its terminal. If a server is already listening, open the URL directly.

On macOS or Linux, use `python3.12 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements-dev.txt` and `.venv/bin/python -m streamlit run app.py`. Deployment only requires `requirements.txt`.

### Try the sample library

1. Click **Try sample PDFs** in the sidebar. On a phone, open the sidebar at the top left.
2. Ask “What is the Atlas pilot budget?” The passage containing USD 48,000 is on page 2 of `Atlas.pdf`. With Gemini enabled, follow up with “Who leads it?” and verify the answer against the same page.
3. Search for “loan period” in `Beacon.pdf`. Page 2 describes 21 days. Switch the document selector to Atlas and check that Beacon passages disappear.
4. Start a **New chat** to keep the library and reset the discussion. Click a prior conversation to reopen it. Changing scope mid-conversation starts a new one. Use **Settings** to delete a conversation.
5. Click the menu next to a PDF and **Remove PDF** to remove its text, discard the session index and clear all chats. This prevents paraphrases and quotes from surviving in conversation history.

Samples contain fictional project briefs. Run `.\.venv\Scripts\python.exe scripts\generate_samples.py` to regenerate them.

## Enable Gemini

Create a key in [Google AI Studio](https://aistudio.google.com/apikey). Choose a project with the desired quota and billing settings. Review [Google's pricing](https://ai.google.dev/gemini-api/docs/pricing) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) before sharing the app. Free-tier availability depends on the project, region and model. EDITH cannot enforce a provider spending cap.

Copy one template and edit only the private copy. Skip the copy if the destination already exists.

```powershell
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
notepad .streamlit\secrets.toml
```

Set `GEMINI_API_KEY` to your actual key inside the quotes. Alternatively, set it in the host environment or in `.env` using `.env.example`. Restart the app after changes. Root-level Streamlit secrets are supported. Never paste a key into the chat, commit it, or send it to a visitor.

| Setting | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Google API key. `GOOGLE_API_KEY` is a fallback. Without a key EDITH runs local search. |
| `EDITH_CHAT_MODEL` | Defaults to `gemini-3.5-flash-lite`. Overrides must support streaming structured JSON. |
| `EDITH_EMBED_MODEL` | Defaults to `gemini-embedding-2`. Overrides must support separate Content objects, text retrieval prefixes and 768 dimensions. |
| `EDITH_ACCESS_CODE` | Optional private code for invited Gemini users. Set a long random value distinct from the Google key. Enter it in **Settings** per session. Local search stays accessible. |

Models follow Google's [stable Flash-Lite documentation](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite) and [embedding guide](https://ai.google.dev/gemini-api/docs/embeddings). Check the [model lifecycle](https://ai.google.dev/gemini-api/docs/deprecations) before changing them.

## How answers are built

```text
Browser upload → PyMuPDF text by physical page → LangChain chunks + metadata
    ├── local search → BM25 → page excerpts
    └── Gemini question → embed missing chunks → session Chroma collection
                         → embed question with recent topic when appropriate
                         → combine semantic and keyword rankings
                         → stream JSON claims with evidence → validate → show sources
```

- **Extraction** uses a lock around MuPDF operations, skips empty pages and never saves uploaded files to project paths. Chunks contain at most 1,400 characters and target an overlap of 180 within a page.
- **Retrieval** batches up to 15 passages per embedding call and reuses indexed chunks. It ranks cosine neighbors and exact keyword matches together with weighted reciprocal rank fusion. Normal questions receive up to eight chunks. Broad tasks sample across files and include up to 18 chunks. A summary of a long document can miss details. Narrow the scope to investigate.
- **Conversation** keeps up to 20 chats of 30 turns each. The last four turns can help resolve follow-ups. A new session begins with an empty library.
- **Grounding** treats PDFs and history as untrusted data. The model must return passage IDs and verbatim support. The app rejects unknown IDs, unmatched quotes, unsupported numbers and model-written page labels. It renders complete checked units as they arrive, with citations derived from PDF metadata. Empty evidence produces an abstention. A quote match proves the excerpt exists. It cannot prove every interpretation or detect every prompt injection. Check the cited source before relying on a claim.
- **Scope** is all files or a single PDF. Indexing happens on the first Gemini question for a scope. For a subset of indexed files, EDITH reads only selected chunk vectors from Chroma and ranks them by exact cosine similarity. This path also handles incomplete results or an internal error from approximate search. Local search never calls a model.

## Privacy and operational limits

Uploads reach the Streamlit host, including in local search mode. With Gemini active, questions send selected PDF text and filenames for embedding, plus the question, relevant passages and recent conversation context to Google. Google may use unpaid inputs and outputs for product improvement and human review. Avoid personal, confidential or sensitive information. Review [Gemini API terms](https://ai.google.dev/gemini-api/terms) and [region availability](https://ai.google.dev/gemini-api/docs/available-regions) before deployment. Check age and professional-use restrictions. Google requires paid services for client availability in the EEA, Switzerland and UK. Use local search or restrict access when unpaid use is unsuitable.

- Up to five PDFs per session, 10 MB, 100 pages and 200,000 extracted characters per file, and 180 chunks total. Use OCR first for scans. Password-protected files requiring a password, invalid names, duplicates and textless PDFs are rejected. Printed page labels may differ from the one-based physical PDF page.
- Each question is limited to 1,200 characters. Generation has a 4,096-token output budget and displays at most 12 checked units. The app limits Gemini requests to 16 per minute and 120 per rolling day per session, plus 60 per minute and 600 per rolling day per Python process. Embedding batches, query embeddings and generation each count. Google can impose separate limits.
- Session state contains the extracted text and chat. Chroma runs in memory with random collection names, restricted queries and no default embedding function. The app drops the collection on removal and requests cleanup when the session index is collected. Reloading, a timeout, a restart or a cloud sleep can clear state. No user database or permanent storage is configured. Service-provider retention is separate.
- This is a bounded, single-process app. Reloads can reset session limits, restarts clear counters, and replicas do not share them. A shared access code is a lightweight gate for Gemini. For untrusted traffic use platform authentication, centralized quotas, upload scanning, and an isolated PDF processing service with memory and time limits. No PDF parser can guarantee safe processing of malicious input.

## Test and release

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\package.py
```

The ordinary suite uses real sample PDFs, Chroma with local word-count vectors, exact quote validation, Streamlit AppTest and isolated session state. It makes no paid calls. To verify actual Google embeddings, streaming, follow-up resolution and abstention after configuring a key, explicitly run the live test. It uses provider quota.

```powershell
$env:EDITH_RUN_LIVE = "1"
try { .\.venv\Scripts\python.exe -m pytest tests\test_live.py -q --tb=short }
finally { Remove-Item Env:EDITH_RUN_LIVE }
```

`scripts/package.py` builds `EDITH.zip` from an explicit list and checks archive integrity. The archive includes public templates, code, tests, samples and documentation. It excludes secret files, caches, local QA output, Git metadata and the Python environment. Keep templates free of real credentials.

## GitHub and Streamlit Community Cloud

1. Create an empty GitHub repository named `EDITH` in your account. Leave GitHub's starter files unchecked. In the local directory, run `git init -b main` only if Git is not already initialized.
2. Review `git status --short`. Replace `YOUR_HANDLE` below with the owner of your repository. Inspect staged files for private data before committing.

```powershell
git add .gitignore .env.example .streamlit/config.toml .streamlit/secrets.toml.example .github/workflows/test.yml app.py edith samples scripts tests README.md INTERVIEW_GUIDE.md requirements.txt requirements-dev.txt
git diff --cached --stat
git commit -m "Build EDITH document assistant"
git remote add origin https://github.com/YOUR_HANDLE/EDITH.git
git push -u origin main
```

3. Sign in at [Streamlit Community Cloud](https://share.streamlit.io/) and connect GitHub. Create an app from the repository, select `main` and `app.py`, then set Python **3.12** under **Advanced settings**. Paste private TOML values into **Secrets**. Keep the key off GitHub. Consider enabling `EDITH_ACCESS_CODE` before inviting Gemini users.
4. Review [Streamlit's deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), choose visibility appropriate for your users and deploy. Open the assigned `streamlit.app` address in a separate browser profile. Test both sample PDFs, verify citations, and confirm a second visitor has an empty library. Check build logs and the GitHub Actions run.
5. The hosted process uses the repository and cloud secrets independently of the development laptop. The platform can put idle apps to sleep. Changes pushed to the selected branch can trigger redeployment.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Local search only | Check the secret name, restart, and check Settings for access code or Gemini toggle. |
| Request rejected or quota full | Check key permissions, region, model access and project quota. Wait for the limit window or use local search. |
| Missing text or confusing order | Export a searchable PDF. Complex tables and multi-column layouts can extract poorly. |
| No verifiable answer | Ask a narrower question, check selected files and search for a literal phrase. |
| Port is in use | Open the existing instance or add `--server.port=8502` when starting a different instance. |

See [the interview guide](INTERVIEW_GUIDE.md) for a code walkthrough and 30 practice questions.
