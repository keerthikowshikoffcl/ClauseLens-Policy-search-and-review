import json
import os
from datetime import UTC, datetime

from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from .web import Database, application, database_path
from .workflow import PolicyIndex, SentenceSelector, build


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=4, max_length=450)


class Policy(BaseModel):
    id: str
    title: str
    text: str


class Citation(Policy):
    coverage: float
    score: float


class Outcome(BaseModel):
    status: str
    answer: str
    source: Citation | None
    mode: str
    ticket: int | None = None


class Review(BaseModel):
    id: int
    question: str
    opened: str


index = PolicyIndex()
endpoint = os.getenv("CHAT_ENDPOINT")
selector = SentenceSelector(endpoint, os.environ["CHAT_MODEL"]) if endpoint else None
graph = build(index, selector)
db = Database(
    database_path("reviews"),
    """
CREATE TABLE IF NOT EXISTS reviews(
 id INTEGER PRIMARY KEY, question TEXT NOT NULL, opened TEXT NOT NULL, closed TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_open ON reviews(question) WHERE closed IS NULL;
""",
)
app = application("ClauseLens", "0.3.0", db)


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def enqueue(question):
    with db.connect(True) as c:
        c.execute(
            "INSERT OR IGNORE INTO reviews(question,opened) VALUES(?,?)",
            (question, now()),
        )
        return c.execute(
            "SELECT id FROM reviews WHERE question=? AND closed IS NULL", (question,)
        ).fetchone()[0]


def steps(body):
    for change in graph.stream(body.model_dump(), stream_mode="updates"):
        for name, values in change.items():
            event = {"step": name, **values}
            if name == "review":
                event["result"]["ticket"] = enqueue(body.question)
            yield event


@app.post("/api/ask", response_model=Outcome, response_model_exclude_unset=True)
def ask(body: Question):
    return list(steps(body))[-1]["result"]


@app.post(
    "/api/live",
    response_class=StreamingResponse,
    responses={
        200: {"content": {"application/x-ndjson": {"schema": {"type": "string"}}}}
    },
)
def live(body: Question):
    return StreamingResponse(
        (json.dumps(event) + "\n" for event in steps(body)),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no"},
    )


@app.get("/api/policies", response_model=list[Policy])
def policies():
    return [
        {"id": d.metadata["id"], "title": d.metadata["title"], "text": d.page_content}
        for d in index.docs
    ]


@app.get("/api/reviews", response_model=list[Review])
def queue():
    with db.connect() as c:
        items = c.execute(
            "SELECT id,question,opened FROM reviews WHERE closed IS NULL ORDER BY id LIMIT 50"
        )
        return [dict(x) for x in items]


@app.post("/api/reviews/{ticket}/close")
def close(ticket: int, body: dict):
    with db.connect(True) as c:
        row = c.execute(
            "UPDATE reviews SET closed=? WHERE id=? AND closed IS NULL", (now(), ticket)
        )
        if not row.rowcount:
            raise HTTPException(404, "Open review not found.")
    return {"closed": ticket}
