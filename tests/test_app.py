import json
import os
import unittest
from unittest.mock import patch

import httpx
from app.main import app, index
from app.web import application
from app.workflow import SentenceSelector, build, gate
from evaluate import evaluate
from fastapi.testclient import TestClient


class BoundaryTests(unittest.TestCase):
    def test_health_and_frontend(self):
        with TestClient(app) as c:
            self.assertEqual(c.get("/healthz").json(), {"status": "ok"})
            self.assertEqual(c.get("/").status_code, 200)
            self.assertEqual(c.get("/static/app.js").status_code, 200)
            self.assertEqual(c.post("/api/unknown", content="test").status_code, 415)
            self.assertEqual(
                c.post(
                    "/api/unknown", json={}, headers={"Sec-Fetch-Site": "cross-site"}
                ).status_code,
                403,
            )

    def test_fail_closed(self):
        with (
            patch.dict(os.environ, APP_ENV="production", APP_PASSWORD="short"),
            self.assertRaises(RuntimeError),
        ):
            application("Test", "1")

    def test_production_auth(self):
        pw = "random-for-this-test-only"
        with (
            patch.dict(os.environ, APP_ENV="production", APP_PASSWORD=pw),
            TestClient(application("Test", "1")) as c,
        ):
            self.assertEqual(c.get("/healthz").status_code, 200)
            self.assertEqual(c.get("/docs").status_code, 401)
            self.assertEqual(c.get("/docs", auth=("demo", pw)).status_code, 404)


query = "What is the return window?"


class AssistantTests(unittest.TestCase):
    def test_question_set(self):
        report = evaluate()
        self.assertEqual(report["correct"], report["total"])

    def test_tie_goes_to_review(self):
        self.assertFalse(
            gate({"matches": [{"score": 0.65, "coverage": 1}, {"score": 0.63}]})[
                "accepted"
            ]
        )

    def test_quote(self):
        with TestClient(app) as c:
            r = c.post("/api/ask", json={"question": query}).json()
            self.assertEqual(r["source"]["id"], "RET-01")
            self.assertEqual(r["answer"], r["source"]["text"])
            self.assertEqual(
                c.post("/api/ask", json={"question": "   "}).status_code, 422
            )
            self.assertEqual(
                c.post("/api/ask", json={"question": "a" * 451}).status_code, 422
            )

    def test_stream(self):
        with TestClient(app) as c:
            steps = [
                json.loads(line)
                for line in c.post(
                    "/api/live", json={"question": query}
                ).text.splitlines()
            ]
            self.assertEqual(
                [s["step"] for s in steps], ["retrieve", "check", "answer"]
            )
            self.assertEqual(steps[-1]["result"]["mode"], "extractive")

    def test_review_dedup_and_close(self):
        with TestClient(app) as c:
            q = {"question": "Do you offer overseas shipping?"}
            a, b = [c.post("/api/ask", json=q).json() for _ in range(2)]
            self.assertIsNone(a["source"])
            self.assertEqual(a["ticket"], b["ticket"])
            self.assertEqual(len(c.get("/api/reviews").json()), 1)
            url = "/api/reviews/" + str(a["ticket"]) + "/close"
            self.assertEqual(c.post(url, json={}).status_code, 200)
            self.assertEqual(c.post(url, json={}).status_code, 404)
            self.assertEqual(c.get("/api/reviews").json(), [])

    def test_model_validation(self):
        selector = SentenceSelector("http://127.0.0.1:1234/complete", "test")
        graph = build(index, selector)
        actual = index.docs[0].page_content.split(".")[0] + "."
        for quote, source, mode in [
            (actual, "RET-01", "model-selected"),
            ("Fabricated.", "RET-01", "extractive-fallback"),
            (actual, "SHP-02", "extractive-fallback"),
        ]:
            payload = json.dumps({"id": source, "quote": quote})
            r = httpx.Response(
                200,
                request=httpx.Request("POST", selector.url),
                json={"choices": [{"message": {"content": payload}}]},
            )
            with patch("app.workflow.httpx.post", return_value=r):
                out = graph.invoke({"question": query})["result"]
                self.assertEqual(out["mode"], mode)
                self.assertIn(out["answer"], index.docs[0].page_content)
        with patch("app.workflow.httpx.post", side_effect=httpx.ReadTimeout("test")):
            self.assertEqual(
                graph.invoke({"question": query})["result"]["mode"],
                "extractive-fallback",
            )
