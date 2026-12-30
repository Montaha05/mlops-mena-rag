#!/usr/bin/env python3
"""Measure the generative branch against the extractive one, on the same questions.

    python eval/evaluate_llm.py --key-file /path/to/key [--resume]

`--resume` keeps the rows already measured in eval/results/llm-rows.jsonl and
runs only the questions still missing, so a run can be split across calls; the
table always covers everything measured so far and says how much that is.

Same 20 questions, same keys, same grading rule as `evaluate_answers.py`: an
in-scope question passes only if the text the system stands behind contains every
key for it, and an out-of-scope question passes only if the system declined.

The generative branch stands behind two things: the prose it wrote and the span it
cited. It is graded on both together, and separately on the span alone, so the
stricter number is on the record too. Anything the generative branch cannot do -
no key, a rejected key, a quota, a rate limit, a network failure, a quote that is
not in the passage it cites - falls back to the extractive answer, and the row
says which questions ran on the fallback.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402

paths.ensure_importable()

import eval_spec  # noqa: E402
from answer import Extractive, Generative  # noqa: E402
from evaluate_answers import grade, norm  # noqa: E402


def verdict(q, out, text):
    """The grading rule, applied to whatever text the branch stands behind."""
    if q['scope'] == 'out':
        return 'PASS' if out['status'] == 'declined' else 'FAIL'
    if out['status'] == 'declined':
        return 'FAIL'
    body = norm(text)
    return 'PASS' if all(norm(k) in body for k in eval_spec_keys(q)) else 'FAIL'


def eval_spec_keys(q):
    import answer_keys
    return answer_keys.KEYS.get(q['id'], [])


def summarise(rows):
    ins = [r for r in rows if r['scope'] == 'in']
    out = [r for r in rows if r['scope'] == 'out']
    return {
        'in_scope': f"{sum(1 for r in ins if r['verdict'] == 'PASS')}/{len(ins)}",
        'out_scope': f"{sum(1 for r in out if r['verdict'] == 'PASS')}/{len(out)}",
        'total': f"{sum(1 for r in rows if r['verdict'] == 'PASS')}/{len(rows)}",
    }


def main(argv):
    key_file = None
    for i, arg in enumerate(argv):
        if arg.startswith('--key-file='):
            key_file = arg.split('=', 1)[1]
        elif arg == '--key-file' and i + 1 < len(argv):
            key_file = argv[i + 1]
    resume = '--resume' in argv
    extractive = Extractive()
    generative = Generative(key_file=key_file)

    partial = paths.RESULTS / 'llm-rows.jsonl'
    paths.ensure_dirs()
    if not resume:
        partial.write_text('', encoding='utf-8')

    def run(q):
        base = extractive.answer(q['question'], 0.5, 1)
        gen = generative.answer(q['question'])
        body = ((gen.get('answer') or '') + '\n' + (gen.get('quote') or '')).strip()
        row = {
            'id': q['id'], 'scope': q['scope'], 'lang': q['lang'],
            'extractive': base['status'],
            'extractive_verdict': grade(q, base)[0],
            'generative': gen['status'],
            'generative_verdict': verdict(q, gen, body),
            'generative_span_verdict': verdict(q, gen, gen.get('quote') or ''),
            'llm': gen.get('llm'),
            'answer': gen.get('answer'),
            'quote': gen.get('quote'),
            'chunk': gen.get('chunk'),
            'section': gen.get('section'),
            'pages': gen.get('pages'),
            'damaged': gen.get('evidence_damaged'),
        }
        print(f"  {row['id']} {row['generative']:9s} {row['generative_verdict']}",
              file=sys.stderr, flush=True)
        return row

    rows = []
    if resume and partial.exists():
        rows = [json.loads(line) for line in partial.read_text(encoding='utf-8').splitlines()
                if line.strip()]
    done = {r['id'] for r in rows}
    order = [q['id'] for q in eval_spec.QUESTIONS]
    for q in eval_spec.QUESTIONS:
        if q['id'] in done:
            continue
        rows.append(run(q))
        rows.sort(key=lambda r: order.index(r['id']))
        partial.write_text(
            ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')

    if len(rows) < len(eval_spec.QUESTIONS):
        print(f'measured {len(rows)}/{len(eval_spec.QUESTIONS)} questions so far; '
              f'run again with --resume for the rest', file=sys.stderr)

    ext = [{'scope': r['scope'], 'verdict': r['extractive_verdict']} for r in rows]
    gen = [{'scope': r['scope'], 'verdict': r['generative_verdict']} for r in rows]
    span = [{'scope': r['scope'], 'verdict': r['generative_span_verdict']} for r in rows]
    summary = {'extractive': summarise(ext), 'generative': summarise(gen),
               'generative_span_only': summarise(span)}

    print('branch                        in scope   out of scope   total')
    for name, block in (('extractive (no LLM)', summary['extractive']),
                        ('generative (LLM)', summary['generative']),
                        ('generative, cited span only', summary['generative_span_only'])):
        print(f'{name:30s} {block["in_scope"]:>9s} {block["out_scope"]:>13s} '
              f'{block["total"]:>7s}')

    fixed = [r['id'] for r in rows if r['scope'] == 'in'
             and r['extractive_verdict'] == 'FAIL' and r['generative_verdict'] == 'PASS']
    still = [r['id'] for r in rows if r['scope'] == 'in'
             and r['extractive_verdict'] == 'FAIL' and r['generative_verdict'] == 'FAIL']
    broke = [r['id'] for r in rows if r['scope'] == 'in'
             and r['extractive_verdict'] == 'PASS' and r['generative_verdict'] == 'FAIL']
    answered_out = [r['id'] for r in rows if r['scope'] == 'out'
                    and r['extractive'] == 'declined' and r['generative'] != 'declined']
    fell_back = [r['id'] for r in rows if (r['llm'] or {}).get('fell_back_to')]

    print(f'\nfixed in-scope failures: {fixed or "none"}')
    print(f'still failing: {still or "none"}')
    print(f'regressed from pass: {broke or "none"}')
    print(f'answered where the extractive path declined (out of scope): {answered_out or "none"}')
    print(f'ran on the extractive fallback: {fell_back or "none"}')

    paths.ensure_dirs()
    payload = {'key_file_used': bool(key_file), 'summary': summary, 'rows': rows,
               'fixed': fixed, 'still_failing': still, 'regressed': broke,
               'answered_out_of_scope': answered_out, 'fell_back': fell_back}
    (paths.RESULTS / 'llm-comparison.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')

    lines = ['# Extractive vs generative, on the same 20 questions', '',
             '| branch | in scope | out of scope | total |', '|---|---|---|---|']
    for name, block in (('extractive (no LLM)', summary['extractive']),
                        ('generative (LLM)', summary['generative']),
                        ('generative, cited span only', summary['generative_span_only'])):
        lines.append(f'| {name} | {block["in_scope"]} | {block["out_scope"]} | {block["total"]} |')
    lines += ['', f"Fixed: {', '.join(fixed) or 'none'}",
              f"Still failing: {', '.join(still) or 'none'}",
              f"Regressed: {', '.join(broke) or 'none'}",
              f"Answered where the extractive path declined: {', '.join(answered_out) or 'none'}",
              f"Ran on the fallback: {', '.join(fell_back) or 'none'}", '',
              '| q | scope | extractive | generative | llm | answer |',
              '|---|---|---|---|---|---|']
    for r in rows:
        answer = (r['answer'] or r['quote'] or '').replace('\n', ' ').replace('|', '\\|')[:90]
        lines.append(f"| {r['id']} | {r['scope']} | {r['extractive_verdict']} | "
                     f"{r['generative_verdict']} | {(r['llm'] or {}).get('status', '—')} | {answer} |")
    (paths.RESULTS / 'llm-comparison.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f"\nwritten: {paths.RESULTS / 'llm-comparison.json'} and .md")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
