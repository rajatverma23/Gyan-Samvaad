# Privacy: the Gyan Samvaad app

This note is about the app and its public server, `https://gyan-samvaad.tailae7d65.ts.net`. The
website is a separate service.

## What the server keeps

- **Your questions and the answers,** with the language, whether the question was typed or spoken,
  and the time. They are kept to improve the answers.
- **Your ratings of answers,** and any comment you add to one.
- **If you make an account:** your email address and a hash of your password (Argon2). The password
  itself is never stored.
- **Sign-in tokens,** stored only as hashes. They end 30 days after their last use, or when you sign
  out.
- **The server's logs** record each request's internet address and time, for running the server. They
  are not linked to your account.

## What the server does not keep

- **Voice recordings.** A recording is turned into text, and then dropped. The text is kept as a
  question.
- **Read-aloud answers.** The audio is made when you ask for it, and not stored.
- Anything else from your device. The app asks only for the internet and the microphone.

## On your device

The app keeps the server's address, its sign-in tokens, the chat on screen, and the language and
theme you chose, in its own storage. No website or other app can read them.

## Where it is, and who sees it

The server is one machine in India. The answers are written by models that run on that machine, so
your questions aren't sent to any other company. The connection is encrypted (HTTPS); Tailscale
carries it to the machine, but can't read it. Only the people who run the server can see what it
keeps. Nothing is sold or shared.

## Deleting

In the app: **Account → Delete account.** Your email address and password are removed at once, and
you're signed out everywhere. Your chats are kept, with no link to you, to improve the answers.
Without an account, your chats are linked only to this device's guest token, which ends 30 days after
its last use.

## Questions

Open an issue at https://github.com/rajatverma23/Gyan-Samvaad/issues.
