# Gyan Samvaad website

Question and answer site for the yoga texts (Patañjali Yoga Sūtra and Haṭha Yoga Pradīpikā),
in English and Hindi. So far it has the foundations: settings, database tables and a health check.

## Setup

Needs Docker and Python 3.12. Run from this folder.

```bash
cp .env.example .env          # then set the database password and HF_HOME
docker compose up -d          # PostgreSQL + pgvector on 127.0.0.1:5433

cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
```

## Run

```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8100
curl http://127.0.0.1:8100/api/health
```

## Test

The database must be running. Tests create and use `gyan_test`, not `gyan`.

```bash
cd backend
.venv/bin/pytest
```

## Data

| Table | Holds |
|---|---|
| `users` | accounts and guests (`guest`, `user`, `admin`) |
| `sources` | the books |
| `qa_entries` | stored questions and answers with their references |
| `qa_embeddings` | one vector per entry, language and embedding model |
| `conversations` | chats |
| `messages` | each question with its answer, score, source and timing |
| `feedback` | thumbs up or down, with an optional comment |

Conversations are saved to improve the answers. **Deleting history does not erase the messages:** it
removes the link between them and the account, so they no longer appear to the user. The site's
notice to users has to say this.

The tables are defined in `backend/app/models.py`. After changing them, add a migration with
`.venv/bin/alembic revision --autogenerate -m "what changed"` and review the file.

## Database

```bash
docker compose ps             # status
docker compose stop           # stop; data is kept
docker compose down -v        # remove it and ALL data
```
