# Gyan Samvaad app

The app for laptops and phones (Android, iPhone/iPad, Windows, macOS, Linux) and its own server. It is
separate from the [website](../website/README.md): its own code, database, accounts and model
servers. It reads the same question files, in [`data/`](../data/).

| Folder | Holds |
|---|---|
| `server/` | the app server: API, database tables, import of `data/`, answering, voice |
| `speech/` | the app server's speech service: speech to text and text to speech |
| `client/` | the app (from step C3) |
| `compose.yaml` | the app server's database, answer model and speech service |

Being built, one step at a time: C1 server (done), C2 voice (done), C3 the app and a Linux build, C4 Android,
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

## Voice

The app server can write down a spoken question and read an answer aloud, with its own speech service
(about 11 GB of one GPU; set `SPEECH_GPU`):

```bash
docker compose --profile speech up -d speech   # the first start takes a few minutes
```

Then set `SPEECH_URL=http://127.0.0.1:8310` in `.env` and restart the server. `GET /api/me` then says
`speech: true`, and the app shows the microphone.

| Language | Speech to text | Text to speech |
|---|---|---|
| Hindi | Shrutam-2 (`bharatgenai/Shrutam-2`) | Sooktam 2 (`bharatgenai/sooktam2`) |
| English | whisper-large-v3-turbo (`openai/whisper-large-v3-turbo`) | Sooktam 2 |

These are the same downloaded models as the website's, read from `HF_HOME` (see the website's README to
download them), but this is a separate service with its own GPU memory. No audio is stored. Answers
are read with their Sanskrit verse, and numbers are spoken as words. Only the device that asked can have
an answer read. Each address may make 20 voice requests a minute.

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
| `GET /api/me` | `signed_in`, `email`, `guest_questions`, `speech` |
| `POST /api/auth/register`, `POST /api/auth/login` | `email`, `password`, `keep_guest_chats` |
| `POST /api/auth/logout` | |
| `DELETE /api/account` | `password` |
| `GET /api/conversations`, `GET`/`DELETE /api/conversations/{id}`, `DELETE /api/conversations` | history |
| `PUT`/`DELETE /api/messages/{id}/feedback` | `rating` (1 or -1), `comment` |
| `POST /api/speech/transcribe?language=hi\|en` | the recording as the body (webm, ogg, mp4, m4a, wav and others, up to 5 MB and a minute); returns `text` |
| `POST /api/messages/{id}/speech` | the answer read aloud, as WAV |
| `GET /api/health` | |

Forgotten password: `.venv/bin/python -m gyan_app.accounts set-password EMAIL`.

## Tests

```bash
cd server && .venv/bin/pytest
```

They use the database `gyan_app_test`, not `gyan_app`, with stand-ins for the models.

## Where the code came from

The answering, import, history and voice code, and the speech service, started as a copy of the website's, and now changes on its own:
a fix in one product does not reach the other.
