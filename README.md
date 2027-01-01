# Gyan Samvaad

Questions and answers on the yoga texts, the Patañjali Yoga Sūtra and the Haṭha Yoga Pradīpikā,
in English and Hindi.

The repository has the website and the app, kept apart: each has its own code, server and database.
Both read the same question data.

| Folder | Holds |
|---|---|
| [`website/`](website/README.md) | **the website**: chat page, voice, accounts and history, ratings, admin page, chat API, database, data import, deployment |
| [`app/`](app/README.md) | **the app** for laptops and phones (Android, iPhone/iPad, Windows, macOS, Linux) and its own server with answers and voice; online at https://gyan-samvaad.tailae7d65.ts.net, with downloads for Android, Windows, macOS and Linux on the releases page; separate from the website |
| [`data/`](data/) | the questions and answers (`.jsonl`) and the sheet of reference corrections, used by the website and the app; first collected in [this sheet](https://docs.google.com/spreadsheets/d/1kFJMDwK9fW9aPVFwgA7DR97aR7m4u69lDuXgBVQAd2w/edit?usp=sharing) |

`docs/` holds local notes only and is not in git.

A change to `data/` reaches the website and the app server when their import is run again. Entries
edited on the website's admin page are kept in its database and are not written back to `data/`.

## Start here

- To run or work on the website, follow [`website/README.md`](website/README.md#deploying).
- To run the app server, follow [`app/README.md`](app/README.md).

The earlier WhatsApp bot, its web UI and the first model experiments are no longer in the
repository's files, only in its git history: the bot under `legacy/` up to the tag `app-v0.1.0`, and
the experiments in the original upload's `models/` and `data-files/`.
