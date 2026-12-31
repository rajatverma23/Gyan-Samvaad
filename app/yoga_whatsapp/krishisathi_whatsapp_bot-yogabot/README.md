# krishisathi_whatsapp_bot

## Run

```bash
npm install
WEB_PASSWORD='choose a long password' npm start
```

## Who the bot answers

By default the bot answers everyone. To limit it, set `ALLOWED_SENDERS` to phone numbers with
country code, separated by commas or new lines (`+`, spaces and `@c.us` are optional). Others get
no reply. If it is set but empty, nobody is answered.

```bash
ALLOWED_SENDERS="$(cat allowed_senders.txt)" npm start   # one number per line; not in git
```

WhatsApp sometimes identifies a sender by an `...@lid` ID instead of a number. The log shows the
ID of each blocked message; add it to the list.

## Web page (port 3333)

`http://127.0.0.1:3333/whatsapp/` shows the WhatsApp login QR code and the bot's replies.

| Variable | Default | Meaning |
|---|---|---|
| `WEB_PASSWORD` | none | The browser asks for it, with any user name. Without it the page is off; the QR code still prints in the terminal. |
| `WEB_HOST` | `127.0.0.1` | Address to listen on. |

To open the page from another computer, use an SSH tunnel and then visit the address above:

```bash
ssh -L 3333:127.0.0.1:3333 <server>
```

Set `WEB_HOST=0.0.0.0` only if other machines must connect directly, or inside Docker, where a
published port cannot reach `127.0.0.1` (publish it as `-p 127.0.0.1:3333:3333`). The page uses
plain HTTP, so over a network the password travels unencrypted.
