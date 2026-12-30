"""Retrieval over the cleaned chunks: BM25, dense E5, and a hybrid of the two.

Everything is local: a pure-Python BM25, FAISS (exact inner-product index) over E5
vectors with a numpy fallback when FAISS is not installed, and
reciprocal-rank fusion. No service, no GPU, no network at query time.
"""
import json
import math
import re
import time
import unicodedata

import numpy as np

import paths
from embed import Embedder

try:                                     # the vector store, when it is installed
    import faiss
except Exception:                        # no FAISS: the numpy path answers identically
    faiss = None

TASHKEEL = set(range(0x064B, 0x0653)) | {0x0670, 0x0653, 0x0654, 0x0655}
ALEF = {0x0622: 'ا', 0x0623: 'ا', 0x0625: 'ا', 0x0671: 'ا'}
YA = {0x0649: 'ي', 0x06CC: 'ي'}
TA = {0x0629: 'ه'}
AR_DIGITS = {ord(c): str(i) for i, c in enumerate('٠١٢٣٤٥٦٧٨٩')}
EXT_DIGITS = {ord(c): str(i) for i, c in enumerate('۰۱۲۳۴۵۶۷۸۹')}
WORD = re.compile(r'[0-9a-z\u0600-\u06FF]+')

# Arabic punctuation sits inside the Arabic Unicode block, so the word pattern
# would otherwise glue it to the word before it ("mena" + question mark), and
# that token matches nothing in the corpus. Punctuation is dropped before
# tokenising, in this engine and in the browser one, so the two cannot disagree.
AR_PUNCT = str.maketrans('', '', '؛؟،٫٬٭۔«»“”')


def normalise(text):
    """Lower-case Latin, fold Arabic variants, drop marks and tatweel."""
    text = unicodedata.normalize('NFKC', text).translate(AR_DIGITS).translate(EXT_DIGITS)
    text = text.replace('\u0640', '').translate(AR_PUNCT)
    out = []
    for ch in text.lower():
        o = ord(ch)
        if o in TASHKEEL:
            continue
        out.append(ALEF.get(o) or YA.get(o) or TA.get(o) or ch)
    return ''.join(out)


def tokenise(text):
    return WORD.findall(normalise(text))


class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        self.docs = [tokenise(d) for d in docs]
        self.k1, self.b = k1, b
        self.N = len(self.docs)
        self.avg = sum(len(d) for d in self.docs) / max(1, self.N)
        self.tf = []
        df = {}
        for toks in self.docs:
            counts = {}
            for t in toks:
                counts[t] = counts.get(t, 0) + 1
            self.tf.append(counts)
            for t in counts:
                df[t] = df.get(t, 0) + 1
        self.idf = {t: math.log(1 + (self.N - n + 0.5) / (n + 0.5)) for t, n in df.items()}

    def scores(self, query):
        q = tokenise(query)
        out = np.zeros(self.N, dtype=np.float32)
        for t in q:
            idf = self.idf.get(t)
            if idf is None:
                continue
            for i, counts in enumerate(self.tf):
                f = counts.get(t, 0)
                if not f:
                    continue
                dl = len(self.docs[i])
                out[i] += idf * f * (self.k1 + 1) / (
                    f + self.k1 * (1 - self.b + self.b * dl / self.avg))
        return out


def minmax(x):
    lo, hi = float(x.min()), float(x.max())
    return (x - lo) / (hi - lo + 1e-9)


ALPHA = 0.3          # weight on the dense side of the weighted fusion


def rrf(rank_lists, k=60):
    """Reciprocal rank fusion of several score arrays."""
    fused = np.zeros(len(rank_lists[0]), dtype=np.float32)
    for scores in rank_lists:
        order = np.argsort(-scores)
        for rank, idx in enumerate(order):
            fused[idx] += 1.0 / (k + rank + 1)
    return fused


class Retriever:
    def __init__(self, chunks_path=None, model_dir=None):
        chunks_path = chunks_path or str(paths.CHUNKS)
        self.model_dir = model_dir or str(paths.MODEL_DIR)
        self.chunks = [json.loads(l) for l in open(chunks_path, encoding='utf-8')]
        self.texts = [c['text'] for c in self.chunks]
        self.ids = [c['id'] for c in self.chunks]
        self.bm25 = BM25(self.texts)
        self._embedder = None
        self._vecs = None
        self._index = None

    @property
    def embedder(self):
        if self._embedder is None:
            try:
                self._embedder = Embedder(self.model_dir)
            except Exception as exc:
                raise SystemExit(
                    f"Embedding model not found at '{self.model_dir}' ({exc}).\n"
                    "Put intfloat/multilingual-e5-small (ONNX int8 export, "
                    "onnx/model_quantized.onnx + tokenizer.json) there, or run with "
                    "--method bm25 to use lexical search only.")
        return self._embedder

    @property
    def vecs(self):
        if self._vecs is None:
            self._vecs = self.embedder.encode(self.texts, prefix='passage: ')
        return self._vecs

    @property
    def index(self):
        """The vectors in a FAISS index, built once.

        IndexFlatIP is an exact inner-product index: on L2-normalised vectors that is
        cosine similarity, and it returns the same neighbours the matrix product
        returns, in the same order. It is a vector store in the sense the brief asks
        for, and at fifty passages it is also the fastest exact option. Without
        FAISS the same search runs on the numpy matrix - identical scores, one
        dependency fewer - so the repository still runs with numpy alone.
        """
        if self._index is None and faiss is not None:
            vectors = np.ascontiguousarray(self.vecs, dtype='float32')
            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors)
            self._index = index
        return self._index

    @property
    def store(self):
        """Which store answered: 'faiss' or 'numpy'. Printed by the retrieval report."""
        return 'faiss' if self.index is not None else 'numpy'

    def dense_scores(self, query):
        qv = self.embedder.encode([query], prefix='query: ')[0].astype('float32')
        index = self.index
        if index is not None:
            scores, idx = index.search(qv.reshape(1, -1), len(self.ids))
            out = np.full(len(self.ids), -np.inf, dtype='float32')
            out[idx[0]] = scores[0]
            return out
        return self.vecs @ qv

    def scores(self, query, method='hybrid'):
        if method == 'bm25':
            return self.bm25.scores(query)
        dense = self.dense_scores(query)
        if method == 'dense':
            return dense
        lexical = self.bm25.scores(query)
        if method == 'hybrid_minmax':
            return ALPHA * minmax(dense) + (1 - ALPHA) * minmax(lexical)
        return rrf([dense, lexical])          # 'hybrid' and 'rrf'

    def search(self, query, method='hybrid', k=5):
        t0 = time.perf_counter()
        scores = self.scores(query, method)
        order = np.argsort(-scores)[:k]
        latency = (time.perf_counter() - t0) * 1000
        return [(self.ids[i], float(scores[i])) for i in order], latency

    def rank_of(self, query, chunk_id, method='hybrid'):
        """Rank (1-based) of a chunk for a query, over the whole collection."""
        order = list(np.argsort(-self.scores(query, method)))
        return order.index(self.ids.index(chunk_id)) + 1

    def ranked_ids(self, query, method='hybrid'):
        order = np.argsort(-self.scores(query, method))
        return [self.ids[i] for i in order]
