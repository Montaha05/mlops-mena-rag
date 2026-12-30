"""Multilingual E5 embeddings on CPU through ONNX Runtime.

Model: intfloat/multilingual-e5-small, ONNX export by Xenova, int8 quantized
(113 MB on disk). E5 wants the prefixes "query: " and "passage: "; without them
the similarity scores shift and retrieval quality drops.

Runs fully offline once models/e5-small exists.
"""
import numpy as np
import onnxruntime as ort

import paths
from tokenizers import Tokenizer

MODEL_DIR = str(paths.MODEL_DIR)
MAX_TOKENS = 512


class Embedder:
    def __init__(self, model_dir=MODEL_DIR, threads=None):
        self.tok = Tokenizer.from_file(f'{model_dir}/tokenizer.json')
        self.tok.enable_truncation(max_length=MAX_TOKENS)
        self.tok.enable_padding(pad_id=1, pad_token='[PAD]')
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        if threads:
            opts.intra_op_num_threads = threads
        self.sess = ort.InferenceSession(f'{model_dir}/onnx/model_quantized.onnx',
                                         sess_options=opts,
                                         providers=['CPUExecutionProvider'])
        self.inputs = {i.name for i in self.sess.get_inputs()}

    def encode(self, texts, prefix='passage: ', batch=8):
        out = []
        for i in range(0, len(texts), batch):
            batch_texts = [prefix + t for t in texts[i:i + batch]]
            enc = self.tok.encode_batch(batch_texts)
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {'input_ids': ids, 'attention_mask': mask}
            if 'token_type_ids' in self.inputs:
                feed['token_type_ids'] = np.zeros_like(ids)
            hidden = self.sess.run(None, feed)[0]
            # mean pooling over the real tokens, then L2 normalise
            m = mask[..., None].astype(np.float32)
            vec = (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)
            vec /= np.clip(np.linalg.norm(vec, axis=1, keepdims=True), 1e-9, None)
            out.append(vec.astype(np.float32))
        return np.vstack(out)
