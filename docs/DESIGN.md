# ClauseLens design and API

## Workflow

```mermaid
flowchart TD
    Q["Question"] --> R["Retrieve top policies"]
    R --> C{"Score, margin and coverage pass?"}
    C -->|No| H["Create or reuse a review ticket"]
    C -->|Yes| S{"Optional model enabled?"}
    S -->|No| E["Quote entire policy"]
    S -->|Yes| V{"Exact sentence and source ID?"}
    V -->|Yes| L["Quote selected sentence"]
    V -->|No| E
```

## Retrieval and decisions

Nine fictional policy records live in `data/policies.json`. Each record has an ID, title, searchable terms and a policy paragraph. LangChain Core represents them as documents. A scikit-learn TF-IDF matrix indexes titles, terms and paragraphs. The answer always comes from the paragraph.

LangGraph executes retrieval, a decision node and either answer or review. Retrieval takes the three highest positive cosine similarities. A policy is accepted if the leading score is at least 0.20, the margin over the runner-up is at least 0.055 and the leading document covers at least 60% of distinct question terms after tokenization and stop-word removal. These are heuristics. They do not measure factual correctness. Missing evidence triggers review.

The optional LangChain prompt asks a chat model for a JSON object with a policy ID and one exact sentence. Only a matching ID and a full source sentence pass validation. Timeout, malformed output or a different quote falls back to the full policy. A correct quotation can still be irrelevant or incomplete, so reviewers should inspect the source. The default mode uses retrieval and extraction. Full generative RAG is future work.

## What changed during testing

Initially a standard shipping rule was returned for overseas shipping, and gift card expiry was returned for cash exchange. The top score alone failed to reflect unsupported parts of those questions. Adding the coverage test fixed both examples. Six more cases were added. The current run matched 24 of 24 curated questions in `data/questions.json`. These examples informed development. They cannot establish performance on new customers or paraphrases.

## Code and data model

- `PolicyIndex` loads the catalog once. `State` carries the question, matches, acceptance flag and outcome. `build` compiles the graph with a replaceable `SentenceSelector`.
- `POST /api/live` streams newline-delimited JSON from graph updates. A client sees retrieve, check and either answer or review. This streams workflow stages, not model tokens.
- The SQL table `reviews(id, question, opened, closed)` stores only escalated questions. A partial unique index prevents duplicate open records for the same trimmed, case-sensitive question. Closing a record makes a subsequent review possible.
- Scoring uses sparse matrix multiplication followed by a full sort of N scores. The sort costs O(N log N) with O(N) score storage. For a much larger catalog, use a top-k selection strategy and a separate search index.

## API contract

| Method and route | Return value |
|---|---|
| POST /api/ask | One answer or a review ticket |
| POST /api/live | One JSON object per workflow step |
| GET /api/policies | Public-facing fields from all nine policies |
| GET /api/reviews | Up to 50 open tickets, oldest first |
| POST /api/reviews/{ticket}/close | Send {} to close an open ticket |

Questions are trimmed and must have 4–450 characters.

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8103/api/", timeout=15) as c:
    for question in ["What is the return window?", "Do you offer overseas shipping?"]:
        print(c.post("ask", json={"question": question}).json())
```

### Remaining v1.0 backlog

1. **12 hours** · Build a separate, previously unseen evaluation set with paraphrases, mixed intents and difficult unsupported topics. Report correct citations, unsupported answers and unnecessary escalations separately.
2. **12 hours** · Compare the lexical index with hybrid search and a local model on the same held-out set. Verify live provider timeouts, exact quotations and fallback behavior. Record latency and answer quality before deciding whether to enable generation.
3. **12 hours** · Add reviewer authentication, explicit roles, input redaction, retention and deletion controls. Test review permissions and recovery from a database backup. Release only after these checks pass.
