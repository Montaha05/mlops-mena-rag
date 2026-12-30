"""Run the extractive answerer over all 20 questions and grade it.

Grading rule, stated once and applied to every question:
  in scope  - passes only if the system answered AND the quoted passage
              contains every key string for that question (answer_keys.py),
              after normalising case, commas, dashes and Arabic-Indic digits;
  out of scope - passes only if the system declined.

Also reports the leave-one-out accuracy of the confidence threshold, because
the threshold was chosen on this set: for each question, the threshold is
picked on the other 19 and applied to it.
"""
import json
import re

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402  (this import needs the path above)
paths.ensure_importable()
import answer_keys  # noqa: E402
import eval_spec  # noqa: E402
from answer import Extractive  # noqa: E402


def norm(s):
    s = s.lower()
    s = s.translate({ord(c): str(i) for i, c in enumerate('٠١٢٣٤٥٦٧٨٩')})
    s = s.replace('–', '-').replace('—', '-').replace('−', '-')
    s = s.replace(',', '').replace('،', '')
    return re.sub(r'\s+', ' ', s)


def grade(q, out):
    if q['scope'] == 'out':
        return ('PASS', 'declined') if out['status'] == 'declined' else ('FAIL', 'answered an out-of-scope question')
    if out['status'] == 'declined':
        return 'FAIL', 'declined an answerable question'
    quote = norm(out['quote'])
    missing = [k for k in answer_keys.KEYS[q['id']] if norm(k) not in quote]
    if missing:
        return 'FAIL', f'quote lacks {missing}'
    return 'PASS', 'quoted the fact'


def run(threshold, ex=None):
    ex = ex or Extractive()
    rows = []
    for q in eval_spec.QUESTIONS:
        out = ex.answer(q['question'], min_coverage=threshold)
        verdict, why = grade(q, out)
        rows.append({'id': q['id'], 'scope': q['scope'], 'lang': q['lang'],
                     'status': out['status'], 'verdict': verdict, 'why': why,
                     'coverage': out.get('coverage', out.get('best_coverage')),
                     'chunk': out.get('chunk') or out.get('closest_chunk'),
                     'section': out.get('section'),
                     'pages': out.get('pages'),
                     'quote': out.get('quote') or out.get('closest'),
                     'message': out.get('message')})
    return rows


def main():
    rows = run(0.5)
    passed = sum(1 for r in rows if r['verdict'] == 'PASS')
    print(f'questions: {len(rows)} · pass {passed}/{len(rows)}\n')
    print(f"{'q':4s} {'scope':5s} {'lang':6s} {'status':9s} {'cov':>5s} {'verdict':7s} why")
    for r in rows:
        cov = f"{r['coverage']:.2f}" if r['coverage'] is not None else '  - '
        print(f"{r['id']:4s} {r['scope']:5s} {r['lang']:6s} {r['status']:9s} {cov:>5s} "
              f"{r['verdict']:7s} {r['why'][:60]}")

    print('\n--- leave-one-out on the coverage threshold ---')
    ex = Extractive()
    cached = [(q, ex.best(q['question'])) for q in eval_spec.QUESTIONS]

    def passes(q, b, t):
        out = ex.gate(q['question'], b, min_coverage=t)
        return grade(q, out)[0] == 'PASS'

    grid = [round(x * 0.05, 2) for x in range(4, 19)]
    loo_pass = 0
    chosen = []
    for i, (q, b) in enumerate(cached):
        best_t, best_n = None, -1
        for t in grid:
            n = sum(passes(o, ob, t) for j, (o, ob) in enumerate(cached) if j != i)
            if n > best_n:
                best_t, best_n = t, n
        loo_pass += passes(q, b, best_t)
        chosen.append(best_t)
    print(f'leave-one-out pass rate: {loo_pass}/{len(eval_spec.QUESTIONS)}')
    print(f'thresholds chosen in the folds: {sorted(set(chosen))}')

    paths.ensure_dirs()
    with open(paths.RESULTS_JSON, 'w', encoding='utf-8') as fh:
        json.dump({'threshold': 0.5, 'rows': rows,
                   'pass': passed, 'total': len(rows),
                   'loo_pass': loo_pass}, fh, ensure_ascii=False, indent=2)

    lines = ['# Extractive (no-LLM) answers: pass/fail', '',
             f'pass {passed}/{len(rows)} at coverage threshold 0.5; '
             f'leave-one-out {loo_pass}/{len(rows)}', '',
             '| q | scope | lang | status | coverage | verdict | why | section | pages | quote |',
             '|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        quote = (r['quote'] or '').replace('\n', ' / ').replace('|', '\\|')[:160]
        lines.append(f"| {r['id']} | {r['scope']} | {r['lang']} | {r['status']} | "
                     f"{r['coverage']} | {r['verdict']} | {r['why']} | "
                     f"{(r['section'] or '—')[:40]} | {r['pages'] or '—'} | {quote} |")
    open(paths.RESULTS_MD, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    open(paths.DOC_ANSWER_RESULTS, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    return 0


_EX = None


if __name__ == '__main__':
    main()
