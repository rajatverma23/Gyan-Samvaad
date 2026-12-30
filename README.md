# Gyan Samvaad

Questions and answers on the yoga texts, the Patañjali Yoga Sūtra and the Haṭha Yoga Pradīpikā,
in English and Hindi.

A new website is being built in `gyan-samvaad/`. The other folders hold the earlier WhatsApp bot,
web UI and backends.

## Folders

| Folder | Holds |
|---|---|
| [`gyan-samvaad/`](gyan-samvaad/README.md) | **the new website** (in progress): chat page, voice, accounts and history, ratings, admin page, chat API, database, data import |
| [`yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/`](yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/README.md) | the backend in use now, and the question data |
| [`yoga_whatsapp/krishisathi_whatsapp_bot-yogabot/`](yoga_whatsapp/krishisathi_whatsapp_bot-yogabot/README.md) | the WhatsApp bot |
| [`yoga-bot-web/`](yoga-bot-web/README.md) | the earlier web UI |
| `yoga_models/` (other folders) | older versions of the backend, kept for reference |
| `tools/` | export of broken references for correction by hand |
| `tests/` | tests for the fixes to the older code |
| `docs/` | the references to correct |

## Start here

- To work on the website, follow [`gyan-samvaad/README.md`](gyan-samvaad/README.md).
- To run the current bot, start the [backend](yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/README.md)
  first, then the [WhatsApp bot](yoga_whatsapp/krishisathi_whatsapp_bot-yogabot/README.md)
  or the [web UI](yoga-bot-web/README.md).

## Tests for the older code

```bash
python3 -m pytest tests
```

They need Python with `pytest`, `numpy` and `PyYAML`, and Node for the WhatsApp bot (run `npm install`
in its folder first). The Docker tests only read the files.
