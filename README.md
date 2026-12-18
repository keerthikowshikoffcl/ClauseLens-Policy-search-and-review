# ClauseLens · Policy answers with citations

**v0.3 · Ongoing · Working MVP**

Python · LangChain Core · LangGraph · scikit-learn · FastAPI · retrieval · SQL

A support agent asks a question and checks the exact store policy behind the answer. Questions with weak or conflicting evidence enter a persistent review queue.

![ClauseLens running with fictional data](examples/dashboard.png)

## Verified local output

The question “How long do I have to return an item?” produces a direct quote from RET-01 with a 30-day window. The overseas shipping question enters review. All 24 curated regression examples follow the expected route.

[Actual API output](examples/result.json) · [Question awaiting review](examples/review.png) · [Mobile layout](examples/mobile.png) · [Question-level evaluation](examples/evaluation.json)

## Start on Windows

Install 64-bit Python 3.12 with the Python launcher. Extract the project into a writable folder. Double-click **start.bat**. The first launch installs dependencies from the internet. Once the terminal shows that the server has started, open **[http://127.0.0.1:8103](http://127.0.0.1:8103)**. Leave that window open and press Ctrl+C when finished.

For a manual setup, open PowerShell in this folder and run the following commands. No activation script is required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe serve.py
```

On macOS or Linux, use a Python 3.12 virtual environment.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python serve.py
```

The normal local server listens on loopback. The [interactive API explorer](http://127.0.0.1:8103/docs) is available in local mode. FastAPI's interactive docs may need an internet connection for their assets. The main UI uses local files.

## Try the workflow

1. Click **Find answer**. Open **View source** to compare the reply with RET-01 in the policy library.
2. Choose **Refunds**. Check that the citation changes to RET-02 and the answer mentions 5 to 7 business days after inspection.
3. Choose **Off topic** twice. Open **Review queue** to see one unresolved ticket for the repeated question. Select **Mark reviewed** to close it.
4. Try “Do you offer overseas shipping?” The store has a standard shipping policy but no overseas rule. This question should enter review.

## Run the checks

Run these commands with the virtual environment active. In Windows PowerShell you can replace `python` with `.\.venv\Scripts\python.exe`.

```bash
python -m unittest -v
python smoke.py
python evaluate.py
```

The suite contains 9 automated tests. The smoke script starts a temporary server with production authentication on a free loopback port and removes its temporary database on exit. It checks an unauthenticated request, an authenticated request, disabled documentation and the main workflow. It does not contact external providers.

[Test output](examples/tests.txt) · [Production-mode check](examples/production-check.txt) · [OpenAPI schema](docs/openapi.json)

## Engineering notes

- [Architecture, database, complexity and API examples](docs/DESIGN.md)
- [Deployment, configuration and recovery](docs/DEPLOYMENT.md)
- `app/main.py` defines routes. `app/web.py` handles storage and request boundaries. `app/static/` contains the browser interface.
- `requirements.txt` lists direct dependencies with version ranges. `requirements.lock` records the exact packages used for the Linux Python 3.12 test run.
- Estimated independent build effort at 12 hours per week is **36 hours for the current MVP · 36 more planned for v1.0**. This is a planning estimate. No historical employment dates or live customer usage are implied.

## Scope

- The default experience runs without a model key. It quotes the matched policy. The optional model can select one exact sentence. It cannot write free-form responses.
- To enable selection, export `CHAT_ENDPOINT` with a full chat-completions-compatible URL, `CHAT_MODEL` with a model name and, if required, a server-side `CHAT_KEY`. Use HTTPS or a local loopback endpoint. Keep tracing disabled. Restart the app.
- Enabling that option sends the accepted question, policy ID and policy text to that endpoint. Use only an approved provider and fictional input. Never commit a key.
- Validated with mocked provider replies and timeouts. No live language model was called. Review access is shared. Unresolved questions are stored in plaintext, and closing them retains the record. Before handling real messages, implement individual identities, redaction and retention limits.

The production configuration was exercised locally. This repository contains no public deployment, private credentials or customer data.
