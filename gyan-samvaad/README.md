# Gyan Samvaad website

Question and answer site for the yoga texts (Patañjali Yoga Sūtra and Haṭha Yoga Pradīpikā),
in English and Hindi. So far it has the settings, the database, the import of the questions and a
health check. There is no chat or web page yet.

## Setup

Needs Docker and Python 3.12, and about 10 GB of disk for the packages and the BGE-M3 model.
Run from this folder.

```bash
cp .env.example .env          # then set the database password and HF_HOME
docker compose up -d          # PostgreSQL + pgvector on 127.0.0.1:5433

cd backend
python3 -m venv .venv
# PyTorch first, built for CUDA 12; the default build needs a newer GPU driver
.venv/bin/pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu126
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m app.importer     # load the questions and embed them
```

## Import

```bash
cd backend
.venv/bin/python -m app.importer
```

It reads the two `.jsonl` files of the latest backend and the corrections typed into
[`docs/hatha_references_to_fix.csv`](../docs/hatha_references_to_fix.csv). Run it again after either
changes: only new and changed data is written and embedded, entries edited by an admin are left alone,
and nothing is deleted.

Entries from the Haṭha Yoga file with no book name and no reference are filed as **general**, under no
book. Filling in their link in the sheet moves them to the Haṭha Yoga Pradīpikā. A missing or broken
link is noted in `qa_entries.reference_problem`.

## Embedding models

Models are downloaded on first use into `HF_HOME`, and run on the CPU unless `EMBED_DEVICE=cuda`.
On a shared server, `OMP_NUM_THREADS=16` in front of a command limits the CPU threads it uses.

| Model | Vector size | Access |
|---|---|---|
| `BAAI/bge-m3` (`EMBED_MODEL`, used for search) | 1024 | open |
| `bharatgenai/Param2-Embedding-1.4B` | 2048 | accept its terms on Hugging Face, then `hf auth login` |

Param2 runs Python code from its repository, so it is fixed to one revision in
`backend/app/embeddings.py`. Read the new code before changing the revision.

To compare the models, import with both, then run the comparison:

```bash
cd backend
.venv/bin/python -m app.importer --models BAAI/bge-m3 bharatgenai/Param2-Embedding-1.4B
.venv/bin/python -m tools.compare_embeddings
```

The test questions and their right answers are in
[`backend/tools/compare_questions.csv`](backend/tools/compare_questions.csv). Add real questions
from users to make the result more reliable.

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
