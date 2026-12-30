"""Audit every Latin-alphabet token that sits inside an Arabic line.

The file's generator reversed some Latin words along with the Arabic around
them ("nohtyP" for Python, "decap-fles" for self-paced). That corrupts a
keyword, which matters more than a clause in the wrong order.

The test here is evidence-based: a token is treated as reversed only when its
reverse appears as a real word in the same document's Latin text (the records
whose language is plain English, drawn left to right and therefore correct).
Anything else is reported as unresolved and left alone.
"""
import collections
import json
import re
import sys

TOKEN = re.compile(r'[A-Za-z][A-Za-z0-9+#._/-]*[A-Za-z0-9+#]|[A-Za-z]{2,}')
MIN_LEN = 3


def build_vocab(records):
    vocab = collections.Counter()
    for r in records:
        for m in TOKEN.finditer(r['text']):
            vocab[m.group(0).lower()] += 1
    return vocab


def audit(records):
    vocab = build_vocab(records)
    ok, reversed_, unknown = [], [], []
    for r in records:
        if r['lang'] not in ('ar', 'mixed'):
            continue
        for m in TOKEN.finditer(r['text']):
            tok = m.group(0)
            if len(tok) < MIN_LEN:
                continue
            low = tok.lower()
            if vocab[low] >= 2:
                ok.append((r['page'], r['id'], tok))
            elif vocab[low] == 1 and vocab[low[::-1]] >= 2:
                reversed_.append((r['page'], r['id'], tok, low[::-1],
                                  vocab[low[::-1]]))
            else:
                unknown.append((r['page'], r['id'], tok,
                                r['text'][max(0, m.start() - 40):m.end() + 40]
                                .replace('\n', ' ⏎ ')))
    return vocab, ok, reversed_, unknown


def main(path):
    records = [json.loads(l) for l in open(path, encoding='utf-8')]
    vocab, ok, reversed_, unknown = audit(records)
    print(f'Latin tokens inside Arabic lines: {len(ok) + len(reversed_) + len(unknown)}')
    print(f'  read correctly: {len(ok)}')
    print(f'  drawn reversed, fixable from the document: {len(reversed_)}')
    print(f'  unresolved (not in the Latin vocabulary either way): {len(unknown)}')
    print('\n## reversed')
    print('| page | record | as drawn | should read | proof (occurrences in Latin text) |')
    print('|---|---|---|---|---|')
    for page, rid, tok, fix, n in reversed_:
        print(f'| {page} | {rid} | {tok} | {fix} | {n} |')
    print('\n## unresolved')
    print('| page | record | token | context |')
    print('|---|---|---|---|')
    for page, rid, tok, ctx in unknown:
        print(f'| {page} | {rid} | {tok} | {ctx} |')
    return vocab, ok, reversed_, unknown


if __name__ == '__main__':
    import paths
    main(sys.argv[1] if len(sys.argv) > 1 else str(paths.CLEAN))
