# Decisions, in plain words

One entry per decision, in the order they were made. Each says what I chose,
why, what I rejected, and the honest limit. This is written to be read out
loud, not to be read as code.

---

## 1. Read the PDF with two libraries at once

**Chose:** PyMuPDF for the geometry of every letter, pdfplumber for the drawn
lines of every table, matched letter by letter.
**Why:** the file is not text, it is a drawing of text. The Arabic is stored as
shaped letterforms in visual order, about 400 glyphs have no character mapping
at all, and lam-alef hides inside a single glyph. One library alone either
reverses words or loses letters.
**Rejected:** pdftotext (breaks lam-alef), PyMuPDF alone (reverses words),
pdfplumber alone (gives shapes, not letters), OCR (unnecessary and worse).
**Limit:** about 400 glyphs are matched by position rather than by mapping, so
a handful of letters rest on nearest-box matching.

## 2. Read table cells from the drawn lines, not from the gaps between words

**Chose:** take the table's ruling lines and assign every letter to a cell by
its centre point.
**Why:** in this file a cell border can be 8 points wide while a word gap is 6,
so splitting on gaps cuts cells in the wrong place. That is what produced the
page-13 bug where "22 August 2026" became "223".
**Rejected:** splitting on whitespace, which looks fine on 90% of rows and is
silently wrong on the rest.
**Limit:** a table with no ruling lines at all would fall back to the old
method; this document has none.

## 3. Put the Arabic back in reading order word by word, not letter by letter

**Chose:** reverse the order of words in a right-to-left run, reverse the
letters of Arabic words, and leave Latin and numeric words in their own order.
**Why:** reversing the whole line fixes the Arabic and breaks "Python",
"MLOps", "2h53m" and every date. Working per word and per script fixed the
mangled keywords, and as a side effect it fixed the brackets in the numbered
lists.
**Rejected:** reversing whole lines (mangles Latin), and doing nothing
(unreadable Arabic).
**Limit:** a few mixed lines still put a clause on the wrong side. It is
documented and visible in the audit rather than hidden.

## 4. Convert the digits, keep the order the page draws them in

**Chose:** Arabic-Indic digits become ordinary digits; the sequence stays
exactly as printed.
**Why:** downstream search, the LLM and a grader all expect 108, not ١٠٨. But
the sequence is evidence: changing it would be inventing.
**Rejected:** leaving Arabic-Indic digits in place (breaks matching), or
"fixing" order on the way (that is guessing).
**Limit:** the file itself draws some numbers backwards. Those stay as drawn
and are flagged.

## 5. Correct a reversed number only when the document proves it

**Chose:** nine corrections, each with the proof stored next to it.
**Why:** on page 10 the Arabic copy draws the price as 000,5, the ASCII copy of
the same paragraph does the same, and the English version of that paragraph
says "EGP 5000". That is proof. A range that merely looks backwards is not.
**Rejected:** reversing every descending range on the theory that ranges
ascend. That would be inventing data, and a wrong price is worse than a
flagged one.
**Limit:** four runs stay exactly as drawn and flagged, because nothing in the
document settles them.

## 6. Dates in ISO, with the original kept, day first, ambiguous marked

**Chose:** every date gets the original string, an ISO 8601 form, and an
"ambiguous" flag. Numeric dates are day-first: 05/08/2026 is 5 August.
**Why:** this is an Egyptian document; month-first would silently move a date
by months. Keeping the original means nothing is lost.
**Rejected:** letting the model decide per date, which gives different answers
on different days.
**Limit:** 13 numeric dates are marked ambiguous because both parts are 12 or
less and the string alone cannot prove the order. Nine dates have no year and
keep a reduced form (--09-20) rather than borrowing one.

## 7. Every record carries its section and its page

**Chose:** section name and page number on every record, and the same on every
chunk.
**Why:** the chunker needs it, and the answer layer has to show a citation. A
quote without a page cannot be checked.
**Rejected:** page numbers only at the document level.
**Limit:** the front matter of the document has no section, so it is labelled
"front matter".

## 8. One table piece is one chunk, and a heading travels with its block

**Chose:** tables are split into pieces of about six rows with the column
header repeated in each piece; a heading always sits with the block or table
under it.
**Why:** a single roadmap row buried in 1400 characters was invisible to
retrieval. Splitting lifted recall@1 for the embedding model from 0.31 to 0.56,
and the heading fix alone moved one question from rank 2 to rank 1.
**Rejected:** one chunk per page (too coarse), one chunk per line (too small,
no context).
**Limit:** 50 chunks now, median 473 characters; a fact that spans two chunks
still cannot be quoted in one piece.

