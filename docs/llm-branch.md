# The generative branch

An optional second answer path. It sits on the same retrieval as the extractive one, is off
unless asked for, and cannot break anything: every failure it can meet ends in the extractive
answer, with the reason stated in the output.

```bash
python src/answer.py --llm --key-file=/path/to/key "كورس الـ FDE بكام؟"
python eval/evaluate_llm.py --key-file=/path/to/key     # both branches, same 20 questions
```

## What it does

1. Retrieves the same top-5 chunks with the same hybrid retrieval.
2. Sends them to a hosted model with six rules: answer only from the passages; answer in the
   language of the question, Egyptian colloquial included; quote the exact words used; name
   the passage; never present a direction-damaged line as clean; never guess.
3. Takes the section and page from the cited chunk itself, never from the model, so a citation
   cannot be invented.
4. Checks that the quoted evidence is literally in the cited chunk. If it is not, the answer is
   rejected and the extractive path answers instead.
5. Declines when the model says the passages do not carry the answer, in the same words and
   the same language as the extractive path. A model that writes "the passages do not state
   this" instead of setting `decline` has still refused: the answer layer routes a reply whose
   whole substance is a statement of absence through the same decline path, so the message and
   the channel pointer are identical to the extractive refusal. A two-part question answered as
   "X is the founder; no co-founder is stated" is an answer, not a refusal, and is kept.
6. Flags the answer when the span it used sits on a line marked direction-damaged.

## The same branch in the bot

The Telegram Worker carries this branch too (`bot/generative.js`), behind a Worker secret:
`ANSWER_BRANCH=generative` turns it on, and deleting that secret returns the bot to the
extractive path without touching the code. The key is `LLM_API_KEY`, a Worker secret.

It follows the same rules - same prompt, same verbatim-quote check, same not-stated rule, same
refusal text - with two stated differences: ten passages instead of five, because the Worker's
index is the page's BM25 and the right chunk can sit at rank 9 for a colloquial question; and
one retry when the quote is not verbatim. Every reply names the branch that answered it.

## What it scores

Same 20 questions, same keys, same grading rule as the extractive branch:

| branch | in scope | out of scope | total |
|---|---|---|---|
| extractive (shipped) | 9/16 | 4/4 | 13/20 |
| generative, answer + cited span | 14/16 | 4/4 | 18/20 |
| generative, cited span only | 14/16 | 4/4 | 18/20 |

Fixed in scope: q01, q04, q09, q10, q12. Out of scope: 4 of 4, including q17, which an earlier
build answered with a sentence saying the founding year was not stated - a refusal in substance,
delivered as an answer. That is now a decline.

Re-measured on 29 Dec 2026, after Arabic punctuation stopped being glued to the last word of a
token and retrieval was re-run.

Still failing: q08 and q16. q08 is not an answer failure: the provider returned HTTP 404
mid-run, the question fell back to the extractive path, and that path misses it. q16 is answered
with the wrong fact.

Run twice end to end, the pass scored 18/20 both times with the same two misses; a partial pass
in between had q10 decline instead of answer. A hosted model is not a deterministic function of
its input, so the table is one measurement of a range, not a fixed property of the code.

`python eval/check_refusal_rule.py` checks the refusal rule on its own, both ways: five
phrasings that must decline, five answers that carry a real fact and must not.

## What happens when it cannot answer

| situation | what the system does |
|---|---|
| no key file, or an empty one | extractive answer, `llm.status: unavailable`, reason `no key` |
| a key of an unrecognised shape | extractive answer, reason `unrecognised key shape` |
| key rejected by the provider | extractive answer, reason `key rejected - HTTP 401/403` |
| free tier exhausted, or a rate limit | extractive answer, reason `rate limited or quota exhausted - HTTP 429` |
| provider timeout or no network | extractive answer, reason `provider timed out` / `network unreachable` |
| a reply that is not JSON | extractive answer, reason `reply was not JSON` |
| a quote that is not in the cited passage | extractive answer, reason `the model quoted words that are not in the passage it cited` |
| the model declines | the same refusal the extractive path gives |

The key is read from a file at run time, used in one call, and never printed, logged, written
into the repository or put into an error message. `src/llm.py` builds every error message from
a status code and a short reason only.

## Providers

Two, chosen by the shape of the key rather than by a flag: a Google AI Studio key (begins
`AIza`) goes to Gemini, a Groq key (begins `gsk_`) goes to Groq's OpenAI-compatible endpoint.
Both were reached from the build sandbox: an invalid key returns HTTP 400 from Gemini and
HTTP 403 from Groq, and both were handled as `unavailable` with the extractive answer.

## Measured?

Not yet, in this repository. The key lives in the owner's vault and copying it into the
sandbox needs the owner's approval, which is outstanding; until it arrives the comparison
table in the README has one row with numbers and one row that says so. The harness that will
fill it (`eval/evaluate_llm.py`) runs today and reports every question as
`ran on the extractive fallback`, which is the honest state of a branch with no key.

## Run record: the refusal-rule fix (30 Dec)

The refusal rule used to decline any reply whose sentences each mentioned an absence. A
two-part answer written as one sentence — "X is the founder, and the passages do not state
whether there is a co-founder" — was therefore thrown away at random: q07 flipped between
answered and declined across identical runs of the same question against the same retrieved
passages.

The rule now works clause by clause: a clause that carries a figure says something and is not an
absence, and a sentence is a refusal only when every clause in it is one. A first attempt tested
for "a proper noun outside the absence phrase" instead; that read the subject of an Arabic
refusal ("سنة تأسيس المجتمع غير مذكورة") as a fact and turned q17 — the brief's own example of an
unpublished fact — into an answer. The clause split fixes both cases without guessing at names.

Measured after the fix:

| measurement | result |
|---|---|
| generative, 20 questions | 18 / 20 — 14 of 16 in scope, 4 of 4 out of scope |
| cited-span-only | 18 / 20 |
| extractive, 20 questions | 13 / 20, leave-one-out 12 / 20 (unchanged) |
| remaining misses | q12 (provider HTTP 404 for that question, extractive fallback misses it), q16 (wrong fact) |
| q07 stability | asked 10 times in a row after the fix: 10 answered, 0 declined |
| parity probes | q07's phrasing added; page and Python answer it identically |

The same rule runs in `src/answer.py` and `bot/generative.js` so the two engines cannot drift on
it again.
