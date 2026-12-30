#!/usr/bin/env python3
"""Write the 20-question table in docs/evaluation.md from the evaluation's own output.

The README's table must not be typed by hand: it would drift from the score the
moment a question changes. This script reads `answer-results.json` - the file
`evaluate_answers.py` writes - and replaces everything between the two markers in
README.md. Run it after `python evaluate_answers.py`:

    python evaluate_answers.py && python build_readme_table.py

The table is written in place; nothing else in the README is touched.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402  (this import needs the path above)
paths.ensure_importable()
import json  # noqa: E402
import sys  # noqa: E402

BEGIN = '<!-- BEGIN EVAL TABLE -->'
END = '<!-- END EVAL TABLE -->'
README = paths.ROOT / 'docs' / 'evaluation.md'
RESULTS = paths.RESULTS_JSON


def cell(value, width=None):
    text = '' if value is None else str(value)
    text = text.replace('|', '\\|').replace('\n', ' / ').strip()
    if width and len(text) > width:
        text = text[:width - 1].rstrip() + '…'
    return text


QUESTIONS = paths.ROOT / 'data' / 'eval-questions.json'


def question_index():
    """The question as asked and the answer the corpus supports, by id.

    The brief asks the README table to carry the expected answer beside the bot's
    answer and the verdict. Both come from the question set that the evaluation
    itself reads, so they cannot drift from it either."""
    data = json.loads(QUESTIONS.read_text(encoding='utf-8'))
    return {q['id']: q for q in data['questions']}


def bot_answer(row):
    if row['status'] == 'answered':
        return row.get('quote') or ''
    return row.get('message') or row.get('why') or 'declined'


def build(rows, summary):
    in_scope = [r for r in rows if r['scope'] == 'in']
    out_scope = [r for r in rows if r['scope'] == 'out']
    lines = [
        f"pass {summary['pass']}/{summary['total']} · "
        f"in scope {sum(1 for r in in_scope if r['verdict'] == 'PASS')}/{len(in_scope)} · "
        f"out of scope {sum(1 for r in out_scope if r['verdict'] == 'PASS')}/{len(out_scope)} · "
        f"leave-one-out {summary['loo_pass']}/{summary['total']}",
        '',
        '| q | scope | lang | question | expected answer | bot answer | verdict |',
        '|---|---|---|---|---|---|---|',
    ]
    index = question_index()
    for r in rows:
        q = index.get(r['id'], {})
        lines.append('| ' + ' | '.join([
            r['id'], r['scope'], r['lang'],
            cell(q.get('question'), 58),
            cell(q.get('answer'), 58),
            cell(bot_answer(r), 58),
            r['verdict'],
        ]) + ' |')
    lines.append('')
    lines.append('Full text of every answer, the chunk it came from and the reason for each '
                 'verdict: `docs/answer-results.md`.')
    return '\n'.join(lines)


def main():
    if not RESULTS.exists():
        print(f'{RESULTS.name} is missing: run python evaluate_answers.py first')
        return 1
    data = json.loads(RESULTS.read_text(encoding='utf-8'))
    table = build(data['rows'], data)
    text = README.read_text(encoding='utf-8')
    if BEGIN not in text or END not in text:
        print(f'docs/evaluation.md has no {BEGIN} … {END} block to fill')
        return 1
    start = text.index(BEGIN) + len(BEGIN)
    stop = text.index(END)
    new = text[:start] + '\n' + table + '\n' + text[stop:]
    README.write_text(new, encoding='utf-8')
    print(f'docs/evaluation.md: wrote {len(data["rows"])} rows from {RESULTS.name} '
          f'({data["pass"]}/{data["total"]} pass)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
