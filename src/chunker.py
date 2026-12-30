"""Chunk the cleaned records for retrieval.

Rules the answering layer depends on:
  * every chunk carries its section name and the page number(s) it came from;
  * a table row is never separated from its header row: the header is repeated
    at the top of every chunk that continues a table;
  * a heading is never separated from the block under it;
  * a chunk that contains a doubtful number or an ambiguous date says so in
    `doubt`, so the answer can hedge or refuse instead of quoting it.
"""
import json
import statistics

import paths
import sys

TARGET = 1400          # characters of source text per chunk
MAX_TABLE_ROWS = 6     # rows per table chunk; the header is repeated in each


def load(path):
    return [json.loads(l) for l in open(path, encoding='utf-8')]


def units(records):
    """Group records into indivisible units: heading+first block, tables."""
    out = []
    last_header = None
    i = 0
    while i < len(records):
        r = records[i]
        if r['role'] == 'heading':
            group = [r]
            j = i + 1
            # the heading travels with the first block under it
            if j < len(records) and records[j]['role'] in ('body', 'subheading', 'table-row'):
                group.append(records[j])
                j += 1
            out.append({'kind': 'heading', 'records': group})
            i = j
        elif r['role'] == 'table-row':
            header = r
            rows = []
            j = i + 1
            while (j < len(records) and records[j]['role'] == 'table-row'
                   and len(records[j]['cells']) == len(header['cells'])):
                rows.append(records[j])
                j += 1
            out.append({'kind': 'table', 'records': [header] + rows,
                        'header': header, 'rows': rows, 'carry': None})
            last_header = header
            i = j
        else:
            out.append({'kind': 'block', 'records': [r]})
            i += 1
    # a table that continues from the previous page without repeating its
    # header gets that header carried over, so no row loses its columns
    prev_header = None
    for k, u in enumerate(out):
        if u['kind'] == 'table':
            prev = out[k - 1] if k else None
            continued = (prev and prev['kind'] == 'block'
                         and 'continued from previous page' in prev['records'][0]['text'].lower())
            if continued and prev_header is not None:
                u['carry'] = prev_header
            prev_header = u['header']
    return out


def unit_lines(u):
    """Every line of a unit, each paired with the record it came from."""
    lines = []
    if u.get('carry') is not None:
        lines += [(ln, u['carry']['id']) for ln in u['carry']['text'].split('\n')]
    for r in u['records']:
        lines += [(ln, r['id']) for ln in r['text'].split('\n')]
    return lines


def unit_text(u):
    return '\n'.join(ln for ln, _ in unit_lines(u))


def unit_len(u):
    return len(unit_text(u))


