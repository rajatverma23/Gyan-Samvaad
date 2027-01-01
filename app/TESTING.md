# Testing the Gyan Samvaad app

This guide is for anyone testing the app. It covers the automated tests and a test by hand on a real
device. The build and server setup are in the [README](README.md).

- [1. The automated tests](#1-the-automated-tests)
- [2. A server to test against](#2-a-server-to-test-against)
- [3. Putting the app on a device](#3-putting-the-app-on-a-device)
- [4. The checklist](#4-the-checklist)
- [5. Afterwards](#5-afterwards)
- [6. Reporting a problem](#6-reporting-a-problem)

## 1. The automated tests

Run these before a test by hand. A test by hand finds what they can't: a real microphone, a real
phone's keyboard and bars, installing, and the operating system's own prompts.

| What | Command (from `app/`) | What it checks |
|---|---|---|
| The server | `cd server && .venv/bin/pytest` | the API, accounts and tokens, answering, history, voice, with stand-ins for the models |
| The screens | `cd client && npm test` | every screen, with a stand-in server: the address screen, asking, voice, accounts, history, the back button, narrow screens |
| The Linux app, end to end | `cd client && build/linux.sh && e2e/linux.sh` | the real built app against a running app server, through WebDriver: a first start, questions in both languages, a recording, Listen, an account, history and the theme ([details](README.md#tests)) |
| Windows, macOS, iOS | GitHub Actions, workflow **app** | each build, and that the app starts and draws its first screen ([details](README.md#building-for-windows-macos-and-iphoneipad)) |

The website and the earlier bot have their own tests: see [website/README.md](../website/README.md) and
[legacy/](../legacy/).

## 2. A server to test against

The app needs an app server. **Usually, test against the public server,**
`https://gyan-samvaad.tailae7d65.ts.net`, with the normal app: the app offers that address on the
first start. Check that the server is up by opening `https://gyan-samvaad.tailae7d65.ts.net/api/health`
in a browser. It should show `{"status":"ok","service":"gyan-samvaad-app"}`. If it doesn't, see
[Running the public server](README.md#running-the-public-server). Then skip to
[section 3](#3-putting-the-app-on-a-device).

Test accounts on the public server are real accounts. Use an address you can recognise later (such
as `test-…@example.test`), and delete them afterwards (see [section 5](#5-afterwards)).

**To test against another server that has no `https://` address** (a development copy, say), use the
**test build**. It's marked "(test)" and shows a red TEST sign,
and it also accepts a plain `http://` address on a private network (10.x, 172.16–31.x, 192.168.x).
For now, only Android has a test build.

On the server machine, from `app/`:

1. **Start the database and voice** (see the README for the first setup):
   ```bash
   docker compose up -d
   docker compose --profile speech up -d speech     # voice; choose a free GPU with SPEECH_GPU in .env
   docker compose --profile llm up -d llm           # optional: model-written answers (LLM_GPU)
   ```
2. **Start the app server on the machine's network address**, not 127.0.0.1, so that other devices can
   reach it. Find the address with `hostname -I`.
   ```bash
   cd server && .venv/bin/uvicorn gyan_app.main:app --host <network address> --port 8110
   ```
3. **Check from the device.** In its browser, open `http://<network address>:8110/api/health`. It
   should show `{"status":"ok","service":"gyan-samvaad-app"}`. If the page doesn't load, the device
   can't reach the server: it must be on the same network (or VPN), and the network must allow port
   8110. The test can't go further until it does.

Only run the server on the network address while you test. Anyone on that network can reach it.

## 3. Putting the app on a device

The builds aren't signed by Apple or Microsoft, and the Android app isn't from the Play Store, so each
system warns once. That's expected: signing needs paid developer accounts.

| Device | File | How to install |
|---|---|---|
| Android 7 or newer | `gyan-samvaad-0.1.0-android.apk` from the [release](https://github.com/rajatverma23/Gyan-Samvaad/releases); or from `client/dist-android/`, where the test build `-lan-test.apk` is too | Copy it to the phone (USB, Drive, or a message to yourself) and open it. When Android says installs from this source aren't allowed, tap **Settings**, turn on **Allow from this source**, go back and tap **Install**. If Play Protect warns, tap **More details → Install anyway**. The test build installs beside the normal app. |
| Linux (x86-64) | `.deb` or `.AppImage`, from the release or `client/dist-linux/` | `sudo apt install ./Gyan\ Samvaad_0.1.0_amd64.deb`, or `chmod +x` the AppImage and run it. |
| Windows 10 or 11 (x64) | `-setup.exe` or `.msi`, from the release, or for a newer build the **windows-x64** artifact of the latest **app** workflow run | Run it. When SmartScreen says "Windows protected your PC", click **More info → Run anyway**. If the WebView2 runtime is missing, the installer downloads it. |
| macOS 11 or newer | `.dmg`, from the release or the **macos-universal** artifact | Open the dmg and drag the app to Applications. The first time, right-click the app and choose **Open**, then **Open** again. If macOS only offers to move it to the Bin, go to **System Settings → Privacy & Security** and click **Open Anyway**. |
| iPhone or iPad | `gyan-samvaad-ios-simulator.zip`, from the **ios-simulator** artifact | Real devices need an Apple Developer account. On a Mac with Xcode: unzip the file, start a simulator (`open -a Simulator`), and drag the `.app` onto it. |

To download an artifact, open the repository's **Actions** tab, choose the latest run of **app**, and
scroll to **Artifacts**. You must be signed in to GitHub. Artifacts are kept for 14 days; to make a new
one, run the workflow again (**Run workflow**).

## 4. The checklist

Tick each row on each device you test, and note anything different from what's expected.

| # | Do | Expected |
|---|---|---|
| 1 | Open the app for the first time | the address screen, with the public server filled in, and nothing hidden under the status bar or notch |
| 2 | Enter a wrong address (for example `https://example.com`), then the right one | "No Gyan Samvaad server answered at this address…"; then the chat screen |
| 3 | Ask in English: "What is yoga?" | an answer, with the verse and its reference |
| 4 | Switch to हि and ask: "योग क्या है?" | the answer in Hindi, with its reference |
| 5 | Tap the microphone | the system asks for the microphone once (with the app's reason on iOS and macOS); after you allow it, recording starts |
| 6 | Say a question and stop | your words appear as text and are asked |
| 7 | Tap **Listen** on an answer | the answer is read aloud, verse included |
| 8 | Deny the microphone (or turn it off in the system settings) and tap it again | "The microphone is not allowed…"; the rest of the app still works |
| 9 | Rate an answer up, then down with a comment | the rating shows as chosen |
| 10 | Open History, then press the phone's **Back** (or **Esc** on a computer) | the panel closes and the app stays open; Back again with nothing open leaves the app (Android) |
| 11 | Sign up with a new email, choosing to keep the guest chats | signed in; History shows the guest chats |
| 12 | Sign out, then sign in again | signed out shows a guest; after signing in, History is back |
| 13 | Tap a manuscript link in an answer | it opens in the device's browser, not inside the app |
| 14 | Tap the question box and type | the keyboard doesn't cover the box or the send button |
| 15 | Switch the system (or the app) to dark theme | the app turns dark, and everything stays readable |
| 16 | Rotate the phone, or make the window narrow (about 360 px) | the header stays on one row; nothing is cut off |
| 17 | Account → change the server, then cancel; then change it for real | cancel keeps everything; a change signs out and clears the screen |
| 18 | Turn off Wi-Fi (or stop the server) and ask a question | "The answer could not be fetched."; asking works again once it's back |
| 19 | Close the app fully and open it again | it remembers the server, the sign-in, the language, the theme and the chat |
| 20 | Account → delete the account | signed out; the account and its History are gone (the chats stay on the server with no link to the account) |

Rows 5–8 need voice on the server (the speech service running, `speech: true`). Without it the
microphone and Listen are hidden, which is also correct.

## 5. Afterwards

**After a test on the public server,** leave it running, and only remove the test data (step 3,
with `docker compose exec db psql -U gyan_app`).

**After a test on another server,** on that machine:

1. **Stop the app server** (Ctrl-C), and start it again on `--host 127.0.0.1` if it's needed.
2. **Stop the model servers** so the GPUs are free: `docker compose stop speech llm`.
3. **Remove the test data.** Accounts deleted in row 20 are gone already. For other test accounts and
   the guest chats from the test, run this in the database (`docker compose exec db psql -U gyan_app`),
   with the time the test started:
   ```sql
   DELETE FROM users WHERE email LIKE '%@example.test' OR email = '<test email>';
   DELETE FROM conversations WHERE user_id IS NULL AND created_at >= '<test start, e.g. 2027-01-05 14:00+05:30>';
   ```
   Deleting a conversation also deletes its messages and ratings.

## 6. Reporting a problem

For each problem, note:

- the device, and its system version (for example "Pixel 7, Android 15" or "Windows 11 24H2");
- the build file, and where it came from (for example "`-lan-test.apk` from `dist-android/`, built
  5 January", or the Actions run number);
- the checklist row, or the steps to make it happen again;
- what you expected, and what happened instead;
- a screenshot or screen recording, if it shows the problem.
