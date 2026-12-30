"""Find the records whose line the mixed-direction damage has broken.

The extraction puts Arabic back into reading order word by word (decisions #3).
Where a line mixes Arabic with a Latin run, that word-by-word reversal can park
a word on the wrong side of the Latin run. Two outcomes are possible:

  recoverable   the words are all there, in an odd order, and a reader can
                still rebuild the sentence: a bracket, a colon or a clause
                landed one position off;
  unrecoverable a reader cannot rebuild it without inventing the link between a
                quantity and its label: the line reads as a fact the page does
                not state ("السعر 6" when the page means 6 weeks and a price of
                5000), or a bare quantity is left with no unit at all.

Only the second kind is marked. The mark says the line cannot be quoted as
clean evidence; it does not say what the line should have said, and nothing in
this file rewrites the text. Inventing a reading is the one thing this project
refuses to do.

The screen below is a *screening* step, not the verdict. It surfaces every
record with a direction-damage signal; the verdict table says, per record,
whether a reader can recover the line. `--check` fails when the screen finds a
signal in a record the table does not mention, so a re-extraction cannot
quietly change what is marked.

    python direction_damage.py --audit      # every candidate, with its verdict
    python direction_damage.py --apply      # write the field into clean.jsonl
    python direction_damage.py --check      # screen and table agree?
"""
import json
import re
import sys

import paths

ARABIC = re.compile(r'[\u0600-\u06FF]')
LATIN = re.compile(r'[A-Za-z]')
DIGIT = re.compile(r'[\d\u0660-\u0669\u06F0-\u06F9]')

# Words that name a quantity. A number that has drifted away from one of these
# is the failure mode this module is about.
LABELS = set('''
السعر سعر بكام ثمن جنيه شهور شهر أسابيع اسابيع أسبوع اسبوع ساعات ساعة يوم أيام ايام
دقائق دقيقة درس دروس فيديو طالب طلاب مسجلين متابعين مشتركين سيشن سيشنز مشاهدة ٪ %
'''.split())

CURRENCY = {'EGP', 'USD', 'EUR', 'GBP', 'ج.م', 'ح.م', 'جنيه', 'ريال', '$', '€'}

# A line that ends on one of these has lost the word the clause needed first.
CLAUSE_HEADS = {'كورس', 'إحنا', 'احنا', 'لو', 'من', 'في', 'موديل', 'جزء', 'أول'}


def _kind(token):
    if DIGIT.search(token):
        return 'digit'
    if ARABIC.search(token):
        return 'arabic'
    if LATIN.search(token):
        return 'latin'
    return 'punct'


def _clean(token):
    return token.strip('،,.():؛؟!"«»[]')


def signals(record):
    """Every direction-damage signal in one record, with the text that shows it."""
    found = []
    if record.get('role') in ('heading', 'subheading'):
        return found
    for line_no, line in enumerate(record['text'].split('\n')):
        tokens = line.split()
        if not tokens:
            continue
        table = '|' in line
        has_arabic = any(_kind(t) == 'arabic' for t in tokens)
        if not has_arabic:
            continue

        # A. a full stop or colon sitting on the wrong side of a script change
        for i, tok in enumerate(tokens):
            if i and re.match(r'^[.:][A-Za-z(]', tok) and _kind(tokens[i - 1]) == 'arabic':
                found.append({'signal': 'punctuation on the wrong side', 'line': line_no,
                              'text': ' '.join(tokens[max(0, i - 2):i + 2])})
                break

        if not table:
            # B. a number separated from its own unit by a whole Latin run
            for i, tok in enumerate(tokens):
                if _kind(tok) != 'digit':
                    continue
                for j in range(i + 1, min(i + 9, len(tokens))):
                    if _kind(tokens[j]) == 'arabic' and _clean(tokens[j]) in LABELS:
                        between = [_kind(tokens[k]) for k in range(i + 1, j)]
                        if between.count('latin') >= 2 and 'arabic' not in between:
                            found.append({'signal': 'number cut off from its unit',
                                          'line': line_no,
                                          'text': ' '.join(tokens[max(0, i - 2):j + 1])})
                        break
                    if _kind(tokens[j]) == 'arabic':
                        break

            # C. a line that opens on a token no sentence can open on
            first = tokens[0]
            opens_stranded = (
                _clean(first) in CURRENCY
                or (_kind(first) == 'digit' and first.endswith('،'))
                or re.match(r'^[.:][A-Za-z(]', first) is not None)
            if opens_stranded:
                found.append({'signal': 'line opens on a stranded token', 'line': line_no,
                              'text': ' '.join(tokens[:4])})

            # D. the word the clause needed first left at the end of the line
            if (_kind(tokens[-1]) == 'arabic' and _clean(tokens[-1]) in CLAUSE_HEADS
                    and len(tokens) > 3
                    and any(_kind(t) == 'latin' for t in tokens[-4:-1])):
                found.append({'signal': 'clause head left at the line end', 'line': line_no,
                              'text': ' '.join(tokens[-4:])})

            # E. a currency with no amount on the same line
            if (any(_clean(t) in CURRENCY for t in tokens)
                    and not any(_kind(t) == 'digit' for t in tokens)):
                found.append({'signal': 'currency with no amount', 'line': line_no,
                              'text': ' '.join(tokens[:5])})
    return found


