# Direction-damage audit

Which records the mixed Arabic/Latin order broke beyond reading, which it did not, and how the
answer layer is told about it. The field lives in `clean.jsonl`; the screen that finds
candidates lives in `direction_damage.py`, together with the verdict for every candidate.

## The test

Severity is judged by whether a reader can still rebuild the sentence, not by whether a
Latin word is present:

- **recoverable (not marked)** - every word of the sentence is on the line in an odd order:
  a bracket, a colon or a clause landed one position off. A reader re-reads and gets the
  sentence the page means.
- **unrecoverable (marked)** - the line reads as a fact the page does not state, because a
  quantity and its label were separated by a whole foreign-language run, or a bare quantity
  was left with no unit at all. There is no re-reading that recovers it: you would have to
  guess which number belongs to which word, and guessing is what this project refuses to do.

22 candidates: 2 unrecoverable, 20 recoverable.

## The marked records

| record | page | the line as stored | why it cannot be read |
|---|---|---|---|
| `p10-b07` | 10 | EGP أسابيع × 5 ساعات أسبوعيا، السعر 6:LLMOps: Running LLM Systems in Production كورس | the 6 that belongs to "أسابيع" landed against "السعر", so the line reads "the price 6"; the currency "EGP" opens the line with no amount anywhere on it, and the course name trails "كورس" at the end. A linear read gives a price of 6 EGP, which the page does not say, and the real price is not on the line |
| `p10-b08` | 10 | 5000، فيه labs أسبوعية ومشروع نهائي وشهادة. بيغطي: نشر تطبيق LLM ورا API، الاختيار بين hosted APIs و | the line opens on the bare amount "5000" whose label and currency are on the line above, on the far side of the break in p10-b07. Quoted alone it is a number with no unit |

Both are lines of one broken paragraph: the Arabic duplicate of the LLMOps course entry on
page 10. The page states, in its English twin, "LLM Ops program - 6 weeks, 5 h / week, EGP
5000". The Arabic copy lost the price between the two lines and put the 6 that belongs to
"أسابيع" (weeks) against "السعر" (price).

## The candidates that are not marked

