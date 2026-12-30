# The evaluation

The README is the summary. This file is the detail behind it.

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
