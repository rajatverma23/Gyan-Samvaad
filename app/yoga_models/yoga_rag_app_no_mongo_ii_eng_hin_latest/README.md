# Yoga Sutra chatbot backend (in memory)

The API that the WhatsApp bot and the small web UI use. It answers questions on the
Patañjali Yoga Sūtra and the Haṭha Yoga Pradīpikā in English and Hindi.

The new website in [`website/`](../../../website/README.md) replaces it step by step.

## What it does

- Finds the stored question closest to the user's question (BGE-M3 embeddings, FAISS).
- If the similarity is at least 0.72, returns the **stored** answer with its Sanskrit text and reference.
  Otherwise it apologises. In both cases it suggests a follow-up question.
- Keeps conversations in memory only. A restart loses them.

It also loads `openai/gpt-oss-20b` at start-up, but **does not use it** to write answers. That
needs a lot of GPU memory. There is no web search and no database.

## Run

The models are cached in `HF_HOME` (by default `~/.cache/huggingface`).

With Python, from this folder:

```bash
# PyTorch built for CUDA 12; the default build needs a newer GPU driver
pip install torch==2.14.1 --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
uvicorn main_yoga_sutras:app --host 0.0.0.0 --port 8006
```

With Docker (needs the NVIDIA container toolkit, and a `.env` file here, which may be empty):

```bash
docker compose up -d
docker compose logs -f app
docker compose down
```

The compose file runs as user 1003. Set `PUID` and `PGID` to your own if they differ.

## Use

```bash
python client_yoga_sutras.py                      # interactive chat
python client_yoga_sutras.py "What is yoga?"      # one question

curl -X POST http://localhost:8006/chat/ \
  -F "input=What is yoga?" -F "session_id=test-123" -F "lang=English"
```

| Endpoint | Does |
|---|---|
| `POST /chat/` | answer a question (`input`, `session_id`, `lang` = `English` or `Hindi`) |
| `POST /reset-session/` | only replies "reset"; the history is not cleared |
| `GET /health` | fixed status report |
| `GET /stats` | number of loaded entries and the threshold |

## Files

| File | Holds |
|---|---|
| `main_yoga_sutras.py` | the API |
| `chatbot_yoga_sutras.py` | the conversation steps (LangGraph) |
| `rag_engine_yoga_sutras.py` | models, search, answer format; the 0.72 threshold is `SIM_THRESHOLD` here |
| `prompt_yoga_sutras.py` | prompts |
| `client_yoga_sutras.py` | command-line client |
| `../../../data/` | the questions and answers (`.jsonl`), shared with the website; `YOGA_DATA_DIR` can point elsewhere |

Broken Haṭha Yoga references are listed for correction in
[`data/hatha_references_to_fix.csv`](../../../data/hatha_references_to_fix.csv), which the website
imports too.
