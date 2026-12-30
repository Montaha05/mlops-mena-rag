# The Telegram bot

The README is the summary. This file is the detail behind it.

There is a bot, and it is the same engine again: a Cloudflare Worker that imports
`demo/answer.js` and `demo/data.js`, so a message gets the page's answer, the page's citation,
the page's refusal and the page's damaged-line note. It runs 24/7 with no server, because
Telegram calls it when a message arrives; the demo site is still the primary artefact.

- `bot/` — the Worker (`worker.js`), its config (`wrangler.toml`), and `selfcheck.js`, which
  proves its reply equals the page's for all 20 questions and that a call without Telegram's
  secret header is refused.
- `python eval/check_parity.py` covers the bot too: the gate fails if the bot's answers drift
  from the page's.
- Its secrets are Worker secrets, never in the repository: `TELEGRAM_BOT_TOKEN` and
  `TELEGRAM_WEBHOOK_SECRET` for every reply, plus `LLM_API_KEY` (and optionally `GROQ_API_KEY`)
  only for the generative branch. The webhook checks the secret header on every request, so only
  Telegram can make the bot answer. The full table is under *Environment variables and secrets*.
- `/start`, `/help` and `/about` answer in Arabic and English; the command list is set on the bot
  itself, so Telegram shows it in the chat menu.
- Deploy in five commands — see [`bot/README.md`](../bot/README.md); the click-path for the
  Cloudflare account, account id and deploy token is in
  [`docs/cloudflare-worker.md`](cloudflare-worker.md).
- `src/bot.py` is the alternative for anyone with a server: long polling, same answers, same
  engine (it calls `answer.py`).

**The bot is live**: <https://mlops-mena-bot.mlops-mena.workers.dev>, Telegram handle
`@mlopsmena_mo_bot`. Both secrets are set on the Worker, the webhook is registered with the
matching secret, and the live URL answers its health line, refuses any request without that
secret (403) and answers 200 with it. A synthetic update pushed through the live URL reached
the Telegram API, which rejected only the fake chat id it carried, so the chain from an update
to a reply is wired. The first real message sent to the bot is what closes it, and the bot
answers that in the chat.

---
