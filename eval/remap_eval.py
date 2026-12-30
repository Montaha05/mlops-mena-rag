"""Re-point the evaluation set at the current chunking.

Chunk ids move whenever the chunker changes. The evidence span is stable, so
the gold chunk is the one that contains it; an also_ok chunk is the one that
contains its verification key.
"""
import json
import re
import sys

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402  (this import needs the path above)
paths.ensure_importable()
import eval_spec  # noqa: E402


def main(chunks_path=None):
    chunks_path = chunks_path or str(paths.CHUNKS)
    chunks = [json.loads(l) for l in open(chunks_path, encoding='utf-8')]
    by_id = {c['id']: c for c in chunks}
    spec = paths.EVAL / 'eval_spec.py'
    src = open(spec, encoding='utf-8').read()
    report = []

    for q in eval_spec.QUESTIONS:
        if q['scope'] != 'in':
            continue
        hits = [c['id'] for c in chunks if q['span'] in c['text']]
        if len(hits) != 1:
            report.append(f"{q['id']}: span found in {len(hits)} chunks {hits} - left as {q['chunk']}")
            new_gold = q['chunk'] if q['chunk'] in by_id else (hits[0] if hits else None)
        else:
            new_gold = hits[0]

        new_also = []
        for cid, key in q.get('also_ok') or []:
            cand = [c['id'] for c in chunks if key in c['text'] and c['id'] != new_gold]
            if cand:
                new_also.append((cand[0], key))
            else:
                report.append(f"{q['id']}: also_ok key {key!r} no longer in a chunk other than the gold")

        start = src.index(f"id='{q['id']}'")
        end = src.index('    dict(', start) if '    dict(' in src[start:] else len(src)
        block = src[start:end]
        block2 = re.sub(r"chunk='c\d+', page=", f"chunk='{new_gold}', page=", block, count=1)
        if new_also:
            block2 = re.sub(r"also_ok=\[[^\]]*\]",
                            'also_ok=[' + ', '.join(f"({c!r}, {k!r})" for c, k in new_also) + ']',
                            block2, count=1)
        else:
            block2 = re.sub(r"\n        also_ok=\[[^\]]*\],", '', block2, count=1)
        if block2 != block:
            src = src[:start] + block2 + src[end:]
        report.append(f"{q['id']}: {q['chunk']} -> {new_gold}"
                      + (f" (also {[c for c, _ in new_also]})" if new_also else ''))

    open(spec, 'w', encoding='utf-8').write(src)
    print('\n'.join(report))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
