# Gyan Samvaad bot

The WhatsApp bot, the earlier web UI and the backend they ask. The [website](../website/README.md)
is separate and does not need anything here.

| Folder | Holds |
|---|---|
| [`yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/`](yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/README.md) | the backend in use now, and the bot's copy of the question data |
| [`yoga_whatsapp/krishisathi_whatsapp_bot-yogabot/`](yoga_whatsapp/krishisathi_whatsapp_bot-yogabot/README.md) | the WhatsApp bot |
| [`yoga-bot-web/`](yoga-bot-web/README.md) | the earlier web UI |
| `yoga_models/` (other folders) | older versions of the backend, kept for reference |
| `tools/` | export of broken references for correction by hand |
| `tests/` | tests for the fixes to this code |

## Run

Start the [backend](yoga_models/yoga_rag_app_no_mongo_ii_eng_hin_latest/README.md) first, then the
[WhatsApp bot](yoga_whatsapp/krishisathi_whatsapp_bot-yogabot/README.md) or the
[web UI](yoga-bot-web/README.md).

## Broken references

```bash
python3 app/tools/export_bad_references.py
```

lists the Haṭha Yoga entries with broken references in `tools/hatha_references_to_fix.csv`, keeping
anything already typed into it. The website keeps its own sheet in `website/data/`; copy corrections
there too if the website should use them.

## Tests

From the repository root:

```bash
python3 -m pytest app/tests
```

They need Python with `pytest`, `numpy` and `PyYAML`, and Node for the WhatsApp bot (run `npm install`
in its folder first). The Docker tests only read the files.
