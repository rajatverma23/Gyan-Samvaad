# Gyan Samvaad website

Question and answer site for the yoga texts (Patañjali Yoga Sūtra and Haṭha Yoga Pradīpikā),
in English and Hindi. So far it has the database, the import of the questions, the chat API and
the chat page. Accounts, ratings, the admin page and voice are still to come.

## Setup

Needs Docker, Python 3.12, Node 22.12 or newer and about 15 GB of disk for the packages and the search model (about
14 GB more for the answer model). The search model is gated: see [Embedding models](#embedding-models)
first. Run from this folder.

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

cd ../frontend
npm ci
npm run build                        # the API then serves the page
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
book. The 48 there now have no real answer, only the old bot's apology, so they are marked inactive
and not searched. Filling in their link in the sheet moves them to the Haṭha Yoga Pradīpikā. A missing or broken
link is noted in `qa_entries.reference_problem`.

## Embedding models

Models are downloaded on first use into `HF_HOME`, and run on the CPU unless `EMBED_DEVICE=cuda`.
`EMBED_THREADS` limits the CPU threads used, for a shared server.

| Model | Vector size | Access |
|---|---|---|
| `bharatgenai/Param2-Embedding-1.4B` (used for search) | 2048 | accept its terms on Hugging Face, then `HF_HOME=... hf auth login` |
| `BAAI/bge-m3` | 1024 | open |

`EMBED_MODEL` chooses the one used for search. Run the import after changing it.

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
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8100   # loads the search model, then answers
```

Open http://127.0.0.1:8100. From another computer, forward the port first
(`ssh -L 8100:127.0.0.1:8100 you@server`, or the Ports panel of VS Code).

```bash
curl http://127.0.0.1:8100/api/health
curl http://127.0.0.1:8100/api/chat -H 'Content-Type: application/json' \
  -d '{"question": "What is Yoga?", "language": "en"}'
```

## Chat page

`frontend/` is a React app built with Vite. It has English and Hindi, light and dark themes, and fits
phones. Each answer shows its Sanskrit verse and reference. Fonts are bundled, so the page loads
nothing from other sites. A chat is kept until the browser tab is closed.

```bash
cd frontend
npm run dev      # development server with reload, http://127.0.0.1:5173; needs the API on 8100
npm run build    # after a change, for the API to serve
```

The page's wording and example questions are in `frontend/src/strings.js`.

## Model server

`openai/gpt-oss-20b` writes the answers. It runs with vLLM and needs one NVIDIA GPU with about 20 GB
free. Without it (`LLM_BASE_URL` empty, or the server stopped) the API returns the stored answers.

```bash
# once: download the model (about 14 GB) into HF_HOME
HF_HOME=/home/you/.cache/huggingface backend/.venv/bin/hf download openai/gpt-oss-20b \
  --exclude "original/*" "metal/*"

# set LLM_GPU in .env to a GPU with free memory (nvidia-smi), and LLM_BASE_URL=http://127.0.0.1:8200/v1
docker compose up -d llm        # takes a few minutes
docker compose logs -f llm
docker compose stop llm         # frees the GPU
```

## Chat API

`POST /api/chat`

| Field | |
|---|---|
| `question` | up to 1000 characters |
| `language` | `en` or `hi`: the language of the answer |
| `input_mode` | `typed` (default) or `voice` |
| `conversation_id` | from an earlier reply, to continue that chat; leave out to start one |

The reply has `answer`, `answered`, `answer_source` (`model`, `stored` or `none`), `reference`
(book, verse, page, link), `sanskrit`, `sanskrit_romanised`, `suggestion` (a question to ask next),
`conversation_id` and `message_id`.

How a question is answered:

1. In an ongoing chat, the model first turns a follow-up ("how do I do it?") into a full question.
   A question that is already a stored one, such as a clicked suggestion, is left as it is.
2. The closest stored question is found. A numbered verse ("the 30th shloka", "बारहवाँ सूत्र") is
   looked up by its number.
3. Below `SIMILARITY_THRESHOLD` nothing is answered.
4. The model writes the answer from that one entry, using its English and Hindi answers, or says
   the entry is about something else, which also counts as nothing found. References, links and
   Sanskrit come from the database, never from the model.
5. The question, answer, score and timing are saved.

The check in step 4 is not perfect: on test questions it caught 5 of 9 wrong matches and refused no
right one. Without the model server, the stored answer of the closest entry is returned unchecked.

## Test

The database must be running. Tests create and use `gyan_test`, not `gyan`.

```bash
cd backend && .venv/bin/pytest
cd frontend && npm test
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
