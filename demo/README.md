# The demo page

A static page that answers questions about MLOps MENA by quoting the knowledge base. No
server, no API key, no model, no network, no build step.

## Open it

- From a folder: open `index.html` in a browser. That is all.
- From a static host: publish the repository with GitHub Pages and point it at this folder
  (Settings → Pages → deploy from branch → `/demo`), or copy the four files the page loads —
  `index.html`, `app.js`, `answer.js`, `data.js` — anywhere that serves files.

A link can carry the question: `index.html?q=كورس الـ FDE بكام؟`

## What it does

The answer is always a verbatim quote from the corpus, with its section, page and chunk. When
the retrieved evidence does not carry the answer, the page declines in the language of the
question and points at the community channels, exactly as the Python does. When the only
supporting line is one the extraction marked as direction-damaged, the quote is shown with
that warning and the source passage is opened so the damage is visible.

## The check

```
python ../check_parity.py   # the release gate: the page against the Python, 20 questions
node parity.js              # this page's answer layer alone, as a table
node parity.js --json       # the same, as rows
```

`check_parity.py` is the one to run before publishing: it fails loudly, question by question,
if the page and the Python stop agreeing, and it also checks that the score printed at the
bottom of the page still matches what the code measures.

Both `data.js` and `eval-set.js` are generated, not hand-written: `python ../eval/export_demo.py`
rebuilds them from `../data/clean-chunks.jsonl` and the question set, deterministically, and
`--check` tells you if the committed copies have gone stale.

`parity.js` grades with the same rule as `evaluate_answers.py`. The result, and the
differences against the Python's hybrid retrieval, are written up in
`../docs/demo-parity.md`: the pass/fail table matches question for question.

## What is not here

- The dense half of retrieval. The page runs BM25 alone (`--method bm25` in the Python); the
  E5 model is 113 MB and cannot run in a static page. On the 20 evaluation questions this
  changes no verdict.
- Anything generated. There is no language model anywhere in this folder.