## 9. Retrieval is hybrid, fused by rank, not BM25 alone

**Chose:** dense embeddings plus BM25, fused by reciprocal rank.
**Why:** BM25 scores better on the aggregate, but it collapses on the questions
written the way she would actually type them: it put the right chunk at rank 43
and 45 on two colloquial Arabic questions. The hybrid put an answering chunk
first in three of four colloquial questions and never ranked worse than 19 on
any question.
**Rejected:** BM25 alone (fails colloquial), dense alone (weaker on English and
on names), min-max fusion (one strong lexical score compresses everything else,
so it loses rank 1).
**Limit:** on the named chunk, dense alone still wins strict recall@1 (0.56
against 0.44), mostly because the document duplicates facts across the English
page, the Arabic copy and the notes.

## 10. The embedding model is multilingual-e5-small, quantised

**Chose:** e5-small, int8 ONNX export, 113 MB on disk.
**Why:** it covers Arabic and English, matches across languages, runs on CPU in
about 2.5 ms per query, and is free.
**Rejected:** bge-m3 (about 2.2 GB, far too slow on CPU for 50 chunks), and a
paid API (the brief says free and offline).
**Limit:** small models miss nuance; the two remaining retrieval failures are
both "how long does this take" questions where the FAQ chunk outranks the
roadmap table.

## 11. No reranker

**Chose:** skip it.
**Why:** nothing free and CPU-fast exists for Arabic without adding another
100 MB+ and about 50 ms per query, and the gain is unproven on 16 questions.
**Rejected:** a cross-encoder reranker, for now.
**Limit:** two failures (the duration questions) are exactly what a reranker
would probably fix. It is the first thing to add if quality needs to go up.

## 12. A no-LLM extractive branch, built first

**Chose:** a path that answers by quoting a passage, with section and page, and
declines when the evidence does not carry the answer.
**Why:** it needs no API key and no model beyond what retrieval already uses,
so there is a working demo even if the LLM is never wired.
**Rejected:** waiting for an API key before having anything runnable.
**Limit:** it passes 9 of 16 answerable questions and declines all 4
out-of-scope ones. Its failures are honest and explainable: the fact is split
across two chunks, or a duplicate line wins the quote.

## 13. Doubt travels with the answer

**Chose:** the reversed-number flags and the ambiguous dates are attached to
the chunk, so the answer layer can hedge or refuse.
**Why:** a confident quote of a wrong number, with a citation attached, is
worse than "the source is unclear here".
**Rejected:** cleaning the flags away once the pipeline "looks right".
**Limit:** the flags are only as good as the audit behind them.

## 14. Write the evaluation set before retrieval existed

**Chose:** 20 questions, 16 answerable, 4 out of scope, each answerable one
pinned to a chunk, a page and an exact span, and the set validated by a script
that refuses to write it if a span is missing.
**Why:** writing it early found what the corpus cannot answer while there was
still time to see it: founding year, country breakdown, event count,
consultation prices, the Book Club time slot, and a Paper Club count the
document contradicts itself on.
**Rejected:** writing questions after seeing what retrieval does well.
**Limit:** the questions reuse the document's own words, which flatters BM25;
the colloquial ones are the honest test, and four is a small sample.

## 15. The confidence threshold is tuned on the same questions, and said so

**Chose:** report both the in-sample score (13 of 20) and a leave-one-out score
(12 of 20).
**Why:** tuning a threshold on the questions you then report is a quiet way of
lying. The leave-one-out number is the honest one.
**Rejected:** quoting only the in-sample number.
**Limit:** with 20 questions a held-out split would be too small to mean
anything; the real fix is a second set written by someone else.

---

## 16. Mark the lines the direction damage broke, and never repair them

**Chose:** a field on the record, `direction_damaged`, true for the two lines a
reader cannot rebuild (page 10, the Arabic duplicate of the LLMOps course
entry), plus a note saying why. Twenty other candidates are audited and left
unmarked because a reader can still recover them.
**Why:** quoting a scrambled line as a citation is worse than declining. The
mark travels with the record into the chunk, so the answer layer does not have
to re-judge a line every time it sees it, and nothing downstream has to guess.
**Rejected:** repairing the text (that is inventing the reading the project
refuses to invent), and marking every misplaced bracket (twenty warnings would
make the warning meaningless).
**Limit:** the screen reads tokens, so seven candidates were found by reading
the lines; `direction_damage.py --check` fails if the screen finds a signal in
a record with no recorded verdict, which is what keeps the audit honest after a
re-extraction. The boundary case, `p10-b05`, is the same mechanism as the two
marked lines but still yields the right facts, so it stays unmarked.

