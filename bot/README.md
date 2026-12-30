# The Telegram bot (Cloudflare Worker)

A webhook bot that answers with the **same engine as the published page**: it imports
`../demo/answer.js` and `../demo/data.js` rather than carrying its own copy, so it cannot
answer differently from the page or from the Python that `check_parity.py` measures. It runs
24/7 with no server to keep alive, because Cloudflare calls it when a message arrives.

**It is deployed**, on the owner's Cloudflare account, free plan:

    https://mlops-mena-bot.mlops-mena.workers.dev

The bot is `@mlopsmena_mo_bot`. Both secrets are set on the Worker, and Telegram is pointed at
`POST /telegram` with the matching secret (`getWebhookInfo` shows the URL, no pending updates
and no last error).

Live checks against that URL: `GET /` answers `MLOps MENA bot: webhook at POST /telegram`,
`POST /telegram` with no secret header or the wrong one answers 403, and with the right one
answers 200. A synthetic update pushed through the live URL reaches the Telegram API, which
answers HTTP 400 "chat not found" for the fake chat id it carries - 400 rather than 401, so the
bot token authenticates. What has not happened yet is a real message from a person: the first
one sent to the bot is the last mile, and the Worker answers it in the chat.

## What it needs

Two Worker secrets, set once from your machine — never in this repository, never in a file:

| secret | where it comes from |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather (`/newbot`) → the token it prints |
| `TELEGRAM_WEBHOOK_SECRET` | you choose it: any random string, e.g. `openssl rand -hex 24` |

The webhook secret is the `secret_token` you pass to `setWebhook`. Telegram echoes it in the
`X-Telegram-Bot-Api-Secret-Token` header on every call, and the Worker refuses any request
whose header does not match (403), so only Telegram can make it answer.

## Deploy, in five commands (already done once, for the record)

```bash
cd bot
npm install                     # wrangler, the only dependency
npx wrangler login              # opens the browser once
npx wrangler secret put TELEGRAM_BOT_TOKEN         # paste the BotFather token at the prompt
npx wrangler secret put TELEGRAM_WEBHOOK_SECRET    # paste a random string you generated
npx wrangler deploy             # prints https://<name>.<account>.workers.dev
```

Then point Telegram at it, once, with the same secret:

```bash
curl "https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/setWebhook" \
  -d "url=https://<name>.<account>.workers.dev/telegram" \
  -d "secret_token=$TELEGRAM_WEBHOOK_SECRET"
```

Check it is alive with `curl https://<name>.<account>.workers.dev/` (one line back), then send
the bot a message. `GET /` is public and carries nothing; `POST /telegram` is the only other
route.

The click-path for getting the account id and a deploy token is in
[`../docs/cloudflare-worker.md`](../docs/cloudflare-worker.md).

## What a reply looks like

The bot sends HTML, so every piece of corpus or model text is escaped. A generative answer is
three parts and nothing else:

    عدد الـroadmaps هو 7 بحسب نص الصفحة الرئيسية، وبحسب صفحة /roadmaps و Start Here فهو 8.

    المصدر: الأرقام · صفحة 4

    <blockquote expandable>Roadmaps | 7 | homepage text ("Seven roadmaps") | homepage text
    says 7 but lists 8 names
    Roadmaps | 8 | /roadmaps + Start Here</blockquote>

1. The answer, as it comes, with no label around it.
2. One source line: every passage the answer used, in the order it used them, each as section and
   page, in the language of the question ("المصدر: الأرقام · صفحة 4 · الملحق أ · صفحة 19" for Arabic,
   "Source: Statistics · page 3" for English). The section is the half of the corpus's bilingual
   heading that matches the language, without its number; an appendix passage is named by its own
   heading letter. The chunk ids stay in the log, out of the message.
3. The verbatim quote of each cited passage inside one `<blockquote expandable>`, a blank line
   between them, folded until it is tapped. A citation whose quote is not verbatim in the passage
   it names is dropped before rendering: a citation a reader cannot check is worse than none.