# --------------------------------------------------------------------------
# The verdicts. One entry per candidate record. `severe` means the line cannot
# be read as printed: the reading it gives is a fact the page does not state.
# `mild` means the words are all there in an odd order and a reader can rebuild
# the sentence, so it is not marked.
#
# The screen is not complete: it reads tokens, and some breaks are only visible
# when the line is read as a sentence. Records in EYE_FOUND carry a verdict
# without a screen signal, so the audit covers them too.
EYE_FOUND = {'p02-b02', 'p09-b10', 'p10-b06', 'p10-b13', 'p12-b11', 'p18-b08', 'p18-b09'}

VERDICTS = {
    'p02-b03': ('mild', 'the full stop and the bracket landed before the Arabic phrase; '
                        'both sentences are readable as printed'),
    'p05-b08': ('mild', 'the parentheses around "Aya Nasser" landed one word late; '
                        'every word of the sentence is in place'),
    'p08-b09': ('mild', 'the closing bracket of "(EGP / ج.م / جنيه)" drifted; '
                        'the three names of the currency are all on the line'),
    'p10-b02': ('mild', 'the colon before the course name drifted one token left; '
                        '"كورس الـ MLOps Practitioner" is still readable'),
    'p10-b03': ('mild', 'the line opens on the tail of the previous line ("إلى Mid"); '
                        'read with the line above it, the level range is intact'),
    'p10-b05': ('mild', 'the 6 that belongs to "أسابيع" sits before the course name, so the '
                        'line reads "كورس 6"; the price and the hours are on their own '
                        'labels and the only unit near the 6 is "أسابيع", so a reader '
                        'recovers 6 weeks. Wrong-looking, not wrong'),
    'p10-b07': ('severe', 'the 6 that belongs to "أسابيع" landed against "السعر", so the line '
                          'reads "the price 6"; the currency "EGP" opens the line with no '
                          'amount anywhere on it, and the course name trails "كورس" at the '
                          'end. A linear read gives a price of 6 EGP, which the page does '
                          'not say, and the real price is not on the line'),
    'p10-b08': ('severe', 'the line opens on the bare amount "5000" whose label and currency '
                          'are on the line above, on the far side of the break in p10-b07. '
                          'Quoted alone it is a number with no unit'),
    'p10-b06': ('mild', 'the currency abbreviation came out as "ح.م." (the page means ج.م) and '
                        'its amount is on the line above; the fact on this line, that '
                        'applications are open, is readable'),
    'p10-b13': ('mild', 'a fragment of the sentence about the series ("AI" (سلسلة") trails the '
                        'line; the course name, the session count and the date are intact'),
    'p12-b09': ('mild', 'the clause order is broken ("backend: ... لو شغال .GitHub Actions"), '
                        'but every element of the recommendation is on the line'),
    'p12-b10': ('mild', 'same break as p12-b09: "ML لو أنت" opens the line and the '
                        'recommendation closes it; the roadmap name and its duration survive'),
    'p12-b11': ('mild', '"(junior/mid) شغال engineer" came out in reverse; the roadmap name '
                        'and the 2–3 specialisations are readable'),
    'p12-b12': ('mild', 'a continuation fragment of the list above, opening on a stray full '
                        'stop; the three tool names are all there'),
    'p13-b22': ('mild', 'the colon and the bracket before "(FAQ)" drifted; the sentence '
                        'about the recordings reads as printed'),
    'p14-b25': ('mild', 'the period landed before "production" and "إحنا" ends the line; the '
                        'sentence continues on the next record and reads back together'),
    'p15-b03': ('mild', 'the year and "Presenter: Eng." were moved behind the Arabic clause; '
                        'the book, the author, the presenter and the language are all there'),
    'p17-b08': ('mild', 'the colon before "self-paced" drifted; the refund condition is '
                        'readable as printed'),
    'p02-b02': ('mild', 'an Arabic sentence was set down in the middle of the English one, and '
                        '"ويشرحها" ends the line with its object missing; the English sentence '
                        'and the Arabic one both read back by skipping the other'),
    'p09-b10': ('mild', 'the last word of the Arabic clause ("ML") trails the English sentence '
                        'about the instructor; the requirement and the instructor are readable'),
    'p18-b08': ('mild', 'the Arabic half of the deadline line is cut mid-clause ("الساعة 7"); '
                        'the English half states the whole fact and is complete'),
    'p18-b09': ('mild', 'the rest of that Arabic clause, opening on a dash and closing a bracket '
                        'that has no opening on this line; the English half is unaffected'),
}

