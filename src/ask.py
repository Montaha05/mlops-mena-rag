"""Ask a question and print the chunks that most likely answer it.

    python3 ask.py "كورس الـ FDE بكام؟"
    python3 ask.py "Who founded MLOps MENA?" --method dense -k 3

Methods: bm25 (default: it won the evaluation), dense, hybrid, rrf.
Runs offline: the model is read from models/e5-small, nothing is downloaded.
"""
import argparse

import paths
from retrieval import Retriever


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('question')
    ap.add_argument('--method', default='hybrid',
                    choices=['bm25', 'dense', 'hybrid', 'rrf'])
    ap.add_argument('-k', type=int, default=5)
    ap.add_argument('--full', action='store_true', help='print whole chunk text')
    args = ap.parse_args()

    r = Retriever(str(paths.CHUNKS))
    hits, ms = r.search(args.question, method=args.method, k=args.k)
    print(f'[{args.method}] {ms:.1f} ms · {len(r.chunks)} chunks indexed\n')
    for rank, (cid, score) in enumerate(hits, 1):
        c = next(x for x in r.chunks if x['id'] == cid)
        print(f"{rank}. {cid}  score {score:.3f}  ·  {c['section']}  ·  page {c['pages']}")
        text = c['text'] if args.full else c['text'][:300].replace('\n', ' ')
        print(f'   {text}\n')


if __name__ == '__main__':
    main()
