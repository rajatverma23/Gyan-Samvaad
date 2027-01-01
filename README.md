# Gyan Samvaad

Questions and answers on the yoga texts, the Patañjali Yoga Sūtra and the Haṭha Yoga Pradīpikā,
in English and Hindi.

The repository has the website, the app, and the earlier bot code, kept apart. All three read the
same question data.

| Folder | Holds |
|---|---|
| [`website/`](website/README.md) | **the website**: chat page, voice, accounts and history, ratings, admin page, chat API, database, data import, deployment |
| [`app/`](app/README.md) | **the app** for laptops and phones (Android, iPhone/iPad, Windows, macOS, Linux) and its own server with answers and voice; online at https://gyan-samvaad.tailae7d65.ts.net, with downloads for Android, Windows, macOS and Linux on the releases page; separate from the website |
| [`legacy/`](legacy/README.md) | the earlier bot code, kept as an archive: the WhatsApp bot, the earlier web UI, the backends they use, and their tests |
| [`data/`](data/) | the questions and answers (`.jsonl`) and the sheet of reference corrections, used by the website, the app and the earlier bot |

`docs/` holds local notes only and is not in git.

A change to `data/` reaches the bot when it restarts, and the website and the app server when their
import is run again. Entries edited on the website's admin page are kept in its
database and are not written back to `data/`.

## Start here

- To run or work on the website, follow [`website/README.md`](website/README.md#deploying).
- To run the app server, follow [`app/README.md`](app/README.md).
- To run the earlier WhatsApp bot or web UI, follow [`legacy/README.md`](legacy/README.md).