SEVERE = sorted(r for r, (level, _) in VERDICTS.items() if level == 'severe')


def annotate(records):
    """Put the mark on every record: false for clean, true for unrecoverable.

    Only the verdict decides. The screen is not consulted here on purpose: a
    signal is a reason to look, and a mark is a judgement about whether the
    line can be read.
    """
    for record in records:
        record['direction_damaged'] = record['id'] in SEVERE
        if record['direction_damaged']:
            record['direction_damage_note'] = VERDICTS[record['id']][1]
            record['direction_damage_signals'] = signals(record)
    return records


def audit(records):
    """Every candidate the screen or the eye found, with the verdict for it."""
    rows = []
    for record in records:
        sig = signals(record)
        if not sig and record['id'] not in EYE_FOUND:
            continue
        level, why = VERDICTS.get(record['id'], ('unreviewed', ''))
        rows.append({'id': record['id'], 'page': record['page'], 'lang': record['lang'],
                     'level': level, 'why': why, 'signals': sig,
                     'found_by': 'screen' if sig else 'eye',
                     'text': record['text'].replace('\n', ' ⏎ ')})
    return rows


def check(records):
    """The screen and the verdict table must agree, in the direction that matters."""
    problems = []
    screened = {r['id'] for r in records if signals(r)}
    for rid in sorted(screened - set(VERDICTS)):
        problems.append(f'{rid}: the screen finds a signal and no verdict is recorded')
    for rid in sorted(SEVERE):
        rec = next((r for r in records if r['id'] == rid), None)
        if rec is None:
            problems.append(f'{rid}: marked severe but not in the corpus')
        elif not rec.get('direction_damaged'):
            problems.append(f'{rid}: verdict says severe but the record is not marked')
    for rec in records:
        if rec.get('direction_damaged') and rec['id'] not in SEVERE:
            problems.append(f"{rec['id']}: marked in the corpus but not severe in the table")
    return problems


def main(argv):
    path = str(paths.CLEAN)
    mode = argv[1] if len(argv) > 1 else '--audit'
    if mode in ('--apply', '--check', '--audit') and len(argv) > 2:
        path = argv[2]
    records = [json.loads(l) for l in open(path, encoding='utf-8')]

    if mode == '--audit':
        rows = audit(records)
        print(f'{len(rows)} candidate record(s), {len(SEVERE)} unrecoverable, '
              f'{len(rows) - len(SEVERE)} recoverable\n')
        for row in rows:
            print(f"{row['id']} p{row['page']} {row['lang']:5} {row['level'].upper():10} "
                  f"[{row['found_by']}] "
                  f"{', '.join(sorted({s['signal'] for s in row['signals']})) or '—'}")
            print(f"    text: {row['text'][:150]}")
            for s in row['signals']:
                print(f"    {s['signal']}: {s['text'][:110]}")
            if row['why']:
                print(f"    why: {row['why'][:220]}")
            print()
        return 0

    if mode == '--apply':
        annotate(records)
        with open(path, 'w', encoding='utf-8') as fh:
            for r in records:
                fh.write(json.dumps(r, ensure_ascii=False) + '\n')
        print(f'marked {sum(1 for r in records if r["direction_damaged"])} of '
              f'{len(records)} records in {path}: {", ".join(SEVERE)}')
        return 0

    if mode == '--check':
        problems = check(records)
        if problems:
            print('PROBLEMS')
            for p in problems:
                print(' -', p)
            return 1
        print(f'OK: {len(VERDICTS)} verdicts ({len(EYE_FOUND)} found by eye, '
              f'{len(VERDICTS) - len(EYE_FOUND)} by the screen), {len(SEVERE)} severe, '
              f'{sum(1 for r in records if r.get("direction_damaged"))} marked in {path}')
        return 0

    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
