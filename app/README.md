# Gyan Samvaad app

The app for laptops and phones (Android, iPhone/iPad, Windows, macOS, Linux) and its own server. It is
separate from the [website](../website/README.md): its own code, database, accounts and model
servers. It reads the same question files, in [`data/`](../data/).

| Folder | Holds |
|---|---|
| `server/` | the app server: API, database tables, import of `data/`, answering, voice |
| `speech/` | the app server's speech service: speech to text and text to speech |
| `client/` | the app: its screens (React) and its shell (Tauri 2), the Linux build and the tests |
| `compose.yaml` | the app server's database, answer model and speech service |

Being built, one step at a time: C1 server (done), C2 voice (done), C3 the app and a Linux build (done), C4 Android (done),
C5 Windows, macOS and iPhone/iPad (done), C6 deploying and releases.

To test the app by hand on a phone or computer, see [TESTING.md](TESTING.md).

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

## The app

One app for Android, iPhone/iPad, Windows, macOS and Linux, made with Tauri 2: the screens are React
(in `client/src/`), shown in the device's own web view, and they talk only to the app server. Its ID is
`io.github.rajatverma23.gyansamvaad`.

- **First start:** the app asks for the server's address and checks that an app server answers there.
  The address must be `https://`, except a server on the same device (`http://localhost` or
  `http://127.0.0.1`), for testing. It can be changed later under Account; another server means
  signing out and a cleared screen, because accounts and chats belong to one server.
- **On the device:** the server address, the guest and account tokens, the chat on screen, and the
  chosen language and theme are kept in the app's own storage, which no website or other app can read.
  Signing out, deleting the account, or the server forgetting a sign-in removes the account token.
- **The same as the website:** English and Hindi, light and dark theme, the answer with its verse and
  reference, history, ratings, guest chats moved to an account only when asked. Voice (the microphone
  and Listen) shows when the server has it (`speech: true`). Manuscript links open in the device's
  browser.
- **Only what it needs:** the app's content security policy lets it connect only to `https:` servers
  and to this device, and the only device feature it may ask for is opening an `https://` link in the
  browser. On Linux only the microphone is allowed, never the camera.

### Building for Linux

Everything runs in Docker as you; nothing is installed on the machine. The caches are in `~/.cache`
(`cargo`, `npm`, `gyan-app-target`, `gyan-app-home`).

```bash
cd client
npm ci                  # for the screen tests; the build does its own
build/linux.sh          # dist-linux/: a .deb (about 3 MB) and an AppImage (about 95 MB)
```

The first build downloads the Rust crates and takes some minutes; later ones are quicker. To install:
`sudo apt install ./dist-linux/*.deb`, or make the AppImage executable and run it. The .deb needs
WebKitGTK 4.1 and GStreamer (Debian 12, Ubuntu 22.04 or newer); `apt` fetches them.