| record | page | signal | why a reader can still recover it |
|---|---|---|---|
| `p02-b02` | 2 | read by eye | an Arabic sentence was set down in the middle of the English one, and "ويشرحها" ends the line with its object missing; the English sentence and the Arabic one both read back by skipping the other |
| `p02-b03` | 2 | line opens on a stranded token | the full stop and the bracket landed before the Arabic phrase; both sentences are readable as printed |
| `p05-b08` | 5 | punctuation on the wrong side | the parentheses around "Aya Nasser" landed one word late; every word of the sentence is in place |
| `p08-b09` | 8 | currency with no amount, line opens on a stranded token | the closing bracket of "(EGP / ج.م / جنيه)" drifted; the three names of the currency are all on the line |
| `p09-b10` | 9 | read by eye | the last word of the Arabic clause ("ML") trails the English sentence about the instructor; the requirement and the instructor are readable |
| `p10-b02` | 10 | punctuation on the wrong side | the colon before the course name drifted one token left; "كورس الـ MLOps Practitioner" is still readable |
| `p10-b03` | 10 | punctuation on the wrong side | the line opens on the tail of the previous line ("إلى Mid"); read with the line above it, the level range is intact |
| `p10-b05` | 10 | number cut off from its unit | the 6 that belongs to "أسابيع" sits before the course name, so the line reads "كورس 6"; the price and the hours are on their own labels and the only unit near the 6 is "أسابيع", so a reader recovers 6 weeks. Wrong-looking, not wrong |
| `p10-b06` | 10 | currency with no amount, line opens on a stranded token | the currency abbreviation came out as "ح.م." (the page means ج.م) and its amount is on the line above; the fact on this line, that applications are open, is readable |
| `p10-b13` | 10 | read by eye | a fragment of the sentence about the series ("AI" (سلسلة") trails the line; the course name, the session count and the date are intact |
| `p12-b09` | 12 | punctuation on the wrong side | the clause order is broken ("backend: ... لو شغال .GitHub Actions"), but every element of the recommendation is on the line |
| `p12-b10` | 12 | punctuation on the wrong side | same break as p12-b09: "ML لو أنت" opens the line and the recommendation closes it; the roadmap name and its duration survive |
| `p12-b11` | 12 | read by eye | "(junior/mid) شغال engineer" came out in reverse; the roadmap name and the 2–3 specialisations are readable |
| `p12-b12` | 12 | line opens on a stranded token | a continuation fragment of the list above, opening on a stray full stop; the three tool names are all there |
| `p13-b22` | 13 | punctuation on the wrong side | the colon and the bracket before "(FAQ)" drifted; the sentence about the recordings reads as printed |
| `p14-b25` | 14 | clause head left at the line end, punctuation on the wrong side | the period landed before "production" and "إحنا" ends the line; the sentence continues on the next record and reads back together |
| `p15-b03` | 15 | punctuation on the wrong side | the year and "Presenter: Eng." were moved behind the Arabic clause; the book, the author, the presenter and the language are all there |
| `p17-b08` | 17 | punctuation on the wrong side | the colon before "self-paced" drifted; the refund condition is readable as printed |
| `p18-b08` | 18 | read by eye | the Arabic half of the deadline line is cut mid-clause ("الساعة 7"); the English half states the whole fact and is complete |
| `p18-b09` | 18 | read by eye | the rest of that Arabic clause, opening on a dash and closing a bracket that has no opening on this line; the English half is unaffected |

The boundary case is `p10-b05`, the FDE line in the same paragraph as the two marked ones:
its 6 also sits before the course name instead of before "أسابيع". It stays unmarked because
the line still yields the right facts - the price is on its own label ("السعر 5000") and the
only unit near the 6 is "أسابيع" - so a reader recovers 6 weeks. It looks wrong; it does not
read wrong. If that judgement is too generous, it is the one line to move.

## What the marks do downstream

1. `chunker.py` carries the mark into the chunk: `direction_damaged` lists the marked record
   ids, and `doubt` gains a `direction damage` entry with the reason, next to the reversed
   numerals and the ambiguous dates. `line_records` says which record every line of the chunk
   came from, so a quoted window can be traced to the line it rests on.
2. `answer.py` will not present a damaged line as clean evidence. If the best window rests on a
   marked line, it looks for an undamaged window in the same chunk that passes the same gate,
   carries every quantity the damaged one carries and shares a distinctive term with it, and
   quotes that instead. If there is none, it answers from the damaged line and says so in
   `evidence_damaged` and `damage_note`.
   On this corpus the second path is the one that runs. The only clean twin of the two marked
   lines is the English line "LLM Ops program - 6 weeks, 5 h / week, EGP 5000", and it fails the
   anchor rule for an Arabic question, so it is not swapped in and the answer carries the note.

## The decisions this needed

- **The mark is a verdict, the screen is a lead.** The screen reads tokens, and some breaks are
  only visible when the line is read as a sentence, so seven candidates were found by eye and
  carry a verdict without a screen signal. `--check` fails when the screen finds a signal in a
  record with no verdict, so a re-extraction cannot quietly change what is marked.
- **Only the unrecoverable class is marked.** Marking the recoverable class too would put a
  damage warning on ~20 records, most of them a misplaced bracket, and the warning would stop
  meaning anything.
- **Nothing is rewritten.** The marked text is exactly as the extraction left it. The mark says
  "do not quote this as clean"; it never says what the line should have said.
- **The reversed numerals stay a separate class.** `p08-b07` ("2-1" for 1-2) and `p11-b06`
  ("5-3", "15-10") are numerals drawn backwards inside a line that is otherwise in order. They
  are already flagged as `numeral_flags`, and they are not direction damage.
- **The replacement has to be the same fact, and the gate has to agree.** A relaxation was tried
  and rejected: with the anchor and coverage rules waived for the replacement, the guard was
  "same chunk, same quantities, one shared term" - and an FDE question was answered with the
  LLMOps line, because both courses are 6 weeks at 5 h a week in EGP. So the replacement must
  pass the same gate as any other window. The cost is that a cross-language twin is never
  swapped in: for an Arabic question the English line fails the anchor rule, and the answer
  falls back to the damaged line with the note. Getting the swap to fire across languages needs
  a same-fact test stronger than quantities and a shared term, which this pipeline does not have
  yet.
- **One gap found here and fixed elsewhere:** `p10-b04` stored the pass mark as "08٪" (the page
  means 80%) with no numeral flag on it. It is a reversed numeral, not direction damage, so it
  went to `numeral_corrections.py` as a ninth correction with its proof (decisions #19), not to
  the mark this file is about.
