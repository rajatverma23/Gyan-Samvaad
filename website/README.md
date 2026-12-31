# Gyan Samvaad (website version)

Question and answer site for the yoga texts (Patañjali Yoga Sūtra and Haṭha Yoga Pradīpikā),
in English and Hindi. So far it has the database, the import of the questions, the chat API, the
chat page, accounts, chat history, ratings of answers, the admin page, voice and deployment with
Docker. To run the site for others, see [Deploying](#deploying); the sections after it describe each
part, and how to run it for development.

## Deploying

Needs Docker with Compose, and about 6 GB of disk for the images and the search model. The answer
model and voice also need NVIDIA GPUs, the NVIDIA container toolkit, and much more disk: about 22 GB
for the model server's image, 7 GB for the voice image, and the models. All commands run from this
folder.

```bash
cp .env.example .env
```

Set `POSTGRES_PASSWORD` in `.env` (letters and digits only: it becomes part of an address) and
`HF_HOME`, the folder the models are kept in. The containers download nothing, so fetch the models
into it first. The search model is gated: accept its terms on its Hugging Face page, then

```bash
python3 -m venv ~/hf-tool && ~/hf-tool/bin/pip install huggingface_hub
export HF_HOME=/home/you/.cache/huggingface            # the same folder as in .env
~/hf-tool/bin/hf auth login
~/hf-tool/bin/hf download bharatgenai/Param2-Embedding-1.4B --revision 96ba7c9b464f438c46392ec3b8e7c2610d0a18f9
```

For the answer model and voice, use the commands under [Model server](#model-server) and
[Voice](#voice) with `~/hf-tool/bin/hf`. Then start the site:

```bash
docker compose --profile site up -d --build             # database, website, web server, backups
docker compose exec api python -m app.importer          # once: load the questions
```

Open http://127.0.0.1:8480 on the server, or forward the port from another computer
(`ssh -L 8480:127.0.0.1:8480 you@server`). Database migrations run whenever the API starts. To use
the [admin page](#admin-page), create an account on the site, then:

```bash
docker compose exec api python -m app.accounts make-admin someone@example.org
```

### Answer model and voice

Without them the site returns the stored answers and has no voice buttons.

```bash
# answer model: set LLM_GPU (about 20 GB free)
docker compose --profile llm up -d llm

# voice: set SPEECH_GPU (15 GB free) and SITE_SPEECH_URL=http://speech:8000
docker compose --profile site --profile speech up -d --build
```

On a server that only runs the site, set `COMPOSE_PROFILES=site,llm,speech` in `.env`; then
`docker compose up -d` starts everything. To stop everything: `docker compose --profile "*" stop`.

### Making it reachable

By default the site listens only on the server itself. `SITE_ADDRESS` in `.env` decides how it is
served (a name or an address, without `http://`):

| `SITE_ADDRESS` | Result | Also set |
|---|---|---|
| empty | plain HTTP on port 8480 | |
| a domain name | HTTPS with a free certificate, renewed by itself | `SITE_BIND=0.0.0.0`, `HTTP_PORT=80`, `HTTPS_PORT=443`, and point the name at the server |
| an IP address | HTTPS with Caddy's own certificate; browsers warn once | `SITE_BIND=0.0.0.0`; open `https://<address>:8443` |

- Do not set `SITE_BIND=0.0.0.0` with `SITE_ADDRESS` empty: passwords would cross the network
  unencrypted. Voice input also needs HTTPS.
- With ports other than 80 and 443, type `https://` and the port: the redirect from HTTP goes to 443.
- Apply changes with `docker compose --profile site up -d`.
- Limits count each visitor's address: 30 questions and 20 voice requests a minute, and 5 wrong
  passwords in 15 minutes. If you put another proxy or a tunnel in front of Caddy, every visitor will
  seem to have its address until Caddy is told to trust it (`trusted_proxies`).

### Updating

```bash
git pull
docker compose exec backup sh /backup.sh now
docker compose --profile site up -d --build            # add --profile speech if voice runs
docker compose exec api python -m app.importer         # if the question files or the sheet changed
```

### Backup and restore

The database holds the accounts, conversations, ratings and every edit made on the admin page. The
backup service saves it to `backups/` once a day and keeps the newest 14 (`BACKUP_KEEP`). The files
can be read only by the folder's owner. **They are on the same machine as the database: copy them
elsewhere too.**

```bash
docker compose exec backup sh /backup.sh now           # save one now

# restore, replacing what the database holds now
docker compose stop api
docker compose exec -T db pg_restore -U gyan -d gyan --clean --if-exists < backups/gyan-DATE-TIME.dump
docker compose start api
```

**Moving to another server:** copy the repository, `.env` and a backup file there, and download the
models. Start the database alone (`docker compose up -d db`), restore with the `pg_restore` line, then
start the site. No import is needed.

## Setup

Needs Docker, Python 3.12, Node 22.12 or newer and about 15 GB of disk for the packages and the search model (about
14 GB more for the answer model, and about 18 GB for [voice](#voice)). The search model is gated: see [Embedding models](#embedding-models)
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

It reads the two `.jsonl` files and the corrections typed into
[`data/hatha_references_to_fix.csv`](data/hatha_references_to_fix.csv), all in [`data/`](data/). This
is the website's own copy of the question data; the bot in [`app/`](../app/README.md) keeps its own.
Run it again after either
changes: only new and changed data is written and embedded, entries edited by an admin are left alone,
and nothing is deleted. Once an entry has been saved on the [admin page](#admin-page), later changes to
it in the files or the sheet are not applied.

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
nothing from other sites. The chat on screen stays until the tab is closed; past chats are under
History. With [voice](#voice) on, there is a microphone by the question box and a listen button on
each answer.

```bash
cd frontend
npm run dev      # development server with reload, http://127.0.0.1:5173; needs the API on 8100
npm run build    # after a change, for the API to serve
```

The page's wording and example questions are in `frontend/src/strings.js`.

## Accounts and history

Nobody has to sign in.

- **Guests** are created at their first question and remembered by a cookie for 30 days after their
  last visit (`SESSION_DAYS`). They can see and delete their own history.
- **Accounts** are an email address and a password of 8 characters or more. History follows the
  account to any device.
- **Guest chats at sign-in:** if the browser has guest questions, the page asks whether to add them to
  the account, both when signing in and when creating one. Nothing is chosen beforehand. Chats left
  with the guest show again after signing out.
- **Deleting** one chat or all of them removes them from history. The text is kept, linked to nobody.
- **Deleting the account** needs the password. It removes the email address and password, and unlinks
  the chats in the same way.

There is no mail server, so a forgotten password cannot be reset by email. An administrator sets a
new one:

```bash
cd backend && .venv/bin/python -m app.accounts set-password someone@example.org
```

Passwords are stored as argon2 hashes and session tokens as hashes. The cookies are `HttpOnly` and
`SameSite=Lax`, and `Secure` over HTTPS (`COOKIE_SECURE=true` forces it). Requests that change
something are refused if they come from another website. Five wrong passwords for an email from one
address block it for 15 minutes; this count is kept in the server's memory.

## Ratings

Every reply has a thumbs up and a thumbs down, including "nothing found", so someone can say an answer
was expected. A click saves the vote and offers an optional comment of up to 1000 characters. Changing
the vote clears the comment, and clicking the chosen thumb again removes both. Only the guest or
account that asked can rate an answer. Votes and comments stay with their messages when a chat is
deleted.

## Admin page

`/admin.html` (in English), for reviewing what went wrong and correcting the entries.

An admin is an ordinary account that has been promoted on the server. Create the account on the site
first, then:

```bash
cd backend
.venv/bin/python -m app.accounts make-admin someone@example.org     # remove-admin undoes it
```

Sign in on the chat page; the account window then links to the admin page. After updating from an
earlier version, run `.venv/bin/alembic upgrade head` and `npm run build` first.

- **Unanswered:** questions nothing was found for, each listed once with how often it was asked and
  the closest stored question. An entry can be added straight from one.
- **Down-voted:** answers with a thumbs down and any comment, with a button to edit the entry.
- **Mark as handled** hides a question. It returns if it is asked again without an answer, or if its
  vote or comment changes.
- **Entries:** search, filter (book, inactive, missing link), edit or add. Saving makes the search
  vectors again at once. Entries are not deleted: untick **Active**. A broken link is refused, as is
  activating an entry that still holds the old bot's apology.
- **Export:** the entries, or every question with its answer, score and rating (deleted chats
  included), as CSV or JSONL. CSV opens in Excel with Hindi intact; a cell that a spreadsheet would
  run as a formula starts with an added `'`. JSONL has the text exactly as stored.

Neither the page nor the exports show who asked a question. Edits are stored only in the database, so
back it up (or export the entries) before removing it.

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

## Voice

Questions can be spoken and answers read aloud, in English and Hindi. A separate service does this
(`speech/`), since its models need older packages than the website. All of them run here:

| Model | Does | Access |
|---|---|---|
| `bharatgenai/Shrutam-2` | Hindi speech to text | accept its terms on Hugging Face |
| `openai/whisper-large-v3-turbo` | English speech to text (Shrutam-2 has no English) | open |
| `bharatgenai/sooktam2` | text to speech, both languages | accept its terms on Hugging Face |
| `charactr/vocos-mel-24khz` | turns Sooktam's output into sound | open |

```bash
# once: download the models (about 11 GB) into HF_HOME, after "hf auth login"
export HF_HOME=/home/you/.cache/huggingface
hf=backend/.venv/bin/hf
$hf download bharatgenai/Shrutam-2 --revision a540ff0337501b86fd9becae5c087d906ec22dff
$hf download bharatgenai/sooktam2 --revision 6e5dd62f1672bea7911bdedda01c8aa6ac85b6cc --exclude '*.pt'
$hf download openai/whisper-large-v3-turbo --revision 41f01f3fe87f28c78e2fbf8b568835947dd65ed9
$hf download charactr/vocos-mel-24khz config.yaml pytorch_model.bin --revision 0feb3fdd929bcd6649e0e7c5a688cf7dd012ef21

# in .env: SPEECH_GPU to a GPU with 15 GB free, and SPEECH_URL=http://127.0.0.1:8300
docker compose build speech     # once, and after changing speech/ (about 7 GB)
docker compose up -d speech     # ready when http://127.0.0.1:8300/health answers
docker compose stop speech      # frees the GPU
```

Then restart the API. With `SPEECH_URL` empty the page has no voice buttons. These two settings are
for development; a [deployed site](#deploying) uses `SITE_SPEECH_URL`.

- **Speaking a question:** press the microphone, speak (60 seconds at most), press again. The words
  appear in the box to be checked before sending.
- **Listening:** the answer is read, then the Sanskrit verse, without the reference or links. Only the
  person who asked can have an answer read. Numbers are read as words.
- **Privacy:** no recording or generated speech is stored. The sound of an answer stays in the page
  until the chat leaves the screen.
- **HTTPS:** browsers allow the microphone only on HTTPS pages, or on `127.0.0.1`.
- **Speed:** it depends on how busy the GPU is. Measured on a GPU shared with other jobs: a short
  question is written down in 2 to 4 seconds, but an answer of 26 seconds took over 2 minutes to speak.
  For real use the service needs a GPU that is mostly free.
- **Mistakes:** names of poses can be misheard (शवासन has come out as शोधन), which is why the words
  are shown before sending.
- **The voice** is copied from the Hindi sample clip in Sooktam's repository, so English is spoken with
  that accent. To change it, replace the clip and its words in `speech/engines.py`.

The BharatGen models run code that comes with them, so each is fixed to a revision in
`speech/engines.py`. Read the new code before changing one. The service gets the models read-only,
without the Hugging Face token or the database, and downloads nothing.

## Chat API

`POST /api/chat`

| Field | |
|---|---|
| `question` | up to 1000 characters |
| `language` | `en` or `hi`: the language of the answer |
| `input_mode` | `typed` (default) or `voice` |
| `conversation_id` | from an earlier reply, to continue that chat; leave out to start one |

A chat can be continued only by the guest or account that started it; anyone else gets 404. The first
question without a cookie creates a guest and sets one.

The reply has `answer`, `answered`, `answer_source` (`model`, `stored` or `none`), `reference`
(book, verse, page, link), `sanskrit`, `sanskrit_romanised`, `suggestion` (a question to ask next),
`conversation_id` and `message_id`.

One address may ask 30 questions a minute (`QUESTIONS_PER_MINUTE`), then gets 429.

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

## Account and history API

| Request | |
|---|---|
| `GET /api/me` | who this browser is: `signed_in`, `email`, `guest_questions` |
| `POST /api/auth/register`, `POST /api/auth/login` | `email`, `password`, and `keep_guest_chats` (required when there are guest chats) |
| `POST /api/auth/logout` | sign out |
| `DELETE /api/account` | `password`; delete the account |
| `GET /api/conversations` | past chats, newest first |
| `GET /api/conversations/{id}` | one chat with its replies |
| `DELETE /api/conversations/{id}`, `DELETE /api/conversations` | delete one chat, or all |

## Rating API

| Request | |
|---|---|
| `PUT /api/messages/{message_id}/feedback` | `rating` (1 up, -1 down) and optional `comment`; replaces an earlier vote |
| `DELETE /api/messages/{message_id}/feedback` | remove the vote |

Anyone but the asker gets 404. An opened chat (`GET /api/conversations/{id}`) includes each
exchange's `feedback`.

## Admin API

All need a signed-in admin: 401 when signed out, 403 for other accounts.

| Request | |
|---|---|
| `GET /api/admin/unanswered`, `GET /api/admin/downvoted` | the two lists; `?handled=true` includes handled ones |
| `POST /api/admin/handled` | `message_id`, `handled` |
| `GET /api/admin/entries` | `search`, `book`, `show` (`all`, `inactive`, `missing_link`), `offset`; 50 a page |
| `GET`, `PUT /api/admin/entries/{id}`, `POST /api/admin/entries` | read, edit, add |
| `GET /api/admin/books` | the books |
| `GET /api/admin/export/{entries,conversations}.{csv,jsonl}` | downloads |

## Voice API

| Request | |
|---|---|
| `POST /api/speech/transcribe?language=hi` or `en` | the recording as the body, up to 5 MB; returns `text` |
| `POST /api/messages/{message_id}/speech` | the answer as a WAV file; only for who asked |

Each address may make 20 voice requests a minute. Without `SPEECH_URL` both give 404, and `/api/me`
reports `speech: false`.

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
| `user_sessions` | who is signed in: a hash of each token and when it expires |
| `sources` | the books |
| `qa_entries` | stored questions and answers with their references |
| `qa_embeddings` | one vector per entry, language and embedding model |
| `conversations` | chats |
| `messages` | each question with its answer, score, source, timing and when an admin handled it |
| `feedback` | thumbs up or down, with an optional comment |

Conversations are saved to improve the answers. **Deleting history does not erase the messages:** it
removes the link between them and the person, so they no longer appear to the user. The page says so
under the question box and before each deletion.

The tables are defined in `backend/app/models.py`. After changing them, add a migration with
`.venv/bin/alembic revision --autogenerate -m "what changed"` and review the file.

## Database

```bash
docker compose ps             # status
docker compose stop           # stop; data is kept
docker compose down -v        # remove it and ALL data
```
