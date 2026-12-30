<div align="center">

<h1>MLOps MENA: a RAG assistant that quotes its source</h1>

<p>Ask about the community in Arabic or English. Every answer is a verbatim quote with the section and page it came from.</p>

<p>
<a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.11-3776ab?logo=python&logoColor=white" alt="Python 3.11"></a>
<a href="docs/run-and-deploy.md"><img src="https://img.shields.io/badge/runs%20on-CPU-4b5563" alt="Runs on CPU"></a>
<a href="docs/cost.md"><img src="https://img.shields.io/badge/cost-%240-2f7d4f" alt="Cost: $0"></a>
<a href="https://t.me/mlopsmena_mo_bot"><img src="https://img.shields.io/badge/telegram-@mlopsmena__mo__bot-26a5e4?logo=telegram&logoColor=white" alt="Telegram bot"></a>
<a href="docs/evaluation.md"><img src="https://img.shields.io/badge/tests-passing-2f7d4f" alt="Tests passing"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2f7d4f" alt="License: MIT"></a>
</p>

</div>

- [What it is](#-what-it-is) · [Results](#-results) · [Live](#-live) · [Quick start](#-quick-start)
- [What is verified](#-what-is-verified) · [Guard examples](#-guard-examples) · [Why these choices](#-why-these-choices)
- [Limits](#-limits) · [Demo versus production](#-demo-versus-production) · [Documentation](#-documentation)
- The no-LLM branch is this one: `main` has no language model in its path, [details](#-the-no-llm-branch)

---

## 🌍 What it is

A question about MLOps MENA gets a passage quoted from a 19-page bilingual knowledge base, with the
section and page. If the document cannot answer, the assistant says so and points at the community.

<div align="center">
<img src="docs/images/demo.png" width="700" alt="The demo page answering a question: the quote, the section, the page and the chunk">
<br><em>The static demo: the answer is the quote, and the source line under it names the section, the page and the chunk.</em>
</div>

What it does, in four lines:

- **Every answer is a quote** with the section and page it came from.
- **It refuses** when the document cannot answer, and points at the community's channels instead.
- **Both branches are measured on the same 20 questions**: 13 of 20 with no model, 18 of 20 with one.
- **It runs at zero cost**: CPU only, open-source models, free tiers.

## 📊 Results

| branch | score | what it adds | what it costs | latency | hallucination risk |
|---|---|---|---|---|---|
| **no-LLM, extractive** (`main`) | 13 / 20 | nothing extra | $0, no network | milliseconds | none by construction: the answer is a quote from the chunk it cites |
| **LLM, optional** | 18 / 20 | fluent phrasing, synthesis across two passages, questions whose wording is not in the document | one free-tier call per reply, two when the quote needs a retry | one round-trip, about a second | real, and guarded: a non-verbatim quote, an invented date or an invented source is rejected and retried once |

Retrieval, hybrid: **R@1 0.44** strict, **0.69** any-chunk; **MRR 0.60 / 0.80**. Every number is
produced by a command in [What is verified](#-what-is-verified).

## 🚀 Live

- **Telegram bot**: [@mlopsmena_mo_bot](https://t.me/mlopsmena_mo_bot). Open it, ask in Arabic or English, nothing to install.
- **Demo page**: `demo/index.html`, served by GitHub Pages from the repository root.

<div align="center">
<img src="docs/images/bot.png" width="300" alt="The bot on Telegram: name, username, description and a START button">
<br><em>The bot on Telegram. Its description, short description and command list are set through the API.</em>
</div>

## ⚡ Quick start

Four commands. None of them needs the PDF or the embedding model. They run the page and the checks
against the corpus already in `data/`.

```bash
pip install -r requirements.txt
python eval/export_demo.py --check             # the page matches the corpus
python eval/check_parity.py                    # page, Python and bot agree on all 20 questions
python -m http.server 8000 --directory demo    # open http://localhost:8000
```

The full pipeline is in [docs/run-and-deploy.md](docs/run-and-deploy.md), with both deployment paths
and the environment variables. Two files are not in the repository because they are large: the source
PDF (put it in the project root before step 1) and the embedding model (one download, ~113 MB). The
clean corpus and the chunks built from it **are** committed, so everything after step 1 runs from a
fresh clone, and `python src/answer.py --method=bm25 "<question>"` answers with no model at all.

## ✅ What is verified

| claim | number | how it is checked |
|---|---|---|
| pages in the source document | 19 | `pdfinfo <pdf>` |
| clean records after the pipeline | 298 | `wc -l data/clean.jsonl` |
| chunks, each with its section and page | 50 | `wc -l data/clean-chunks.jsonl` |
| cleaning anchors still present | 10 of 10 | `python src/extract.py <pdf> -o data/clean.jsonl --check` |
| Arabic-Indic numerals normalised | 61 runs · 9 corrected · 4 flagged | `docs/dates-numerals-audit.md` |
| 20 questions, no-LLM branch | 13 / 20 | `python eval/evaluate_answers.py` |
| 20 questions, LLM branch | 18 / 20 | `python eval/evaluate_llm.py --key-file <key>` |
| retrieval, hybrid, the pinned chunk | R@1 0.44 · MRR 0.60 | `python eval/evaluate_retrieval.py` |
| retrieval, any chunk carrying the fact | R@1 0.69 · MRR 0.80 | `python eval/evaluate_retrieval.py` |
| page and Python agree on all 20 | 20 / 20 | `python eval/check_parity.py` |
| the bot replies with the page's words | 20 / 20 | `node bot/selfcheck.js` |
| the page's payload matches the corpus | up to date | `python eval/export_demo.py --check` |

## 🛡️ Guard examples

**A question the document cannot answer**: `Who is the CEO of OpenAI?`

> This is not in the knowledge base, so I will not guess. Ask the community: hello@mlopsmena.com,
> or the academy contact page academy.mlopsmena.com/en/contact.

**An answer you can check**: `How many LinkedIn followers does MLOps MENA have?`

> LinkedIn followers (live page) | 7,388 | linkedin.com/company/mlops-mena, 9 Dec 2026 | newer
> than the homepage figure

with `2. Statistics — community size (الأرقام) · page 3 · chunk c005` under it. Open that chunk in
`data/clean-chunks.jsonl` and the quoted line is there, unchanged.

## 📁 What is inside

| path | what it is |
|---|---|
| `src/` | extract, chunk, embed, retrieve, answer |
| `eval/` | the 20 questions, the scoring, the parity gate |
| `demo/` | the same engine as a static page |
| `bot/` | the Telegram bot, a Worker that imports `demo/` |
| `docs/` | the detail behind every number here |

## 🧭 Why these choices

- **PyMuPDF for letters, pdfplumber for geometry, not pdftotext and not OCR.** pdftotext breaks
  lam-alef here, and OCR reads a digital PDF worse than the PDF reads itself. [decisions](docs/decisions.md)
- **50 chunks, one per section-or-table unit.** A quote stays inside one topic, and the whole index
  still fits in a page a browser can carry. [decisions](docs/decisions.md)
- **Hybrid retrieval over dense alone.** On the four colloquial questions hybrid finds a chunk
  carrying the fact in 3 of 4, against 2 of 4 for either method alone. [retrieval](docs/retrieval-report.md)
- **The extractive branch is the shipped default.** No key, no network, no cost, and it is the
  floor the LLM branch falls back to. [decisions](docs/decisions.md)
- **The refusal rule is part of the answer.** A fact the document marks unpublished is reported as
  unpublished. [decisions](docs/decisions.md)

## 🧩 The no-LLM branch

> **This branch is the no-LLM version.** `main` answers with classic search (BM25 + E5, hybrid) and
> extractive quotes, with no language model in the path. The LLM branch is the optional extra: off
> unless `ANSWER_BRANCH=generative` is set on the bot or `--llm` is passed to `src/answer.py`. Both
> are measured on the same 20 questions in [docs/evaluation.md](docs/evaluation.md).

## ⚠️ Limits

- **The no-LLM branch is literal**: 9 of 16 in scope, and it misses wording that drifts from the
  document's.
- **The LLM branch is a hosted model**: one question fell back on a provider error, one answered
  with the wrong fact.
- **One document, no permissions**: everyone sees the same corpus.

[docs/limits.md](docs/limits.md) has the detail.

## 🏭 Demo versus production

A workshop project that says so. Production would need incremental indexing, several sources,
per-user permissions, monitoring, evaluation in CI and a cost model that survives load, each
spelled out in [docs/limits.md](docs/limits.md#demo-versus-production).

## 📚 Documentation

| file | what it covers |
|---|---|
| [architecture.md](docs/architecture.md) | how a question flows, the pipeline in order, the layout |
| [run-and-deploy.md](docs/run-and-deploy.md) | run locally, deploy, environment variables |
| [evaluation.md](docs/evaluation.md) | the 20 questions, the scores, the parity gate |
| [bot.md](docs/bot.md) | the Telegram bot and how it is deployed |
| [cost.md](docs/cost.md) · [limits.md](docs/limits.md) | every free tier; what it does badly |
| [decisions.md](docs/decisions.md) | why each tool and method was chosen |

---

MIT licensed, see [LICENSE](LICENSE). Copyright © 2026 Montaha Otify.

The MLOps MENA name and logo belong to the community; this is an independent project built on their public knowledge base.