For development: `npm run tauri dev`, in the build image or with Rust and the
[Tauri prerequisites](https://v2.tauri.app/start/prerequisites/) installed.

### Building for Android

Also in Docker, as you. The Android SDK and NDK are fetched once into `~/.cache/android-sdk` (about
3 GB; this accepts Google's Android SDK licence), Gradle's files go in `~/.cache/gradle`.

```bash
cd client
build/android.sh sdk     # once
build/android.sh key     # once: your release signing key, see below
build/android.sh build   # dist-android/
```

| File | What it is |
|---|---|
| `gyan-samvaad-0.1.0.apk` | the app, for installing on a phone (about 10 MB) |
| `gyan-samvaad-0.1.0.aab` | the same, in the form the Play Store takes (C6) |
| `gyan-samvaad-0.1.0-lan-test.apk` | the **test app**, see below |

Both APKs hold the code for 64-bit and 32-bit ARM phones, need Android 7 or newer, and ask for the
internet and the microphone only. Android asks the person before the microphone is first used. The
Android project is in `client/src-tauri/gen/android/` (made by `build/android.sh init`); its own changes
are the two permissions, the signing settings, the test app, the colour behind the system bars, and
`MainActivity` keeping the screens clear of the status bar, the navigation bar and the keyboard.
The back button closes an open panel before it leaves the app.

**The signing key.** `build/android.sh key` makes `~/.local/share/gyan-samvaad/android/release.jks`
and `keystore.properties` (its password), readable only by you and never in the repository. Every
update of the app must be signed with the same key, so **copy both files somewhere safe** (not this
server only). If the key is lost, phones must uninstall the app and install it again; once the app is
in the Play Store with Play App Signing, this key is only the upload key, and Google can replace it.
Without the key, release builds come out unsigned.

**The test app** (`-lan-test.apk`, named "Gyan Samvaad (test)", with a TEST mark on screen) also
accepts a plain `http://` address on a private network (10.x, 172.16–31.x, 192.168.x), for trying the
app before the server has an HTTPS address. It has its own app ID
(`io.github.rajatverma23.gyansamvaad.lantest`), so it installs beside the real app. The real app
refuses such addresses: its screens, its security policy and its Android settings all allow only
`https://` (and the device itself).

To install an APK: copy it to the phone, open it, and allow installing apps from that source when
Android asks. There is no emulator on this server, so the Android app is tried on a real phone.

To reach an app server on this machine from a phone on the same network, the server must listen on
the machine's network address for the time of the test (`--host` that address instead of
`127.0.0.1`), and then be put back. [TESTING.md](TESTING.md) has the steps.

### Building for Windows, macOS and iPhone/iPad

These need their own systems, so GitHub Actions builds them: the workflow
[`.github/workflows/app.yml`](../.github/workflows/app.yml), named **app**. It runs on every push to
`app` or `main` that changes `client/`, and by hand (Actions → app → Run workflow). First the screen
tests run; then each build, and a check that the built app starts and draws its first screen, with a
screenshot.

| Job | Builds | Start check |
|---|---|---|
| Windows | `Gyan Samvaad_0.1.0_x64_en-US.msi` and `…_x64-setup.exe` (x64) | installs the setup silently and runs it |
| macOS | `Gyan Samvaad_0.1.0_universal.dmg`, one app for Apple Silicon and Intel, macOS 11 or newer | opens the app |
| iOS | the app for the iPhone simulator, iOS 15 or newer | installs and opens it in a simulator |

The files and screenshots are the run's artifacts (at the bottom of the run's page), kept for 14 days.

**Unsigned for now.** No Apple or Windows signing account is used, so:
- Windows shows SmartScreen once ("More info → Run anyway").
- macOS needs right-click → Open the first time. The app is signed ad hoc, which Apple Silicon needs
  to run it at all.
- iOS runs only in the simulator; a real iPhone or iPad needs an Apple Developer account.

Releases with signing are C6. The iOS Xcode project (`src-tauri/gen/apple`) is made fresh by each run
(`tauri ios init`), because it can only be made on a Mac. The app's own iOS and macOS settings are in
`src-tauri/Info.ios.plist` and `src-tauri/Info.plist` (the sentence shown when asking for the
microphone); Tauri adds them to the app. On Windows and macOS the system's web view asks for the
microphone itself.

### The icon

`client/icon.svg`: ज्ञ on a saffron circle. To change it, replace that file (square, 1024 × 1024) and run
`build/linux.sh icons`, which makes every size for every platform in `client/src-tauri/icons/`.

## Tests

```bash
cd server && .venv/bin/pytest                   # the server
cd client && npm test                           # the screens
cd client && build/linux.sh && e2e/linux.sh     # the real Linux app, end to end
```

Windows, macOS and iOS are tested by the workflow above. For testing by hand, see
[TESTING.md](TESTING.md).

The server tests use the database `gyan_app_test`, not `gyan_app`, with stand-ins for the models.
The screen tests use a stand-in server.

The end-to-end test runs the built app in the build image, on a screen without a monitor, driven
through WebDriver. It needs the app server running on port 8110 (or `SERVER=...`), with voice for the
voice steps. It starts the app as if for the first time, enters the address, asks in English and
Hindi, plays an answer, records with WebKit's made-up microphone (a tone, so the words come back as
"beep"), rates, creates an account that keeps the guest chats, opens history, switches theme and
window size, and signs out. Screenshots go to `client/e2e/shots/`. It creates an account
`e2e-…@example.test` each time; remove those afterwards.

## Where the code came from

The answering, import, history and voice code, the speech service, and the app's screens started as a copy of the website's, and now changes on its own:
a fix in one product does not reach the other.
