# Failure triage: the eight in-scope misses

The answer layer passes 9 of 16 in-scope questions. This is the diagnosis of the other
eight, one by one: which side of the pipeline each one falls on, and what the fix would be.

The two labels, as they were defined for this job:

- **retrieval failure** - the chunk that holds the answer was not in the retrieved top-5 at all;
- **answer failure** - the right chunk was retrieved, and the wrong text was quoted from it, or
  a passage that did contain the answer was declined.

## The split

**0 retrieval failures · 7 answer failures.**

Every one of the seven had, among its top-5 retrieved chunks, a window of consecutive lines
that contains every string the answer key requires. The evidence was in front of the answer
layer in all seven cases. What went wrong was the choice of window inside that evidence, and
in one case the gate that judged it.

The eighth miss, q05, was the same kind of failure and is no longer one: the anchor rule
picked its two anchors in set-iteration order, so which words the gate demanded changed with
the process hash seed. The two terms that came out on the run this table was first built
were `get` and `three`, neither of which the refund passage can contain. Sorting the anchors
by term as well as by IDF (decisions #21) makes the choice stable and q05 passes. That is
also why the headline moved from 8 of 16 to 9 of 16: the old number was one draw from a
distribution that ran 8, 9 or 10 depending on the seed.

The second test agrees, now that the pins point where they should. If "the chunk that holds
the answer" means the single chunk the evaluation set pins each question to (`chunk=` in
`eval_spec.py`), then the pinned chunk is inside the top-5 for **6 of the 8** - at ranks 1, 2,
1, 1, 4, 1 for q01, q04, q05, q08, q09, q10. The two that are not (q12 at rank 15, q16 at
rank 19) are the case this corpus makes easy to misread: the same fact is stated on a second
page, and that copy is at rank 1 - c030 for q12, c018 for q16. So no failure here is a
retrieval failure under either reading.

The pins themselves had to be repaired first, and that is worth knowing because it changes
what the first draft of this file said: fifteen of the sixteen in-scope pins named a chunk id
from an older numbering, so `build_eval.py` failed on every question and the pinned-chunk test
labelled 7 of the 8 as retrieval failures. Re-pointing each pin at the chunk that literally
contains its evidence span (no question, answer or span touched) is what made the two tests
agree.

## Per question

| q | pinned chunk (rank of 50) | what was retrieved | what the answer layer did | label |
|---|---|---|---|---|
| q01 | c005 (1) | c005 rank 1 holds the row `LinkedIn followers (live page) \| 7,388` | quoted c049, the "Appendix C - Glossary (irrelevant to the..." chunk, whose window has the question's two anchors and higher coverage |
| q04 | c043 (2) | c043 rank 2 holds the FAQ answer "score at least 80 %"; c024 rank 1 is the page-10 Arabic duplicate | quoted the page-10 duplicate, and its window stops one line short of the pass mark |
| q05 | c045 (1) | c045 rank 1 is the refund passage, verbatim | declined: the anchors were `get` and `three`, and the passage says "7 days", so no window can carry `three` |
| q08 | c013 (1) | c013 rank 1 holds the AI Research / AI Content rows with Khadija and Zakaria | quoted c011, another piece of the same page-5 team table |
| q09 | c027 (4) | c027 rank 4 holds the roadmap row `Basic MLOps Engineer \| ... \| 6-9 months · 10-15h/wk \| 5 \| 51` | quoted c043, an FAQ passage about the Practitioner course |
| q10 | c026 (1) | c026 rank 1 holds the exact sentence: `the homepage paragraph says "Seven roadmaps" but the roadmaps page lists 8, with 322 free resources in total` | declined: the anchors were `them` and `actually`, neither of which is in that sentence |
| q12 | c043 (15) | the fact is also on c030 rank 1: `DevOps/SRE/platform → DevOps to MLOps Transition` | quoted c030 but a window that stops before the roadmap name |
| q16 | c044 (19) | the fact is also on c018 rank 1: the English `1-2 business days` line, next to the Arabic `2-1 يوم عمل` line | quoted the Arabic line, whose range is drawn backwards |

Two checks behind the table, both reproducible:

- the pinned-chunk ranks are `Retriever.ranked_ids(question, 'hybrid')` over all 50 chunks;
- "a window containing every answer key" is `answer.windows(chunk)` filtered by
  `norm(key) in norm(window)` for every key in `answer_keys.py`. That is the same
  normalisation the grader uses, so the test and the score agree on what counts.

## What the fix would be, per label

### If it had been retrieval

The fix would be a reranker over the retrieved top-k, or query rewriting for the colloquial
Arabic questions, which is what `docs/decisions.md` #11 already names as the first thing to
add if quality needs to go up. It is not the fix here, and `retrieval.py` is untouched: the
hybrid is measured (recall@1 0.69, MRR 0.80) and chosen.

### Answer, which is what all eight are

Three distinct causes, in order of how many questions they cost:

1. **The anchors are the wrong words (q10, and q05 until #21).** `best()` takes the two
   highest-IDF in-vocabulary terms of the question as its anchors. On q10 those terms are
   `them` and `actually`: rare in a 50-chunk corpus because they appear once, useless as
   evidence of an answer. The gate then requires one of them in the window, the answering
   sentence cannot contain them, and the system declines an answer it had retrieved at rank
   1. The fix is to choose anchors from the question's content words only - no pronouns, no
   auxiliaries, no number words - and to apply them as a hard constraint on the window
   instead of the +0.15 bonus the score gives them now. That is a change to
   `content_terms`/anchor selection and to the score, not to the retrieval method.
2. **The window score prefers coverage to the question's own words (q01, q08, q09, q12).**
   The score is `coverage + 0.15·anchors + 0.4/rank`. Coverage is a share of the question's
   IDF weight, so a long passage about the same subject beats the one row that carries the
   fact, and the `0.4/rank` term lets a rank-2 chunk beat a rank-1 chunk that has the row.
   The fix is the same shape as (1): require the anchors, then let coverage order what is
   left. A second, cheaper guard that only q01 needs: refuse to quote from a chunk whose own
   section name says it is an old or irrelevant copy ("Appendix C - Glossary (irrelevant to
   the ...", "OLD COPY").
3. **The quote lands on a damaged twin of a clean line (q04, q16).** Both questions have the
   clean statement in the retrieved evidence - the English FAQ line at rank 2 for q04, the
   English line in the same chunk for q16 - and both quotes landed on the Arabic copy whose
   numerals are drawn backwards (`08٪` for 80%, `2-1` for 1-2). One half of this is now
   fixed in the corpus: the pass mark on page 10 was corrected to 80% from its English twin,
   with the proof recorded next to it, the same way the eight earlier reversed numerals were
   corrected. That was not enough to pass q04. With the number right, the answer layer still
   quotes a two-line window that stops immediately before "وجيب 80٪", while the three-line
   window that carries it sits in the same chunk at a lower score (1.59 against 1.68). So the
   wrong quote was not the only thing in the way; the window boundary is, and that is cause 2.
   q16 is untouched by the correction: its Arabic line says "2-1", which stays as drawn and
   flagged, and the fix there is the damaged-evidence preference built for JOB 2 - which does
   not fire, because the swap guard asks for a shared distinctive term and an Arabic line and
   its English twin share the numbers but no word.

Nothing in the answer layer was changed to chase these seven: this file is the diagnosis, as
asked. The changes that did land are the damaged-evidence preference from JOB 2, the
pass-mark correction, and the anchor tie-break of #21 - and only the last one moves a
question, q05, which it moves from a decline to a pass. The score is 9 of 16 in scope and 4
of 4 out of scope.
