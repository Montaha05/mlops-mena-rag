"""Measure retrieval against the 16 in-scope evaluation questions.

Two gold definitions:
  strict  - the one chunk the question names;
  any     - any chunk that carries the fact (the named one, or a duplicate that
            states the same thing, verified in eval_spec as also_ok).

Reports recall@1/3/5 and MRR for dense-only, BM25-only and the hybrid, per
language group, with per-question ranks and query latency.
"""
import json
import statistics
import time

import numpy as np

import eval_spec
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402  (this import needs the path above)
paths.ensure_importable()
from retrieval import Retriever  # noqa: E402

METHODS = ('dense', 'bm25', 'hybrid')


def metrics(ranks):
    n = len(ranks)
    return {'recall@1': sum(1 for r in ranks if r <= 1) / n,
            'recall@3': sum(1 for r in ranks if r <= 3) / n,
            'recall@5': sum(1 for r in ranks if r <= 5) / n,
            'mrr': sum(1.0 / r for r in ranks) / n}


def table(title, ranks, latencies):
    header = f"{'method':8s} {'R@1':>6s} {'R@3':>6s} {'R@5':>6s} {'MRR':>6s} {'median ms':>10s}"
    lines = [title, header, '-' * len(header)]
    out = {}
    for m in METHODS:
        s = metrics(ranks[m])
        med = statistics.median(latencies[m])
        out[m] = {**s, 'median_ms': round(med, 1)}
        lines.append(f"{m:8s} {s['recall@1']:6.2f} {s['recall@3']:6.2f} {s['recall@5']:6.2f} "
                     f"{s['mrr']:6.3f} {med:10.1f}")
    return lines, out


def main():
    questions = [q for q in eval_spec.QUESTIONS if q['scope'] == 'in']
    r = Retriever(str(paths.CHUNKS))

    strict = {m: [] for m in METHODS}
    anyc = {m: [] for m in METHODS}
    lat = {m: [] for m in METHODS}
    rows = []

    for q in questions:
        acceptable = [q['chunk']] + [c for c, _ in (q.get('also_ok') or [])]
        row = {'id': q['id'], 'lang': q['lang'], 'subject': q['subject'],
               'chunk': q['chunk'], 'acceptable': acceptable,
               'question': q['question'], 'top': {}}
        for m in METHODS:
            t0 = time.perf_counter()
            ranked = r.ranked_ids(q['question'], method=m)
            lat[m].append((time.perf_counter() - t0) * 1000)
            rs = ranked.index(q['chunk']) + 1
            ra = min(ranked.index(c) + 1 for c in acceptable)
            strict[m].append(rs)
            anyc[m].append(ra)
            row[m] = rs
            row[m + '_any'] = ra
            row['top'][m] = ranked[:5]
        rows.append(row)

    lines = [f'chunks: {len(r.chunks)} · questions: {len(questions)} · '
             f'model: multilingual-e5-small (int8 ONNX)', '']
    t1, s1 = table('Strict: the chunk each question names', strict, lat)
    lines += t1 + ['']
    t2, s2 = table('Any chunk that carries the fact', anyc, lat)
    lines += t2 + ['']

    for label, keep in (('English', {'en'}), ('Arabic', {'ar', 'ar-EG'})):
        sub = [row for row in rows if row['lang'] in keep]
        lines.append(f'--- {label} questions only ({len(sub)}) ---')
        for m in METHODS:
            s = metrics([row[m] for row in sub])
            sa = metrics([row[m + '_any'] for row in sub])
            lines.append(f"  {m:7s} strict R@1 {s['recall@1']:.2f} MRR {s['mrr']:.3f}   "
                         f"any R@1 {sa['recall@1']:.2f} MRR {sa['mrr']:.3f}")
        lines.append('')

    lines.append(f"{'q':4s} {'lang':6s} {'gold':6s} {'dense':>6s} {'bm25':>6s} {'hybrid':>6s}  question")
    for row in rows:
        lines.append(f"{row['id']:4s} {row['lang']:6s} {row['chunk']:6s} {row['dense']:6d} "
                     f"{row['bm25']:6d} {row['hybrid']:6d}  {row['question'][:56]}")

    print('\n'.join(lines))

    out = {'chunks': len(r.chunks), 'questions': len(questions),
           'strict': s1, 'any_chunk': s2, 'rows': rows,
           'latency_ms': {m: {'median': round(statistics.median(lat[m]), 1),
                              'max': round(max(lat[m]), 1)} for m in METHODS}}
    paths.ensure_dirs()
    with open(paths.RETRIEVAL_JSON, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    with open(paths.RETRIEVAL_MD, 'w', encoding='utf-8') as fh:
        fh.write('```\n' + '\n'.join(lines) + '\n```\n')
    return out


if __name__ == '__main__':
    main()
