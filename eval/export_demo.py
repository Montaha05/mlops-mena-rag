#!/usr/bin/env python3
"""Rebuild the page's payload from the corpus and the evaluation spec.

The page loads two generated files and nothing else of its own:

  demo/data.js      the 50 chunks - text, section, page, roles, and which lines
                    the extraction marked as direction-damaged - from
                    data/clean-chunks.jsonl joined with data/clean.jsonl;
  demo/eval-set.js  the 20 questions and their answer keys, so demo/parity.js
                    can grade the page with the same rule as the Python, from
                    data/eval-questions.json's source of truth (eval/eval_spec.py
                    and eval/answer_keys.py).

Run it after anything that changes the corpus or the question set:

    python eval/export_demo.py

It is deterministic: same inputs, same bytes. `--check` writes nothing and exits
non-zero if the committed files differ from what it would write, which is what
keeps the page from serving a corpus the repository no longer has.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402  (this import needs the path above)
paths.ensure_importable()

import answer_keys  # noqa: E402
import eval_spec  # noqa: E402

SOURCE = 'mlops-mena-knowledge-base-messy.pdf'


def data_js():
    """The corpus as the page wants it: the text plus the marks it must show."""
    records = {}
    for line in open(paths.CLEAN, encoding='utf-8'):
        record = json.loads(line)
        records[record['id']] = record
    chunks = []
    for line in open(paths.CHUNKS, encoding='utf-8'):
        chunk = json.loads(line)
        lines = chunk['text'].split('\n')
        line_records = chunk.get('line_records') or [None] * len(lines)
        damaged = [i for i, (_, rid) in enumerate(zip(lines, line_records))
                   if rid and records.get(rid, {}).get('direction_damaged')]
        chunks.append({
            'id': chunk['id'],
            'section': chunk['section'],
            'pages': chunk['pages'],
            'roles': chunk['roles'],
            'text': chunk['text'],
            'damagedLines': damaged,
        })
    payload = {'source': SOURCE, 'chunks': chunks}
    return 'window.RAG_DATA = ' + json.dumps(payload, ensure_ascii=False,
                                             separators=(',', ':')) + ';\n'


def eval_set_js():
    """The questions and their keys, for the parity harness."""
    questions = []
    for q in eval_spec.QUESTIONS:
        questions.append({
            'id': q['id'],
            'scope': q['scope'],
            'lang': q['lang'],
            'question': q['question'],
            'chunk': q['chunk'],
            'page': q['page'],
            'keys': answer_keys.KEYS.get(q['id'], []),
        })
    payload = {'questions': questions}
    return 'window.EVAL_SET = ' + json.dumps(payload, ensure_ascii=False,
                                             separators=(',', ':')) + ';\n'


TARGETS = {'data.js': data_js, 'eval-set.js': eval_set_js}


def main(argv):
    check = '--check' in argv
    stale = []
    for name, build in TARGETS.items():
        target = paths.DEMO / name
        text = build()
        current = target.read_text(encoding='utf-8') if target.exists() else None
        if current == text:
            print(f'demo/{name}: up to date ({len(text.encode())} bytes)')
            continue
        if check:
            stale.append(name)
            print(f'demo/{name}: DIFFERS from what the corpus produces')
            continue
        target.write_text(text, encoding='utf-8')
        print(f'demo/{name}: written ({len(text.encode())} bytes)')
    if stale:
        print('\nThe committed demo payload is stale. Run: python eval/export_demo.py')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
