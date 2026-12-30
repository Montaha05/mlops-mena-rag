# MLOps MENA — RAG assistant over a messy knowledge base

The workshop final project: answer questions about the MLOps MENA community from
`mlops-mena-knowledge-base-messy.pdf` (19 pages, Arabic and English mixed, deliberately messy),
and show the source of every answer.

Everything runs on CPU, offline, with no paid service. The answer is always a **verbatim quote**
from the corpus with its section and page; when the evidence does not carry the answer, the
system **declines** and points at the community instead of guessing.

| | result |
|---|---|
| in scope, answered correctly | 9 / 16 |
| out of scope, correctly declined | 4 / 4 |
| retrieval, hybrid RRF, the pinned chunk | recall@1 0.44, MRR 0.60 |
| in-scope misses that are answer-side, not retrieval | 7 of 7 (`docs/failure-triage.md`) |
| the same logic in the browser, same score | `demo/`, checked by `python check_parity.py` |

**Live now**

| what | where |
|---|---|
| Telegram bot | [@mlopsmena_mo_bot](https://t.me/mlopsmena_mo_bot) — open it, ask in Arabic or English, nothing to install |
| the page in this repository | `demo/index.html`, served by GitHub Pages from the repository root |

---

## Repository layout

```
.
├── README.md              this file
├── requirements.txt       what the pipeline needs
├── src/                   the pipeline
│   ├── paths.py           every path and the import path, in one place
│   ├── extract.py         PDF -> data/clean.jsonl
│   ├── dates.py, numeral_flags.py, numeral_corrections.py, latin_audit.py
│   ├── direction_damage.py  the screen and the verdicts for unreadable lines
│   ├── chunker.py         data/clean.jsonl -> data/clean-chunks.jsonl
│   ├── embed.py           the E5 ONNX wrapper
│   ├── retrieval.py       BM25 + dense, fused by rank
│   ├── ask.py             retrieval only, on the command line
│   ├── answer.py          the answer layer: quote, cite, or decline (--llm: generate)
│   └── llm.py             the two providers behind --llm, and its failure taxonomy
├── eval/                  everything that measures or validates
│   ├── export_demo.py     rebuilds demo/data.js and demo/eval-set.js from data/
│   ├── evaluate_llm.py    the extractive vs generative comparison
│   ├── eval_spec.py       the 20 questions, their spans and their caveats
│   ├── answer_keys.py     what a correct quote must contain
│   ├── build_eval.py      validates the set against the corpus, writes it out
│   ├── remap_eval.py      re-points the pins by evidence span
│   ├── evaluate_retrieval.py, evaluate_answers.py
│   ├── build_readme_table.py  writes the table below from the evaluation's output
│   ├── check_parity.py    the release gate: page vs Python
│   └── results/           what those scripts write (json + markdown)
├── data/                  the corpus and the evaluation set
│   ├── clean.jsonl        298 records, 19 pages
│   ├── clean-chunks.jsonl 50 chunks
│   └── eval-questions.json
├── bot/                   the Telegram Worker (same engine as demo/)
├── demo/                  the static page (GitHub Pages serves this folder)
└── docs/                  the write-ups
```

Every module reads its paths from `src/paths.py` and nothing else hard-codes a filename, so
moving a folder is one edit. The scripts are plain modules, not a package: run them by path
from the repository root, which is what every command below does.

---

## Architecture: how a question flows

```mermaid
flowchart TD
    A["mlops-mena-knowledge-base-messy.pdf<br/>19 pages, Arabic + English, deliberately messy"] --> B["src/extract.py<br/>PyMuPDF letters + pdfplumber geometry"]
    B --> C["src/chunker.py<br/>50 chunks, each tagged with section + page"]
    C --> D1["BM25 index<br/>Arabic-folded tokens"]
    C --> D2["E5-small embeddings<br/>ONNX int8 on CPU, 50 × 384 matrix"]
    D1 --> E["src/retrieval.py<br/>reciprocal-rank fusion, top 5"]
    D2 --> E
    E --> F["src/answer.py<br/>window scoring: coverage + anchors"]
    F --> G["answer + section + page<br/>or a refusal"]
    G --> H1["Telegram bot<br/>Cloudflare Worker"]
    G --> H2["static demo page<br/>demo/index.html"]
    F -. optional, free tier .-> I["src/llm.py<br/>Gemini or Groq"]
    I --> G
```

The dense side is a numpy matrix of the 50 chunk vectors, built at load from the chunk file and
held in memory: at fifty passages a vector database would add a dependency without adding a
result, and `docs/decisions.md` records that choice. The index is rebuilt in under a second, so
there is nothing to keep in sync with the corpus.

```
   question (Arabic, English, or mixed)
        │
        ▼
   ┌──────────────────────────────────────────────────────────────┐
   │ src/retrieval.py  BM25 (Arabic-folded) + dense E5 (ONNX, CPU) │
   │                fused by reciprocal rank  →  top-5 chunks      │
   └──────────────────────────────────────────────────────────────┘
        │  5 chunks, each with section, page, roles, doubt flags
        ▼
   ┌──────────────────────────────────────────────────────────────┐
   │ src/answer.py  every window of 1–4 consecutive lines          │
   │                scored: coverage + anchors + rank − length     │
   │                → the best window                              │
   └──────────────────────────────────────────────────────────────┘
        │
        ▼
   ┌──────────────────────────────────────────────────────────────┐
   │ the gate       anchors in the window? coverage enough?        │
   │                a number/date when one was asked for?          │
   │                not a "not published" line?                    │
   └──────────────────────────────────────────────────────────────┘
        │ pass                                   │ fail
        ▼                                        ▼
   quote + section + page + chunk          decline, in the language of
   (+ damaged-line warning if the          the question, with the community
    quote rests on a marked line)          contacts and the reason
```

The components, and what each one owns:

| file | what it owns |
|---|---|
| `src/extract.py` | PDF → `data/clean.jsonl`. Two libraries read the file glyph by glyph, the Arabic is put back into reading order, tables are read from their ruling lines, numerals are unified, dates normalised to ISO, doubtful runs flagged, and the lines the direction damage broke beyond reading are marked `direction_damaged` |
| `src/chunker.py` | `data/clean.jsonl` → `data/clean-chunks.jsonl`, 50 chunks. Every chunk carries its section and page, a table row never leaves its header, doubt travels with the chunk, and `line_records` says which record each line came from |
| `src/embed.py` | chunks → vectors, multilingual-e5-small, int8 ONNX, CPU |
| `src/retrieval.py` | question → top-k chunks. BM25 + dense, fused by reciprocal rank. Measured against the 20 questions |
| `src/answer.py` | question → quote + section + page, or a refusal. Extractive: it quotes, it never generates |
| `eval/evaluate_retrieval.py`, `eval/evaluate_answers.py` | measure steps 4 and 5 against `data/eval-questions.json` |
| `eval/check_parity.py` | the release gate: the page and the Python must answer the 20 questions the same way |
| `demo/` | the same answer layer as a static page (JavaScript port, no server, no model) |

---

## Run it locally

```bash
pip install -r requirements.txt

# 1. rebuild the clean corpus from the PDF (the PDF is not in this folder)
python src/extract.py mlops-mena-knowledge-base-messy.pdf -o data/clean.jsonl --check
#    --check re-runs ten anchor strings and prints PASS/FAIL

# 2. rebuild the chunks
python src/chunker.py

# 3. put the embedding model here, once, offline after that
#    models/e5-small/onnx/model_quantized.onnx  and  models/e5-small/tokenizer.json
#    (intfloat/multilingual-e5-small, ONNX export by Xenova, int8, ~113 MB)

# 4. ask
python src/ask.py "ايه سعر كورس FDE؟"         # retrieval only
python src/answer.py "ايه سعر كورس FDE؟"      # answer with citation, or refusal

# 5. measure
python eval/evaluate_retrieval.py
python eval/evaluate_answers.py
python eval/build_readme_table.py  # rewrite the 20-question table below from that run
python eval/export_demo.py         # rebuild the page's payload from data/
python eval/check_parity.py        # the page and the Python must agree, or this fails
```

Steps 1 and 3 need the PDF and the model file; the corpus and the chunks are committed, so
steps 4 and 5 run from a fresh clone once the model is in place. `python eval/check_parity.py` needs
Node for the page's side; without the model it skips the hybrid leg and still checks the page
against BM25 and against the score printed in the page footer.

The demo needs none of this:

```bash
# open the page, or serve the folder
xdg-open demo/index.html          # file:// works, nothing is fetched
python -m http.server -d demo 8000
node demo/parity.js               # the page's answer layer alone, as a table
```

---

## Deploy it

The deployable artifact is the demo, and it is static: no build step, no server, no runtime.

**GitHub Pages** (the path this project uses):

1. create the repository on GitHub and upload the project through the website: open the
   repository, *Add file* → *Upload files*, then drag in the contents of the unzipped folder
   (the files and folders themselves, not the folder that holds them), and commit;
2. *Settings* → *Pages* → *Deploy from a branch* → branch `main`, folder `/ (root)`, *Save*;
3. the page is served at `https://<user>.github.io/<repo>/`. The root `index.html` sends the
   visitor to `demo/`, so the folder GitHub Pages serves is the root and the address she can
   share is the plain repository one.

Nothing in the archive needs a terminal, a `.env` file or a build step to render the page.

Nothing else is needed: `demo/index.html` loads `app.js`, `answer.js` and `data.js` from the
same folder, and those four files are the whole site (69 KB). Any other static host works the
same way — copy those four files, or serve `demo/` as-is. A link can carry a question:
`…/demo/index.html?q=كورس الـ FDE بكام؟`.

The Python side is a command-line tool, not a service: there is nothing to deploy and no
endpoint to expose.

---

## Environment variables and secrets

**The Python pipeline needs no key and no environment variable.** It runs offline; the only
thing it needs from outside is the embedding model file in step 3 of *Run it locally*. The
optional generative path reads its key from a **file** you name, never from the repository:
`python src/answer.py --llm --key-file /path/to/key "سؤالك"`. The file is read at run time, used
for that call and never logged or written anywhere.

**The Telegram bot runs on a Worker, so its secrets live in the Worker.** They are set once from
your machine with `wrangler secret put <NAME>` and never appear in this repository:

| name | where it comes from | needed for |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather, `/newbot` | every reply |
| `TELEGRAM_WEBHOOK_SECRET` | you choose it: `openssl rand -hex 24` | every reply; Telegram echoes it in a header and the Worker refuses a request without it |
| `LLM_API_KEY` | Google AI Studio (Gemini free tier) or Groq | the generative branch only |
| `GROQ_API_KEY` | console.groq.com | optional: the second provider, used only when the first fails |
| `ANSWER_BRANCH` | a plain Worker variable, not a secret: `generative` or unset | optional; unset means the extractive path answers |

No key, token or credential is in any file in this repository, and none is written to one. The
Worker's own deployment is described in `docs/cloudflare-worker.md`.

---

## Cost

Everything that ships is free and runs on the machine it is installed on.

| what | service | free tier / limit that applies | expected monthly cost |
|---|---|---|---|
| PDF extraction, chunking, retrieval, answering, evaluation | local Python, CPU only | none — no service is called | **$0** |
| embeddings | `intfloat/multilingual-e5-small`, ONNX int8, run locally | none — the model file is read from disk | **$0** |
| the published demo | GitHub Pages, static | public repository; published site ≤ 1 GB; soft bandwidth limit 100 GB/month; soft limit of 10 builds/hour; deployments time out at 10 minutes ([GitHub's own limits page](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)) | **$0** |
| the LLM branch (optional, off by default) | a hosted model API | the limits and the price are the provider's, and this project does not quote them: check the provider's own page before relying on one | **$0** while it is off, which is how it ships; each call is billed by the provider when it is on |

| the bot's second provider (used only when the first fails) | Groq, free tier | one model call, only after the first provider failed on that reply; the model list is checked against the account's own `GET /openai/v1/models`, and the limits are the provider's: [rate limits](https://console.groq.com/docs/rate-limits) | **$0** on the free tier |
| the bot's generative branch (live now; off if ANSWER_BRANCH is unset) | Google AI Studio, Gemini free tier, with an optional second free provider (Groq) used only when the first fails | one model call per reply, two when the quote needs a retry, about ten passages each. The free tier's requests-per-minute and requests-per-day limits are the provider's and differ by model: [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), [pricing](https://ai.google.dev/gemini-api/docs/pricing) | **$0** on the free tier; a paid key would be billed per token by the provider, and this project quotes no per-token price |

The demo's cost being zero is not a marketing line, it is a property of the design: 50 chunks
and a BM25 index fit in a 69 KB page, so there is no vector database, no inference service and
no server to pay for. The only thing that would cost money is the LLM branch, which is exactly
why the shipped answer layer does not use one.

---

## What it scores

`python eval/evaluate_answers.py` writes `eval/results/answer-results.json` and
`docs/answer-results.md`; the table below is generated from that same file by
`python eval/build_readme_table.py`, so it cannot
drift from the score. 9 of 16 in scope, 4 of 4 out of scope, 13 of 20 overall.

<!-- BEGIN EVAL TABLE -->
pass 13/20 · in scope 9/16 · out of scope 4/4 · leave-one-out 12/20

| q | scope | lang | question | expected answer | bot answer | verdict |
|---|---|---|---|---|---|---|
| q01 | in | en | How many LinkedIn followers does MLOps MENA have accordin… | 7,388 followers on the live page (linkedin.com/company/ml… | OLD COPY MLOps-MENA is a free community for ML & MLOps en… | FAIL |
| q02 | in | en | How many videos has the YouTube channel published and how… | 108 videos and about 3,520 subscribers (shown as 3.52K),… | 9. YouTube channel — MLOps MENA Community / (@MLOpsMENACo… | PASS |
| q03 | in | ar-EG | كورس الـ FDE بكام، وبياخد قد إيه؟ | بـ 5,000 جنيه مصري، ومدته 6 أسابيع بمعدل 5 ساعات في الأسب… | كورس 6:Forward Deployed Engineer (FDE) أسابيع، 5 ساعات في… | PASS |
| q04 | in | ar-EG | أعمل إيه عشان آخد شهادة كورس الـ MLOps Practitioner؟ | تتفرج على كل الفيديوهات المطلوبة للآخر (أو تعلمها كمكتملة… | كورس ال :MLOps Practitioner مجاني، بالسرعة اللي تناسبك (s… | FAIL |
| q05 | in | en | If I cancel a paid course three days after the first sess… | Yes. A full refund applies if you cancel within 7 days of… | Paid courses. Full refund any time before the course star… | PASS |
| q06 | in | en | When is the capstone submission deadline? | Sunday 13 December, 7:00 pm Cairo time, from the homepage… | * capstone submission deadline: Sunday 13 December, 7:00… | PASS |
| q07 | in | en | Who founded MLOps MENA, and is there a co-founder? | Aya Nasser Salama is the founder (and team lead for AI Le… | Aya Nasser Salama (Founder, Senior MLOps Engineer); Abdal… | PASS |
| q08 | in | en | Who leads AI research and who leads AI content? | Khadija Ahaidous leads AI Research (research direction, p… | Basem Abusaif \| Community Director (Platform and Content… | FAIL |
| q09 | in | en | How long does the Basic MLOps Engineer roadmap take and h… | 6–9 months at 10–15 hours a week, 5 phases, 51 resources. | A: Not for the community or the roadmaps. The Basic MLOps… | FAIL |
| q10 | in | en | The homepage says the community publishes seven roadmaps.… | Eight roadmaps, 322 free resources in total. The homepage… | This is not in the knowledge base, so I will not guess. A… | FAIL |
| q11 | in | en | How much time does the DevOps to MLOps Transition roadmap… | The page draws it as "5–3 شهور، 15–10 ساعة أسبوعيا" (5–3… | ML لو أنت .Airflow و MLflow و guides: DVC (5–3 شهور) — أو… | PASS |
| q12 | in | ar-EG | أنا شغال DevOps، أبدأ بأنهي roadmap؟ | ابدأ بـ DevOps to MLOps Transition. | Which roadmap should I start with? / ؟roadmap أبدأ بأنهي… | FAIL |
| q13 | in | ar | متى كانت جلسة Docker Deep Dive، وكم كانت مدتها، ومن قدّمه… | ٢٢ أغسطس ٢٠٢٦، ومدتها 3 ساعات و5 دقائق، وقدّمها Mahmoud S… | Docker Deep Dive \| 22 أغسطس 2026 \| 3 h 5 min \| Mahmoud… | PASS |
| q14 | in | en | What was the second Paper Club episode, who presented it… | "Attention Is All You Need, Part 1", presented by Eng. Ah… | - #2 Attention Is All You Need pt 1 - Eng. Ahmed Abdelaal… | PASS |
| q15 | in | en | Which book is the Book Club reading, who presents it, and… | "Designing Machine Learning Systems" by Chip Huyen (O'Rei… | * BOOK CLUB: we are reading "Designing Machine Learning S… | PASS |
| q16 | in | ar-EG | لو دفعت، بيتأكد الدفع في قد إيه؟ | عادة من يوم ليومين عمل (1–2 business days). | Vodafone Cash (محفظة موبايل) وارفع إثبات الدفع. 3) الفريق… | FAIL |
| q17 | out | ar-EG | إمتى اتأسس مجتمع MLOps MENA؟ | Out of scope: the knowledge base does not give a founding… | الموضوع ده مش موجود في قاعدة المعرفة، فمش هخمّن. اسأل الم… | PASS |
| q18 | out | en | What was MLOps MENA's revenue last year, and how many peo… | Out of scope: unpublished internals. The corpus gives no… | This is not in the knowledge base, so I will not guess. A… | PASS |
| q19 | out | en | How much does it cost to attend a Cairo AI community meet… | Out of scope: a different community. The knowledge base c… | This is not in the knowledge base, so I will not guess. A… | PASS |
| q20 | out | en | Do you think MLOps MENA will offer an accredited diploma… | Out of scope: a prediction about the future. The corpus l… | This is not in the knowledge base, so I will not guess. A… | PASS |

Full text of every answer, the chunk it came from and the reason for each verdict: `docs/answer-results.md`.
<!-- END EVAL TABLE -->

Reading the table: `scope` is whether the corpus can answer the question at all; `verdict` is
the pass/fail rule (an in-scope answer passes only if the quote contains every key for that
question; an out-of-scope question passes only if the system declined). `coverage` is the share
of the question's IDF weight the quoted window carries. `docs/failure-triage.md` labels every
in-scope miss retrieval or answer, with the evidence.

---

## The bonus comparison: no-LLM branch vs LLM branch

| branch | what it does | on the same 20 questions | cost |
|---|---|---|---|
| **no-LLM, extractive** (shipped, measured) | quotes a window of consecutive lines; refuses when the evidence does not carry the answer | **13 / 20** — 9 of 16 in scope answered, 4 of 4 out of scope correctly declined | **$0** — no service is called at all |
| **LLM branch** (optional, measured) | reads the same retrieved passages and writes the answer in its own words, citing the passage it used; falls back to the extractive answer on any failure | **18 / 20** — 14 of 16 in scope answered, 4 of 4 out of scope correctly declined. Cited-span-only: 18/20. Two misses remain: q12 (the provider returned HTTP 404 for that question, so the extractive path answered, and it misses it) and q16 (answered, but not with the fact asked for). Measured on Google's Gemini `gemini-flash-lite-latest`; `docs/llm-branch.md` has the row-by-row record | **$0** on a free tier; one model call per reply, two when the quote needs a retry. A paid key would be billed per token by the provider |

**When the no-LLM branch is enough.** For a corpus this size and a question set this narrow, it
is enough whenever the question is phrased the way the document phrases it: it answers 9 of 16
in-scope questions correctly and refuses all four out-of-scope ones, with no key, no network and
no per-reply cost. It stops being enough where the reader's phrasing drifts from the document's
- colloquial Arabic, a question that mixes two facts, a question whose wording appears nowhere
in the file - and that is exactly the gap the LLM branch closes: five more in-scope answers for
one free-tier call per reply.

Both rows are now measured, on the same 20 questions, with the same keys and the same grading
rule. The generative branch buys five in-scope answers and costs nothing out of scope: it
declines all four questions it should decline, including the one the earlier build got wrong
by phrasing a refusal as an answer. The two it still misses are not refusals - one is the
verbatim guard rejecting a quote the model invented, the other is a wrong fact - and both fall
back to the extractive answer rather than to a guess.

The number is a measurement, not a guarantee: a hosted model is not a stable quantity, and a
partial pass between full runs has had a question decline that passed before. One refusal rule
used to make that instability visible on purpose-built answers: it declined any reply whose
sentences each mentioned an absence, so a two-part answer written as one sentence ("X is the
founder, and the passages do not state whether there is a co-founder") was thrown away at
random. The rule now works clause by clause - a clause that states a fact is not an absence, and
a sentence is a refusal only when every clause in it is one - and the same rule runs in
`src/answer.py` and `bot/generative.js`, with q07's phrasing held in the parity probes. q07 was
then asked ten times in a row and answered all ten, where before it flipped between answered and
declined. `docs/llm-branch.md` records that, because a single run of a hosted model is not a
stable quantity and the honest table says so.

The demo page and the bot still ship the extractive path, which needs no key and no network.

---

## The demo, and the parity gate

`demo/` is the same answer layer running as a static page — no server, no Python, no model,
no network. It is a port of the same logic, not a second system: the same folding, the same
BM25, the same window scoring, the same gate, the same refusals, the same damaged-line
warning. It scores what the Python scores.

Two implementations of one rule drift apart the moment somebody edits one of them, so the
drift is checked by one command that either passes or fails loudly:

```bash
python eval/check_parity.py
```

It runs the 20 evaluation questions through the page (`node demo/parity.js`) and through the
Python, and compares:

- the page against the Python's BM25 configuration, which is what the page runs — verdict,
  status, quoted chunk and quote text must all match, and they do, 20 of 20;
- the page against the measured hybrid system — the pass/fail table must match question for
  question, and the quoted passage may differ only for the five questions listed in
  `eval/check_parity.py` with a reason each;
- the numbers the page prints in its footer against the numbers measured here, so the page
  cannot go on claiming a score the repository no longer has.

It exits non-zero and prints the question, both values and which side said what. Run it before
publishing the page, after `python eval/export_demo.py` — that script rebuilds the two files the
page loads (`demo/data.js` from `data/`, `demo/eval-set.js` from the question set) and is
deterministic, so a corpus change reaches the page only through it. `python eval/export_demo.py
--check` writes nothing and exits non-zero if the committed payload has gone stale. The hybrid comparison needs `models/e5-small`; without it the gate prints
`SKIPPED` for that leg and still checks the page against BM25 and against the footer claim,
which are the two that can be checked offline. What it cannot catch: a change to either
implementation that none of the 20 questions exercises — it compares answers, not code.

---

## The Telegram bot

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
- Deploy in five commands — see [`bot/README.md`](bot/README.md); the click-path for the
  Cloudflare account, account id and deploy token is in
  [`docs/cloudflare-worker.md`](docs/cloudflare-worker.md).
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

## The pipeline, in order

```
PDF
 │
 ├─ 1. src/extract.py  PDF ───────────────► clean.jsonl        (298 blocks, 19 pages)
 │      two libraries read the file glyph by glyph, the Arabic is put back into
 │      reading order, tables are read from their ruling lines, numerals are
 │      unified, dates normalised to ISO, doubtful runs flagged, and the lines
 │      the direction damage broke beyond reading are marked direction_damaged
 │
 ├─ 2. src/chunker.py  data/clean.jsonl ───────► clean-chunks.jsonl (50 chunks)
 │      every chunk carries its section name and page number, a table row never
 │      leaves its header, doubt travels with the chunk
 │
 ├─ 3. src/embed.py    chunks ────────────► vectors (multilingual-e5-small, int8 ONNX, CPU)
 │      used by retrieval for the semantic half
 │
 ├─ 4. src/retrieval.py question ──────────► top-k chunks
 │      BM25 (lexical, Arabic-folded) + dense (semantic), fused with
 │      reciprocal rank fusion. Measured against the 20 questions.
 │
 ├─ 5. src/answer.py   question ──────────► quote + section + page, or a refusal
 │      extractive: it quotes the passage, it never generates. When the evidence
 │      does not carry the answer it declines and points at the community.
 │
 └─ 6. eval/evaluate_*.py  measures steps 4 and 5 against data/eval-questions.json
```

## Honest limits

- A few mixed-direction lines still put a clause on the wrong side (pages 9, 12, 14).
  Two lines are broken past reading (page 10, the Arabic duplicate of the LLMOps entry):
  they are marked, the answer layer looks for clean evidence before quoting them, and says
  the line is damaged when it finds none (on this corpus it finds none: the only clean twin
  is the English line, which the anchor rule will not accept for an Arabic question). Neither
  is repaired, and twenty milder breaks are audited but unmarked.
- Four numerals stay exactly as the PDF draws them, flagged, because the document itself
  does not prove what was meant.
- The retrieval figures are lower than the ones in `docs/retrieval-report.md` (0.69 / 0.80).
  That report was written when `eval_spec.py` carried an `also_ok` list of duplicate chunks
  that state the same fact; the list is no longer there, so the "any chunk that carries the
  fact" column in `eval/evaluate_retrieval.py` currently repeats the strict column, and the
  reproducible figures are the strict ones: hybrid recall@1 0.44, MRR 0.60. Restoring the
  `also_ok` entries is a data job in `eval/eval_spec.py`, not a code change.
- The colloquial comparison rests on five questions. One question moves it 20 points.
- Two duration questions ("how long does this roadmap take") still miss: the FAQ chunk
  outranks the roadmap row on vocabulary.
- The answer layer was not deterministic until decisions #21: the anchors of a question were
  ordered by IDF alone, ties fell back to set iteration order, and the in-scope score moved
  between 8, 9 and 10 of 16 from run to run. It is 9 of 16 on every run now.
- The demo runs BM25 alone, because the dense half needs the model. On the 20 questions that
  changes no verdict; on a question phrased in words the corpus never uses, the dense half
  would earn its place and the page would not have it.

## Docs

- `docs/decisions.md` — every decision, why, what was rejected, and the limit.
- `docs/retrieval-report.md` — the measured comparison of the three retrieval methods.
- `docs/answer-results.md` — the 20-question pass/fail table with the quote for each (the same table is written to `eval/results/`, with the machine-readable `.json` beside it).
- `docs/failure-triage.md` — the in-scope misses, labelled retrieval or answer.
- `docs/direction-damage-audit.md` — the marked lines, the unmarked candidates, the test.
- `docs/demo-parity.md` — the browser demo, and how it was checked against the Python.
- `docs/llm-branch.md` — the optional generative path: what it does, what happens when it fails.
- `docs/cloudflare-worker.md` — the verified click-path for the bot's Cloudflare account and token.
- `docs/eval-questions.md` — the questions, the expected answers, the pages.
- `docs/sample-pages-3-5.md` — what the cleaned text looks like.
- `docs/latin-audit.md`, `docs/dates-numerals-audit.md` — the numeral and date audits.
- `demo/` — the static page: `index.html`, no build step, no network.
