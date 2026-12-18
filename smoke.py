"""Probe a temporary production process on loopback with disposable data and credentials."""

import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent


def check(value, reason):
    if not value:
        raise RuntimeError(reason)


def exercise(client):
    response = client.post(
        "/api/live", json={"question": "How long do I have to return an item?"}
    )
    events = [json.loads(line) for line in response.iter_lines()]
    check(
        [e["step"] for e in events] == ["retrieve", "check", "answer"], "Missing step"
    )
    check(events[-1]["result"]["source"]["id"] == "RET-01", "Wrong policy")
    print("PASS  streamed retrieve, check and answer with RET-01")
    unknown = client.post(
        "/api/ask", json={"question": "Do you offer overseas shipping?"}
    ).json()
    check(unknown["status"] == "review", "Unsupported query was answered")
    check(
        client.get("/api/reviews").json()[0]["id"] == unknown["ticket"],
        "Missing review",
    )
    print("PASS  unsupported shipping question queued for review")


def run():
    with tempfile.TemporaryDirectory() as scratch:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        pw = secrets.token_urlsafe(32)
        env = dict(
            os.environ,
            APP_ENV="local",
            BIND_HOST="127.0.0.1",
            PORT=str(port),
            APP_PASSWORD=pw,
            DATA_DIR=scratch,
        )
        for name in ["SCORER_URL", "CHAT_ENDPOINT"]:
            env.pop(name, None)
        worker = subprocess.Popen(
            [sys.executable, "serve.py", "--production"], cwd=ROOT, env=env
        )
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10
            ) as client:
                for _ in range(240):
                    if worker.poll() is not None:
                        raise RuntimeError("Server exited early")
                    try:
                        if client.get("/healthz").status_code == 200:
                            break
                    except httpx.ConnectError:
                        pass
                    time.sleep(0.25)
                else:
                    raise RuntimeError("Server did not start within 60 seconds")
                check(
                    client.get("/").status_code == 401,
                    "Unauthenticated request was accepted",
                )
                client.auth = ("demo", pw)
                check(
                    client.get("/").status_code == 200, "Authenticated request failed"
                )
                check(client.get("/docs").status_code == 404, "Docs should be disabled")
                print("PASS  health, authentication and production route settings")
                exercise(client)
        finally:
            worker.terminate()
            try:
                worker.wait(timeout=20)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait()


if __name__ == "__main__":
    run()