The branch is not named on a normal reply. It is named only when the extractive path had to
stand in, and then as the single sentence about the model being busy. A refusal is just the
refusal. Nothing in a reply ever contains a provider name, a status code or a response body.

A reply is kept under 3800 characters: if the quotes would push it over, the blockquote is
dropped and the answer and the full source line are sent on their own. The source line is never
dropped.

### Dates

A figure is dated only when the passage that carries it is dated. The prompt asks for the date
and for the older snapshot when one exists, and it forbids supplying a date the passages do not
carry. Two checks enforce that:

- `datedMarker` (in `worker.js`) pulls a date or snapshot marker out of the cited passage and
  repeats it on the extractive branch's source line, so the fallback is as dated as the passage is.
- `inventedDates` (in `generative.js`) reads every date-shaped string in the model's answer and
  rejects the ones the cited passage does not contain. A rejected answer gets one retry that
  names the invented dates; if the retry still dates a figure the passage leaves undated, the
  extractive answer stands in with the busy note.

- `inventedSources` (in `generative.js`) does the same for attributions: an appendix letter, a
  section number or a page number the answer names must appear in the cited passages. A missing
  date is visible to a reader; a made-up appendix is not, and it is worse.

So "54 students" answers without a date (the corpus never dates it), while the LinkedIn figure
answers as "as of 9 Dec 2026" because the row it cites carries that date. The YouTube subscriber
figure answers without a date: the passage the model quotes for it carries none, and the dated row
that does carry one (page 3) is not among the ten passages the bot's ranking returns for that
question.

## Which branch answers

The Worker can answer two ways, and which one is live is a setting, not a code change:

| Worker secret | what the bot does |
|---|---|
| `ANSWER_BRANCH=generative` (set now) | retrieves the passages, asks the model, checks that its quote is verbatim, and replies in the question's language with the section, page and chunk. If the provider fails, rate-limits, 404s, or the quote cannot be trusted, it answers from the extractive path instead and says so |
| absent | the extractive path only, exactly as the page does |

`LLM_API_KEY` holds the provider key; it is a Worker secret and is never in this repository.
`GROQ_API_KEY` is optional and holds the second provider's key, also a Worker secret. A reply
names the branch only when the extractive path stood in, and then in one sentence; which provider
answered is never in the reply, only in the Worker's log.

Two differences from the Python branch, both deliberate and both in `generative.js`: the Worker
asks for ten passages rather than five, because its index is the page's BM25 and the chunk that
holds the fact can sit as low as rank 9 for a colloquial question; and a quote that is not
verbatim gets one retry with the rejection explained, instead of dropping straight to the
extractive answer.

How it degrades, in order:

1. A 429 or a 5xx from the provider is retried twice with a short backoff (300 ms, then 600 ms)
   on the same model, then on the next model in the list.
2. If a second provider key is configured (`GROQ_API_KEY`, a free Groq key), that provider gets
   the same question, same prompt, before the model is given up on. Groq's model names change and
   a retired one answers 404, so `GROQ_MODELS` in `generative.js` is a chain of three names that
   the account the bot was tested with can actually call, checked against `GET /openai/v1/models`.
   The Groq answer goes through the same checks as the first provider's: verbatim quote, date
   guard, source guard, multi-source line.
3. Only then does the extractive path answer. The reply then ends with one short sentence in the
   language of the question - "الخدمة مشغولة دلوقتي، فالإجابة دي مقتبسة من الملف نفسه." or
   "The model is busy right now, so this answer is quoted straight from the file." - and nothing
   else. The provider name, the status code and the response body go to the Worker's log only,
   never into the reply.

## Test it without Telegram

```bash
node selfcheck.js
```

Imports the Worker the way Cloudflare does, compares its reply with the page's answer for all
20 evaluation questions, and checks that a webhook call without the secret — or with the wrong
one — is refused. `python eval/check_parity.py` runs this as part of the release gate.

## The alternative, if you have a server

`src/bot.py` is a long-polling bot for any host that can keep a process running: same answers,
same engine (it calls `answer.py`, the measured path), token read from a file at run time. Use
it when a webhook is inconvenient; it needs nothing from Cloudflare.
