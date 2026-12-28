# krishisathi_whatsapp_bot

## Run

```bash
npm install
WEB_PASSWORD='choose a long password' npm start
```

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