## 17. Prefer clean evidence, and say so when there is none

**Chose:** when the best-scoring window rests on a marked line, the answer layer
looks for an undamaged window in the same chunk that carries every quantity the
damaged one carries and shares a distinctive term with it, and quotes that. If
there is none, it answers from the damaged line and sets `evidence_damaged` and
`damage_note`.
**Why:** the same fact usually exists twice - the English page, the Arabic copy,
the notes - and the clean copy is the one to cite. But the swap has to be
guarded: an unguarded preference for "clean" would quote a clean passage about
something else.
**Rejected:** a fixed score penalty on damaged windows (it changes every
question's ranking for the sake of two records); excluding damaged chunks from
retrieval (that is a retrieval change, and the chunk also holds the clean twin);
and waiving the anchor and coverage rules for the replacement window, which was
tried and produced a wrong answer - an FDE question answered with the LLMOps
line, because both courses are 6 weeks at 5 h a week in EGP and the quantities
and one shared term do not tell them apart.
**Limit:** because the replacement must pass the same gate, a cross-language twin
is never swapped in: for an Arabic question the English line fails the anchor
rule. On this corpus the fallback is what runs - the answer comes from the
damaged line and says so. Making the swap fire across languages needs a
same-fact test stronger than quantities plus a shared term, which does not exist
here yet.

## 18. Triage the eight misses before touching the answer layer

**Chose:** label each of the eight in-scope failures retrieval or answer, with
the retrieved evidence shown, and write the fix for each label without
implementing it (`docs/failure-triage.md`).
**Why:** the score says which questions fail; it does not say where. Checking
whether a window carrying the answer key was in the top-5 shows that it was, for
all eight; and once the pins are repaired (see #20), the pinned chunk itself is
inside the top-5 for six of the eight. The two that are outside are facts stated
on a second page whose copy ranks first.
**Rejected:** the first reading of the pinned-chunk test, which labelled seven of
the eight retrieval failures and would have sent the next change to
`retrieval.py` - a file that is measured and already puts the answering text at
rank 1. That reading was produced by stale pins, not by retrieval.
**Limit:** the split says where the failure is, not why. The three causes behind
the eight answer failures (anchors chosen from the wrong words, a score that
prefers coverage, a quote landing on a damaged twin) are named with the fix for
each, not measured.

## 19. Correct the pass mark, with proof, and do not touch anything else

**Chose:** one more numeral correction: page 10 stores the session-quiz pass mark
as "08٪"; it becomes "80٪", with the proof recorded - the English twin of that
paragraph on the same page ends "quiz >= 80 . %", and the FAQ answer on page 16
repeats "score at least 80 % on every session quiz".
**Why:** it is the same class as the eight earlier corrections: a numeral drawn
backwards inside a line that is otherwise in order, with a readable twin in the
same document proving the intended value. Leaving it was a gap in the audit, not
a decision.
**Rejected:** marking it as direction damage. The line's word order is fine; only
the number is reversed, and the two classes are kept apart on purpose.
**Limit:** the correction does not make q04 pass. The answer layer still quotes a
two-line window that stops just before the corrected line; the window that
carries it scores lower. That is the window-scoring failure in
`docs/failure-triage.md`, and it stays unfixed.

## 20. Re-point the evaluation pins by their evidence span

**Chose:** every in-scope pin in `eval_spec.py` now names the chunk that
literally contains its evidence span, with that chunk's page. Fifteen of the
sixteen were pointing at a chunk id from an older numbering.
**Why:** `build_eval.py` - the script that refuses to write the question set if a
span is not present - was failing on every question in the shipped repo, and the
stale pins made the pinned-chunk test in the triage look like seven retrieval
failures.
**Rejected:** editing any question, answer or span to fit the corpus. Only the
chunk id and the page changed, and only where the span was already present in
exactly that chunk.
**Limit:** where a span appears in more than one chunk (the corpus duplicates
pages), the pin takes the first holder whose page matches the recorded page. The
pin is a citation, not the only place the fact lives.

## 21. Make the anchor choice deterministic, and say what it cost

**Chose:** the two anchors of a question are now ordered by IDF and then by the
term itself, so equal-IDF terms always come out in the same order.
**Why:** they were ordered by IDF only, and ties fell back to set iteration
order, which depends on the process hash seed. The same question therefore
demanded different words in the gate from one run to the next: with
`PYTHONHASHSEED` 0 to 7 the in-scope score came out 8, 9 or 10 of 16 and q05
changed verdict between runs. A number that moves on its own is not a
measurement, and a browser port cannot be checked against a reference that
disagrees with itself.
**Rejected:** pinning `PYTHONHASHSEED` in the run instructions. That hides the
instability instead of removing it, and it would leave the same question
answering differently on someone else's machine.
**Limit:** the fix changes the headline. The score is now a stable 9 of 16 in
scope (13 of 20 with the four declines), and the number this project reported
before - 8 of 16 - was one draw from that distribution. q05 is the question that
moved: it is the refund question, and it now passes. Everything else in
`docs/failure-triage.md` stands.

## 22. A static page that answers in the browser, checked against the Python

**Chose:** `demo/` - one HTML page, three small scripts, the 50 chunks as a data
file, BM25 and the whole answer layer ported to JavaScript. No build step, no
network, no model, works from a folder and from any static host.
**Why:** the project needs to be showable without Python, an API key or a server,
and a demo that answers differently from the measured system would be worse than
no demo.
**Rejected:** shipping the dense side (the E5 model is 113 MB and cannot run in
the page), and a cut-down demo with its own simpler rules.
**Limit:** retrieval in the page is BM25 alone, because the dense half needs the
model. The page is therefore the `--method bm25` configuration, which on the 20
questions produces the same verdicts as the measured hybrid - the differences
are recorded one by one in `docs/demo-parity.md`. And the port is what found
#21: the two implementations disagreed on q05 until the anchor order was made
deterministic.

## 23. The same story, in the words I would use out loud

The score used to move on its own. I would run the evaluation twice, change
nothing, and get a different number - 8 of 16 one time, 9 the next, 10 another.
The cause was small and boring: when two words in a question were equally rare,
the code took whichever one the set happened to hand it first, and Python does
not promise to hand them over in the same order twice. Those two words then
became the words the answer had to contain, so the answer changed with them.
Fixing it was one line - decide the order by the word itself, not by the order
the set produced - and after that the score was the same on every run. What
actually found it was building the second implementation: the page and the
Python disagreed on one question, and chasing that disagreement is what showed
the first one had never been stable. The number the project reports is now 9 of
16 in scope, and it stays there.

## 24. A generative branch that is allowed to fail, and only in one direction

**Chose:** an optional `--llm` path on the same retrieval. The model reads the five retrieved
passages, answers only from them in the language of the question, quotes the words it used,
and names the passage; the section and page come from that passage, never from the model. If
the quote is not literally in the cited passage the answer is thrown away. Every failure - no
key, a rejected key, an exhausted free tier, a rate limit, a timeout, a reply that is not
JSON - falls back to the extractive answer and says which failure it was.
**Why:** a confident wrong answer is worse than a decline, and a demo that dies on a rate limit
is worse than both. The half of the evaluation this project is strongest at is the refusal
half, so the generative path is not allowed to answer where the evidence is missing, and not
allowed to quote a scrambled line as if it were clean.
**Rejected:** letting the model choose the citation (it can invent a page), letting it answer
without a verbatim quote to check, and making the branch the default.
**Limit:** it is not measured yet. The key sits in the owner's vault and copying it into a
sandbox needs their approval, so the comparison table has one measured row and one empty one.
The harness that fills it is written and runs today, reporting every question as falling back.

## 25. A generated refusal stays on the refusal path

A model asked a question the documents cannot answer may set `decline`, or it may write a
sentence saying the fact is not stated. Both are refusals, so both must produce the same thing:
the standard message, in the question's language, with the channel pointer the extractive path
gives. Otherwise the same refusal arrives in two different shapes depending on which branch
answered, and one of them reads as an answer.

The screen fires only when a reply's whole substance is a statement of absence. A two-part
question answered as "Aya Nasser Salama is the founder; no co-founder is stated" keeps its fact
and is not declined - the site genuinely lists no co-founder, so that sentence is the answer.
`python eval/check_refusal_rule.py` holds both sides of that line.
