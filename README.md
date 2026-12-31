# Gyan Samvaad

Questions and answers on the yoga texts, the Patañjali Yoga Sūtra and the Haṭha Yoga Pradīpikā,
in English and Hindi.

The repository has two parts, which share one set of question data.

| Folder | Holds |
|---|---|
| [`website/`](website/README.md) | **the website**: chat page, voice, accounts and history, ratings, admin page, chat API, database, data import, deployment |
| [`app/`](app/README.md) | the bot-based code: the WhatsApp bot, the earlier web UI, the backends they use, and their tests |
| [`data/`](data/) | the questions and answers (`.jsonl`) and the sheet of reference corrections, used by both |

`docs/` holds local notes only and is not in git.

A change to `data/` reaches the bot when it restarts, and the website when its import is run again
(see [Import](website/README.md#import)). Entries edited on the website's admin page are kept in its
database and are not written back to `data/`.

## Start here

- To run or work on the website, follow [`website/README.md`](website/README.md#deploying).
- To run the WhatsApp bot or the earlier web UI, follow [`app/README.md`](app/README.md).
