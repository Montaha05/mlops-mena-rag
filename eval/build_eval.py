"""Validate the evaluation set against the cleaned corpus and write it out.

Checks, for every in-scope question:
  * the chunk exists;
  * the page is one of the chunk's pages;
  * the evidence span is literally present in the chunk text (so no quote is
    invented);
and for the set as a whole: 20 questions, at least 4 out of scope, at least 4
in Egyptian colloquial Arabic, both Arabic and English present, and every
subject area covered.

Writes eval-questions.md and eval-questions.json next to the corpus.
"""
import collections
import json
import sys

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402  (this import needs the path above)
paths.ensure_importable()
import eval_spec  # noqa: E402

SUBJECTS_REQUIRED = {'statistics', 'team', 'courses and prices',
                     'sessions and dates', 'roadmaps',
                     'book club and paper club', 'FAQ', 'policies'}


def main(chunks_path=None):
    chunks_path = chunks_path or str(paths.CHUNKS)
    chunks = {c['id']: c for c in
              (json.loads(l) for l in open(chunks_path, encoding='utf-8'))}
    problems = []

    for q in eval_spec.QUESTIONS:
        if q['scope'] != 'in':
            continue
        c = chunks.get(q['chunk'])
        if c is None:
            problems.append(f"{q['id']}: chunk {q['chunk']} does not exist")
            continue
        if q['page'] not in c['pages']:
            problems.append(f"{q['id']}: page {q['page']} not in {c['pages']} of {q['chunk']}")
        if not q['span']:
            problems.append(f"{q['id']}: no evidence span")
        elif q['span'] not in c['text']:
            problems.append(f"{q['id']}: span not found in {q['chunk']}:\n    {q['span']!r}")

    for q in eval_spec.QUESTIONS:
        if q['scope'] == 'out' and q['span'] and q['chunk']:
            c = chunks.get(q['chunk'])
            if c is None or q['span'] not in c['text']:
                problems.append(f"{q['id']}: out-of-scope reference span not found in {q['chunk']}")

    counts = collections.Counter(q['scope'] for q in eval_spec.QUESTIONS)
    langs = collections.Counter(q['lang'] for q in eval_spec.QUESTIONS)
    subjects = {q['subject'] for q in eval_spec.QUESTIONS if q['scope'] == 'in'}

    if len(eval_spec.QUESTIONS) != 20:
        problems.append(f'question count is {len(eval_spec.QUESTIONS)}, not 20')
    if counts['out'] < 4:
        problems.append(f"only {counts['out']} out-of-scope questions")
    if langs['ar-EG'] < 4:
        problems.append(f"only {langs['ar-EG']} Egyptian-colloquial questions")
    if not (langs['ar'] + langs['ar-EG']):
        problems.append('no Arabic questions')
    if not langs['en']:
        problems.append('no English questions')
    missing = SUBJECTS_REQUIRED - subjects
    if missing:
        problems.append(f'subjects not covered: {sorted(missing)}')

    if problems:
        print('PROBLEMS')
        for p in problems:
            print(' -', p)
        return 1

    # markdown table
    lines = ['# Evaluation set: 20 questions', '',
             f"in scope: {counts['in']} · out of scope: {counts['out']} · "
             f"Egyptian colloquial: {langs['ar-EG']} · other Arabic: {langs['ar']} · English: {langs['en']}",
             '']
    lines.append('| id | subject | lang | question | expected answer | chunk | page | evidence span | caveat |')
    lines.append('|---|---|---|---|---|---|---|---|---|')

    def cell(s):
        return (s or '').replace('|', '\\|').replace('\n', ' ⏎ ')

    for q in eval_spec.QUESTIONS:
        lines.append('| ' + ' | '.join([
            q['id'], q['subject'], q['lang'], cell(q['question']), cell(q['answer']),
            q['chunk'] or '—', str(q['page']) if q['page'] else '—',
            cell(q['span']) if q['span'] else '—', cell(q['caveat']) if q['caveat'] else '—',
        ]) + ' |')

    lines += ['', '## Questions dropped: the corpus cannot prove an answer', '',
              '| question | why it cannot be answered | closest chunk |', '|---|---|---|']
    for d in eval_spec.DROPPED:
        lines.append(f"| {cell(d['question'])} | {cell(d['why'])} | {d['chunk']} |")

    open(paths.DOC_EVAL_QUESTIONS, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

    out = {
        'source': 'mlops-mena-knowledge-base-messy-4c033b91.pdf',
        'chunks': chunks_path,
        'counts': {'total': len(eval_spec.QUESTIONS), **counts, 'by_language': dict(langs)},
        'questions': eval_spec.QUESTIONS,
        'dropped': eval_spec.DROPPED,
    }
    paths.ensure_dirs()
    with open(paths.EVAL_QUESTIONS, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)

    print(f"OK: {len(eval_spec.QUESTIONS)} questions "
          f"({counts['in']} in scope, {counts['out']} out), "
          f"{langs['ar-EG']} colloquial, {len(eval_spec.DROPPED)} dropped")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
