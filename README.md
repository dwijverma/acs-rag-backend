# ACS RAG Backend

Production-oriented FastAPI backend for an SOP RAG assistant.

This project is separate from the prototype app. It stores application data, chunks,
images, embeddings, query traces, and analytics records in MongoDB Atlas.

## Features

- Document ingestion through `POST /ingest`
- Local sentence-transformer embeddings
- MongoDB Atlas Vector Search retrieval
- MongoDB text search fallback path for sparse retrieval
- Reranking with Flashrank
- Query traces stored in MongoDB for analytics
- Extracted images stored in MongoDB as base64 assets
- Structured answer blocks so the frontend can render images inline near relevant text
- Local per-ingestion debug log files under `logs/ingestion`
- Document admin routes
- Analytics routes

## Setup

```powershell
cd C:\Users\dwijverma\Desktop\acs-rag-backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set:

```text
MONGO_URI=...
MONGO_DB_NAME=acs_rag
GROQ_API_KEY=...
```

Run:

```powershell
uvicorn app.main:app --reload --port 8000
```

## MongoDB Atlas Vector Index

Create an Atlas Vector Search index on the `chunks` collection.

Index name must match:

```text
MONGO_VECTOR_INDEX=chunk_vector_index
```

Vector path:

```text
embedding
```

Dimensions for the default model:

```text
1024
```

Similarity:

```text
cosine
```

Filter field:

```text
status
```

## API

### Ingest

```http
POST /ingest
Content-Type: multipart/form-data
file=<docx_or_pdf>
```

Optional header:

```text
X-User-Email: admin@advatix.com
```

### Query

```http
POST /query
Content-Type: application/json

{
  "user_input": "What is the A1 kitting verification step?",
  "user_email": "employee@advatix.com"
}
```

Response includes:

- `answer`
- `answer_blocks`
- `sources_used`
- `trace_id`

The frontend should render `answer_blocks` in order. Image blocks contain a URL
like `/assets/{asset_id}`.

### Documents

- `GET /documents`
- `GET /documents/{document_id}`
- `DELETE /documents/{document_id}`
- `GET /documents/{document_id}/chunks`
- `GET /documents/{document_id}/assets`

### Analytics

- `GET /analytics/summary`
- `GET /analytics/traces`
- `GET /analytics/traces/{trace_id}`

## Notes

- Images are stored in MongoDB for now to keep the stack simple. This is acceptable
  for a small prototype, but it will consume Atlas free-tier storage quickly.
- Original uploaded files are not stored by default. Parsed text, assets, chunks,
  embeddings, and traces are stored.
- Microsoft Entra ID auth is not implemented yet. The route headers and schemas
  are ready for user identity once auth is added.
