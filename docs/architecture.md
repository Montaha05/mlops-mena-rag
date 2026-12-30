# Architecture and layout

The README is the summary. This file is the detail behind it.

## How a question flows

```mermaid
flowchart TD
    A["mlops-mena-knowledge-base-messy.pdf<br/>19 pages, Arabic + English, deliberately messy"] --> B["src/extract.py<br/>PyMuPDF letters + pdfplumber geometry"]
    B --> C["src/chunker.py<br/>50 chunks, each tagged with section + page"]
    C --> D1["BM25 index<br/>Arabic-folded tokens"]
    C --> D2["E5-small embeddings<br/>ONNX int8 on CPU, 50 × 384 matrix"]
    D1 --> E["src/retrieval.py<br/>reciprocal-rank fusion, top 5"]
    D2 --> E
    E --> F["src/answer.py<br/>window scoring: coverage + anchors"]
    F --> G["answer + section + page<br/>or a refusal"]
    G --> H1["Telegram bot<br/>Cloudflare Worker"]
    G --> H2["static demo page<br/>demo/index.html"]
    F -. optional, free tier .-> I["src/llm.py<br/>Gemini or Groq"]
    I --> G
```

The dense side is a numpy matrix of the 50 chunk vectors, built at load from the chunk file and
held in memory: at fifty passages a vector database would add a dependency without adding a
result, and `docs/decisions.md` records that choice. The index is rebuilt in under a second, so
there is nothing to keep in sync with the corpus.

```
   question (Arabic, English, or mixed)
        │
        ▼
   ┌──────────────────────────────────────────────────────────────┐
   │ src/retrieval.py  BM25 (Arabic-folded) + dense E5 (ONNX, CPU) │
   │                fused by reciprocal rank  →  top-5 chunks      │
   └──────────────────────────────────────────────────────────────┘
        │  5 chunks, each with section, page, roles, doubt flags
        ▼
   ┌──────────────────────────────────────────────────────────────┐
   │ src/answer.py  every window of 1–4 consecutive lines          │
   │                scored: coverage + anchors + rank − length     │
   │                → the best window                              │
   └──────────────────────────────────────────────────────────────┘
        │
        ▼
   ┌──────────────────────────────────────────────────────────────┐
   │ the gate       anchors in the window? coverage enough?        │
   │                a number/date when one was asked for?          │
   │                not a "not published" line?                    │
   └──────────────────────────────────────────────────────────────┘
        │ pass                                   │ fail
        ▼                                        ▼
   quote + section + page + chunk          decline, in the language of
   (+ damaged-line warning if the          the question, with the community
    quote rests on a marked line)          contacts and the reason
```

The components, and what each one owns:

| file | what it owns |
|---|---|
| `src/extract.py` | PDF → `data/clean.jsonl`. Two libraries read the file glyph by glyph, the Arabic is put back into reading order, tables are read from their ruling lines, numerals are unified, dates normalised to ISO, doubtful runs flagged, and the lines the direction damage broke beyond reading are marked `direction_damaged` |
| `src/chunker.py` | `data/clean.jsonl` → `data/clean-chunks.jsonl`, 50 chunks. Every chunk carries its section and page, a table row never leaves its header, doubt travels with the chunk, and `line_records` says which record each line came from |
| `src/embed.py` | chunks → vectors, multilingual-e5-small, int8 ONNX, CPU |
| `src/retrieval.py` | question → top-k chunks. BM25 + dense, fused by reciprocal rank. Measured against the 20 questions |
| `src/answer.py` | question → quote + section + page, or a refusal. Extractive: it quotes, it never generates |
| `eval/evaluate_retrieval.py`, `eval/evaluate_answers.py` | measure steps 4 and 5 against `data/eval-questions.json` |
| `eval/check_parity.py` | the release gate: the page and the Python must answer the 20 questions the same way |
| `demo/` | the same answer layer as a static page (JavaScript port, no server, no model) |

---

## The pipeline, in order

```
PDF
 │
 ├─ 1. src/extract.py  PDF ───────────────► clean.jsonl        (298 blocks, 19 pages)
 │      two libraries read the file glyph by glyph, the Arabic is put back into
 │      reading order, tables are read from their ruling lines, numerals are
 │      unified, dates normalised to ISO, doubtful runs flagged, and the lines
 │      the direction damage broke beyond reading are marked direction_damaged
 │
 ├─ 2. src/chunker.py  data/clean.jsonl ───────► clean-chunks.jsonl (50 chunks)
 │      every chunk carries its section name and page number, a table row never
 │      leaves its header, doubt travels with the chunk
 │
 ├─ 3. src/embed.py    chunks ────────────► vectors (multilingual-e5-small, int8 ONNX, CPU)
 │      used by retrieval for the semantic half
 │
 ├─ 4. src/retrieval.py question ──────────► top-k chunks
 │      BM25 (lexical, Arabic-folded) + dense (semantic), fused with
 │      reciprocal rank fusion. Measured against the 20 questions.
 │
 ├─ 5. src/answer.py   question ──────────► quote + section + page, or a refusal
 │      extractive: it quotes the passage, it never generates. When the evidence
 │      does not carry the answer it declines and points at the community.
 │
 └─ 6. eval/evaluate_*.py  measures steps 4 and 5 against data/eval-questions.json
```

## Repository layout

```
.
├── README.md              this file
├── requirements.txt       what the pipeline needs
├── src/                   the pipeline
│   ├── paths.py           every path and the import path, in one place
│   ├── extract.py         PDF -> data/clean.jsonl
│   ├── dates.py, numeral_flags.py, numeral_corrections.py, latin_audit.py
│   ├── direction_damage.py  the screen and the verdicts for unreadable lines
│   ├── chunker.py         data/clean.jsonl -> data/clean-chunks.jsonl
│   ├── embed.py           the E5 ONNX wrapper
│   ├── retrieval.py       BM25 + dense, fused by rank
│   ├── ask.py             retrieval only, on the command line
│   ├── answer.py          the answer layer: quote, cite, or decline (--llm: generate)
│   └── llm.py             the two providers behind --llm, and its failure taxonomy
├── eval/                  everything that measures or validates
│   ├── export_demo.py     rebuilds demo/data.js and demo/eval-set.js from data/
│   ├── evaluate_llm.py    the extractive vs generative comparison
│   ├── eval_spec.py       the 20 questions, their spans and their caveats
│   ├── answer_keys.py     what a correct quote must contain
│   ├── build_eval.py      validates the set against the corpus, writes it out
│   ├── remap_eval.py      re-points the pins by evidence span
│   ├── evaluate_retrieval.py, evaluate_answers.py
│   ├── build_readme_table.py  writes the table below from the evaluation's output
│   ├── check_parity.py    the release gate: page vs Python
│   └── results/           what those scripts write (json + markdown)
├── data/                  the corpus and the evaluation set
│   ├── clean.jsonl        298 records, 19 pages
│   ├── clean-chunks.jsonl 50 chunks
│   └── eval-questions.json
├── bot/                   the Telegram Worker (same engine as demo/)
├── demo/                  the static page (GitHub Pages serves this folder)
└── docs/                  the write-ups
```

Every module reads its paths from `src/paths.py` and nothing else hard-codes a filename, so
moving a folder is one edit. The scripts are plain modules, not a package: run them by path
from the repository root, which is what every command below does.

---