def build(records, target=TARGET):
    chunks = []
    cur = []

    def flush():
        if cur:
            chunks.append(list(cur))
            cur.clear()

    for u in units(records):
        # a table is always its own chunk, split into row groups with the
        # header repeated, so a single row is never buried in a big block and
        # never loses its column names
        if u['kind'] == 'table':
            flush()
            header, rows = u['header'], u['rows']
            step = MAX_TABLE_ROWS
            for k in range(0, len(rows), step):
                part = [header] + rows[k:k + step]
                chunks.append([{'kind': 'table', 'records': part,
                                'header': header, 'rows': rows[k:k + step],
                                'carry': u.get('carry') if k == 0 else None}])
            continue

        same_section = (not cur or cur[0]['records'][0]['section']
                        == u['records'][0]['section'])
        if cur and (not same_section or sum(unit_len(x) for x in cur) + unit_len(u) > target):
            flush()
        cur.append(u)
    flush()

    # a heading that ended up as the last thing in a chunk but introduces the
    # table in the next one travels with its table
    for i in range(len(chunks) - 1):
        last = chunks[i][-1]['records'][-1]
        nxt = chunks[i + 1][0]['records'][0]
        if last['role'] in ('heading', 'subheading') and nxt['role'] == 'table-row':
            if len(chunks[i][-1]['records']) > 1:
                chunks[i][-1]['records'] = chunks[i][-1]['records'][:-1]
            else:
                chunks[i].pop()
            chunks[i + 1][0]['records'].insert(0, last)
            if not chunks[i]:
                chunks[i] = None
    chunks = [c for c in chunks if c]

    out = []
    for n, group in enumerate(chunks, start=1):
        recs = [r for u in group for r in u['records']]
        section = next((r['section'] for r in recs if r['section']), None)
        pages = sorted({r['page'] for r in recs})
        doubt = []
        for r in recs:
            if r.get('direction_damaged'):
                doubt.append({'record': r['id'], 'kind': 'direction damage',
                              'value': 'line unreadable as printed',
                              'why': r.get('direction_damage_note') or
                                     'the mixed-direction damage scrambled this line'})
            for f in r.get('numeral_flags') or []:
                doubt.append({'record': r['id'], 'kind': 'reversed numeral',
                              'value': f['run'], 'why': f['reason']})
            for d in r.get('dates') or []:
                if d['ambiguous']:
                    doubt.append({'record': r['id'], 'kind': 'ambiguous date',
                                  'value': d['original'],
                                  'why': 'numeric date with both parts 12 or less; '
                                         'day-first reading applied'})
        body_lines = []
        for k, u in enumerate(group):
            if k:
                body_lines.append(('', None))
            body_lines += unit_lines(u)
        body = '\n'.join(ln for ln, _ in body_lines)
        head = f"[{section or 'front matter'} · page {', '.join(str(p) for p in pages)}]"
        out.append({
            'id': f'c{n:03d}',
            'section': section,
            'pages': pages,
            'records': [r['id'] for r in recs],
            'roles': sorted({r['role'] for r in recs}),
            'has_table': any(u['kind'] == 'table' for u in group),
            'text': head + '\n' + body,
            'chars': len(head) + 1 + len(body),
            'doubt': doubt,
            # which record each line of `text` came from: None for the bracket
            # header and for the blank line between two records. The answer
            # layer needs this to know whether a quoted window rests on a
            # damaged line.
            'line_records': [None] + [rid for _, rid in body_lines],
            'direction_damaged': sorted({r['id'] for r in recs if r.get('direction_damaged')}),
        })
    return out


def main(path, show=5):
    records = load(path)
    chunks = build(records)
    sizes = [c['chars'] for c in chunks]
    stats = {
        'chunks': len(chunks),
        'min': min(sizes),
        'median': int(statistics.median(sizes)),
        'mean': int(statistics.mean(sizes)),
        'p90': sorted(sizes)[int(0.9 * (len(sizes) - 1))],
        'max': max(sizes),
        'with_doubt': sum(1 for c in chunks if c['doubt']),
        'with_direction_damage': sum(1 for c in chunks if c['direction_damaged']),
        'with_table': sum(1 for c in chunks if c['has_table']),
        'over_2000': sum(1 for s in sizes if s > 2000),
    }
    print(json.dumps(stats, indent=2))
    with open(path.replace('.jsonl', '') + '-chunks.jsonl', 'w', encoding='utf-8') as fh:
        for c in chunks:
            fh.write(json.dumps(c, ensure_ascii=False) + '\n')
    picks = []
    for c in chunks:
        if c['has_table'] and len(picks) < 2:
            picks.append(c)
    for c in chunks:
        if c['doubt'] and c not in picks and len(picks) < 4:
            picks.append(c)
    for c in chunks:
        if not c['has_table'] and not c['doubt'] and c not in picks and len(picks) < show:
            picks.append(c)
    for c in picks[:show]:
        print('\n' + '=' * 70)
        print(f"chunk {c['id']} · section={c['section']} · pages={c['pages']} · "
              f"{c['chars']} chars · roles={c['roles']} · doubt={len(c['doubt'])}")
        print('-' * 70)
        print(c['text'])
    return chunks, stats


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else str(paths.CLEAN))
