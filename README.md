# Bloom & Home | AI Customer Support Assistant

A document-grounded customer support assistant embedded in a fictional homeware storefront, with a separate human support desk. Built as a local portfolio demonstration using synthetic store policies; no actual orders, customer accounts, payments or external notifications are connected.

## Features

- Document ingestion for TXT, Markdown and text-based PDFs, with source/page metadata.
- Paragraph-aware chunking (up to 180 words; 30-word overlap for long paragraphs), local Chroma embeddings and cosine-distance retrieval.
- Gemini-generated answers grounded in retrieved documents, with exact-quote citation validation and readable policy references.
- Lightweight follow-up context, deterministic greetings and scope checks, plus a human-assistance option for unsupported queries.
- A floating customer chat widget on a staging storefront.
- Two-way human chat: explicit handoff, persistent SQLite transcripts, automatic polling every three seconds on both interfaces, and an end-chat action. AI calls are bypassed during active human support.
- Password-protected local agent dashboard, ticket status, session ownership checks and idempotent message keys.

## Architecture

```mermaid
flowchart TD
    A[Streamlit storefront and chat] --> B{Active human conversation?}
    B -->|Yes| H[(SQLite tickets and messages)]
    H <--> I[Streamlit agent dashboard]
    B -->|No| C{Greetings and scope checks}
    C -->|Support question| D[ChromaDB cosine retrieval]
    J[Local policy files] --> K[Paragraph-aware chunks]
    K --> D
    D --> E[Gemini with retrieved evidence]
    E --> F[Validate cited excerpts]
    F -->|Supported| A
    F -->|Insufficient evidence| G[Offer human help]
    G -->|Customer confirms| H
```

**Stack:** Python, Streamlit, ChromaDB, Chroma's default local MiniLM embedding model, Google Gemini API, SQLite, PyPDF and pytest. The vector index is ephemeral and cached by Streamlit; tickets persist locally. Conversational context is session-local, not a persistent user profile.

## Measured results

Local Mac development evaluation, December 16, 2026. ChromaDB 1.5.9, top-k = 3, maximum cosine distance = 0.65. The same 12 synthetic questions were used before and after optimizing chunking.

| Metric | Baseline | Optimized |
| --- | ---: | ---: |
| Top-1 source accuracy | 83.33% | 100% |
| Source Recall@3 | 83.33% | 100% |
| MRR@3 | 0.8333 | 1.0000 |
| Precision@3 (fixed denominator) | 27.78% | 33.33% |
| Warm retrieval P50 | 54.46 ms | 55.54 ms |
| Warm retrieval P95 (nearest rank) | 55.79 ms | 57.66 ms |
| Retrieval misses | 2 / 12 | 0 / 12 |
| Automated tests passed | 27 | 30 |

The two original misses involved cancellation and payment disputes. Separating mixed-topic paragraphs improved source retrieval without relaxing the distance threshold or changing the embedding model. Each evaluation question has one labelled relevant source, so the fixed-denominator Precision@3 ceiling is 33.33%. These are **development-set, source-level retrieval results**, not independent generalization results or generated-answer accuracy. Warm retrieval latency excludes LLM calls, indexing and browser rendering. The local test suite completed in 0.07 s in the final reported run; this is test runtime, not chat latency.

## Run locally

Python 3.9 was used in the original local demo. Use a compatible Python environment (newer versions may also work, but were not benchmarked here).

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
cp .streamlit/secrets.example.toml .streamlit/secrets.toml
```

Edit `.streamlit/secrets.toml` locally:

```toml
GEMINI_API_KEY = "YOUR_KEY"
GEMINI_MODEL = "YOUR_AVAILABLE_GEMINI_MODEL_ID"
SUPPORT_AGENT_PASSWORD = "CHOOSE_A_PRIVATE_PASSWORD_AT_LEAST_12_CHARACTERS"
```

Use your own available Gemini model. Never commit this secrets file. The first vector query may download the local embedding model. Optional local photo assets can be downloaded with `python download_photos.py` if present; otherwise the storefront uses its remote image links. See `PHOTO_CREDITS.md` for attribution.

Start the customer site in one activated terminal:

```bash
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Start the support dashboard in a second activated terminal in the same directory:

```bash
source .venv/bin/activate
python -m streamlit run agent_dashboard.py --server.address 127.0.0.1 --server.port 8502
```

Open http://127.0.0.1:8501 for customers and http://127.0.0.1:8502 for the agent. Request human help in the customer widget, sign into the agent dashboard, select the ticket, exchange messages, and end the human chat to return to AI support.

## Evaluation

```bash
python -m pytest -q
python evaluate_support_rag.py
python evaluate_holdout.py
```

The first two commands reproduce the unit and development retrieval checks. The last command tests eight new, separately authored paraphrases against the same fictional documents. Optional `python evaluate_holdout.py --live` makes up to eight Gemini calls to measure warm retrieval-plus-generation latency and prints answers and expected facts for human review. It does not automatically score semantic correctness. Results of these extra checks have not yet been measured on the target Mac.

## Main files

| File | Responsibility |
| --- | --- |
| `app.py` | Storefront, AI chat and customer human-chat interface |
| `rag.py` | Chunking, Chroma retrieval, Gemini adapter and citation checks |
| `support_logic.py` | Deterministic greetings and human-help intent |
| `tickets.py` | SQLite ticket/message persistence and session ownership |
| `agent_dashboard.py` | Local support desk and agent replies |
| `knowledge/` | Fictional shipping, returns, products and support documents |
| `tests/` | Regression, RAG and support messaging tests |
| `evaluate_support_rag.py` | Development retrieval evaluation and diagnostics |
| `evaluate_holdout.py` | Additional paraphrase and optional live latency evaluation |

## Security and limitations

Local demo only. Keep both servers bound to localhost. Do not enter real customer data. Exact-quote checking validates that cited text exists, not that every generated claim is entailed. Scope checks and retrieval thresholds are heuristic; this is not a guarantee against hallucination or prompt injection. The agent dashboard uses a shared demo password, not production identity or role-based access. Persistent human transcripts must remain private. Before deploying publicly, add proper identity and authorization, rate limits, data retention controls, monitoring, and a shared durable database as appropriate. Separate Streamlit deployments would need shared ticket storage for cross-service messaging. The knowledge documents describe fictional policies; the actual support handoff is local, not an external email or live commercial service.
