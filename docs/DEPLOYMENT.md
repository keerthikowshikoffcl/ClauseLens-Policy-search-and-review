# Deploying ClauseLens as a private demo

This is a Python web service with a writable SQLite volume. A static-file host cannot execute the API. The deployment unit is one Python process on a private service with a persistent local disk. The configuration was tested on loopback. No hosting account is connected.

## 1. Reproduce the local verification

From the repository root in an active Python 3.12 environment, install the locked test set on a compatible Linux host. If a platform lacks a locked wheel, use the compatible ranges in `requirements.txt` and repeat all checks before release.

```bash
python -m pip install -r requirements.lock
python -m pip check
python -m unittest -v
python smoke.py
```

For an interactive, production-mode check on Windows after running the launcher, open a separate PowerShell session in this repository. Stop any existing local process on the same port first.

```powershell
$env:BIND_HOST = "127.0.0.1"
$env:APP_PASSWORD = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
$env:APP_PASSWORD
.\.venv\Scripts\python.exe serve.py --production
```

The password is printed once in your private terminal. Keep it out of recordings. Sign in as **demo** at http://127.0.0.1:8103. Close the terminal and browser session when finished. The automated smoke test uses a separate disposable database. This interactive command uses the normal data directory unless overridden.

## 2. Configure a private host

1. Deploy this folder as the repository root. Select Python 3.12. Set the build command to `python -m pip install -r requirements.lock`.
2. Mount one writable persistent local disk at `/data`. Set `DATA_DIR=/data`. A fresh path creates the schema. An ephemeral filesystem loses state at restart.
3. Add a unique randomly generated ASCII `APP_PASSWORD` of at least 24 characters in the host's secrets settings. Set `APP_ENV=production`. The username is `demo`. `.env.example` lists the variables for reference. The code reads the process environment directly.
4. Set the start command to `python serve.py --production`. The included Procfile declares it. Leave `PORT` to the host or set the assigned port. Production binds to 0.0.0.0 unless `BIND_HOST` is set. Use exactly one worker and one instance with this SQLite design.
5. Put the service behind HTTPS and restrict access to invited testers. Set request size and rate limits at the host. Allow streamed responses, disable response buffering and use idle timeouts above 30 seconds. Keep credentials, authorization headers and request bodies out of logs.
6. Configure the health check at `GET /healthz`. Expect HTTP 200 and a JSON status of ok. Then check that an anonymous request to the root receives 401, an authorized user can open the dashboard, and the authenticated API explorer returns 404. Repeat the README demo and confirm persistence across a restart.

## 3. Project-specific settings

- The default experience runs without a model key. It quotes the matched policy. The optional model can select one exact sentence. It cannot write free-form responses.
- To enable selection, export `CHAT_ENDPOINT` with a full chat-completions-compatible URL, `CHAT_MODEL` with a model name and, if required, a server-side `CHAT_KEY`. Use HTTPS or a local loopback endpoint. Keep tracing disabled. Restart the app.
- Enabling that option sends the accepted question, policy ID and policy text to that endpoint. Use only an approved provider and fictional input. Never commit a key.
- Validated with mocked provider replies and timeouts. No live language model was called. Review access is shared. Unresolved questions are stored in plaintext, and closing them retains the record. Before handling real messages, implement individual identities, redaction and retention limits.

## 4. Recovery and limits

Before changing versions, make a consistent backup with SQLite's backup API. Replace the path if your disk mount differs. Choose a new backup name each time.

```python
from pathlib import Path
import sqlite3

source = Path("/data/reviews.sqlite3")
target = source.with_name(source.stem + "-before-release.sqlite3")
if not source.is_file() or target.exists():
    raise RuntimeError("Check the source and choose an unused backup name")
with sqlite3.connect(source) as live, sqlite3.connect(target) as copy:
    live.backup(copy)
    if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise RuntimeError("Backup verification failed")
```

Store a copy outside the service disk. To roll back, stop writes, preserve the current directory, select the previous code revision and restore the checked backup under the original database name in a **fresh** directory. Point `DATA_DIR` there. Restart, verify the health endpoint and check a known record. Restoring an old snapshot omits later writes, so reconcile them before reopening access.

## Troubleshooting

| Symptom | First check |
|---|---|
| The launcher closes | Run it from a terminal and check `py -3.12 --version`, network access and available disk space. |
| Address in use | Stop the previous service or choose another `PORT` and open that address. |
| Data disappears after a restart | Inspect the volume mount and resolved `DATA_DIR`. |
| The UI updates all at once | Check the proxy's streaming and buffering configuration. |
| A write returns 415, 413 or 422 | Use application/json, an explicit Content-Length within 16 KiB and the documented fields. |
| Startup rejects production | Check the password length, environment mode and disk permissions. |

Shared Basic authentication is appropriate only for a restricted demo over TLS. Before any public rollout, add per-user authentication, authorization, auditing, abuse controls, privacy review, retention limits and realistic capacity testing. Keep sample data fictional.
