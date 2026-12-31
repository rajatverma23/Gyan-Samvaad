# Gyan Samvaad app

The app for laptops and phones (Android, iPhone/iPad, Windows, macOS, Linux) and its own server. It is
separate from the [website](../website/README.md): its own code, database, accounts and model
servers. It reads the same question files, in [`data/`](../data/).

| Folder | Holds |
|---|---|
| `server/` | the app server: API, database tables, import of `data/`, answering |
| `client/` | the app (from step C3) |
| `compose.yaml` | the app server's database and answer model |

Being built, one step at a time: C1 server (done), C2 voice, C3 the app and a Linux build, C4 Android,
C5 Windows, macOS and iPhone/iPad, C6 deploying and releases.

## Server setup

Needs Docker and Python 3.12. Run from this folder.

```bash
cp .env.example .env      # set POSTGRES_PASSWORD (in both lines) and HF_HOME
docker compose up -d      # the database, on 127.0.0.1:5434

cd server
python3 -m venv .venv
.venv/bin/pip install torch==2.14.1+cpu --extra-index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/python -m gyan_app.importer                       # load data/ and embed the questions
.venv/bin/uvicorn gyan_app.main:app --host 127.0.0.1 --port 8110
```

The search model `bharatgenai/Param2-Embedding-1.4B` must be in `HF_HOME` first; it is gated, so accept
its terms on Hugging Face and download it with `hf download` (see the website's README for the
command). The same downloaded files serve both products.

For model-written answers, start the answer model (about 20 GB of one GPU; set `LLM_GPU`) and set
`LLM_BASE_URL=http://127.0.0.1:8210/v1`:

```bash
docker compose --profile llm up -d llm
```

Without it, the stored answers are returned. Answering works as on the website: the closest stored
question is found (a numbered verse by its number), nothing below `SIMILARITY_THRESHOLD`, and the
model writes the answer from that one entry; references come from the data.

After `data/` changes, run the import again.

## Sign-in with tokens

The app keeps two tokens, as a phone app should, instead of cookies:

- **Guest token:** returned as `guest_token` by the first question asked on a device. Send it as
  `X-Guest-Token`.
- **Account token:** returned as `token` by register and sign-in. Send it as
  `Authorization: Bearer <token>`. If the reply says `forget_guest_token`, the guest's chats became
  the account's: drop the guest token.

Both last 30 days after their last use (`SESSION_DAYS`) and are stored only as hashes. Signing out
drops the account token only, so chats left with the guest show again. As on the website, the guest's
chats move to an account only when `keep_guest_chats` says so, and that must be said when there are
some.

Only the app's own screens may call the API from a web view (`APP_ORIGINS`, Tauri's origins by
default). Another website gets no access, and has no token anyway. One address may ask 30 questions a
minute; five wrong passwords for an email block it for 15 minutes.

| Request | |
|---|---|
| `POST /api/chat` | `question`, `language` (`en`, `hi`), `input_mode`, `conversation_id` |
| `GET /api/me` | `signed_in`, `email`, `guest_questions` |
| `POST /api/auth/register`, `POST /api/auth/login` | `email`, `password`, `keep_guest_chats` |
| `POST /api/auth/logout` | |
| `DELETE /api/account` | `password` |
| `GET /api/conversations`, `GET`/`DELETE /api/conversations/{id}`, `DELETE /api/conversations` | history |
| `PUT`/`DELETE /api/messages/{id}/feedback` | `rating` (1 or -1), `comment` |
| `GET /api/health` | |

Forgotten password: `.venv/bin/python -m gyan_app.accounts set-password EMAIL`.

## Tests

```bash
cd server && .venv/bin/pytest
```

They use the database `gyan_app_test`, not `gyan_app`, with stand-ins for the models.

## Where the code came from

The answering, import and history code started as a copy of the website's, and now changes on its own:
a fix in one product does not reach the other.
