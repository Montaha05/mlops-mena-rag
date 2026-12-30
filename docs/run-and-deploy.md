# Run it, and deploy it

The README is the summary. This file is the detail behind it.

## Run it locally

```bash
pip install -r requirements.txt

# 1. rebuild the clean corpus from the PDF (the PDF is not in this folder)
python src/extract.py mlops-mena-knowledge-base-messy.pdf -o data/clean.jsonl --check
#    --check re-runs ten anchor strings and prints PASS/FAIL

# 2. rebuild the chunks
python src/chunker.py

# 3. put the embedding model here, once, offline after that
#    models/e5-small/onnx/model_quantized.onnx  and  models/e5-small/tokenizer.json
#    (intfloat/multilingual-e5-small, ONNX export by Xenova, int8, ~113 MB)

# 4. ask
python src/ask.py "ايه سعر كورس FDE؟"         # retrieval only
python src/answer.py "ايه سعر كورس FDE؟"      # answer with citation, or refusal

# 5. measure
python eval/evaluate_retrieval.py
python eval/evaluate_answers.py
python eval/build_readme_table.py  # rewrite the 20-question table below from that run
python eval/export_demo.py         # rebuild the page's payload from data/
python eval/check_parity.py        # the page and the Python must agree, or this fails
```

Steps 1 and 3 need the PDF and the model file; the corpus and the chunks are committed, so
steps 4 and 5 run from a fresh clone once the model is in place. `python eval/check_parity.py` needs
Node for the page's side; without the model it skips the hybrid leg and still checks the page
against BM25 and against the score printed in the page footer.

The demo needs none of this:

```bash
# open the page, or serve the folder
xdg-open demo/index.html          # file:// works, nothing is fetched
python -m http.server -d demo 8000
node demo/parity.js               # the page's answer layer alone, as a table
```

---

## Deploy it

The deployable artifact is the demo, and it is static: no build step, no server, no runtime.

**GitHub Pages** (the path this project uses):

1. create the repository on GitHub and upload the project through the website: open the
   repository, *Add file* → *Upload files*, then drag in the contents of the unzipped folder
   (the files and folders themselves, not the folder that holds them), and commit;
2. *Settings* → *Pages* → *Deploy from a branch* → branch `main`, folder `/ (root)`, *Save*;
3. the page is served at `https://<user>.github.io/<repo>/`. The root `index.html` sends the
   visitor to `demo/`, so the folder GitHub Pages serves is the root and the address she can
   share is the plain repository one.

Nothing in the archive needs a terminal, a `.env` file or a build step to render the page.

Nothing else is needed: `demo/index.html` loads `app.js`, `answer.js` and `data.js` from the
same folder, and those four files are the whole site (69 KB). Any other static host works the
same way — copy those four files, or serve `demo/` as-is. A link can carry a question:
`…/demo/index.html?q=كورس الـ FDE بكام؟`.

The Python side is a command-line tool, not a service: there is nothing to deploy and no
endpoint to expose.

---

## Environment variables and secrets

**The Python pipeline needs no key and no environment variable.** It runs offline; the only
thing it needs from outside is the embedding model file in step 3 of *Run it locally*. The
optional generative path reads its key from a **file** you name, never from the repository:
`python src/answer.py --llm --key-file /path/to/key "سؤالك"`. The file is read at run time, used
for that call and never logged or written anywhere.

**The Telegram bot runs on a Worker, so its secrets live in the Worker.** They are set once from
your machine with `wrangler secret put <NAME>` and never appear in this repository:

| name | where it comes from | needed for |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather, `/newbot` | every reply |
| `TELEGRAM_WEBHOOK_SECRET` | you choose it: `openssl rand -hex 24` | every reply; Telegram echoes it in a header and the Worker refuses a request without it |
| `LLM_API_KEY` | Google AI Studio (Gemini free tier) or Groq | the generative branch only |
| `GROQ_API_KEY` | console.groq.com | optional: the second provider, used only when the first fails |
| `ANSWER_BRANCH` | a plain Worker variable, not a secret: `generative` or unset | optional; unset means the extractive path answers |

No key, token or credential is in any file in this repository, and none is written to one. The
Worker's own deployment is described in `docs/cloudflare-worker.md`.

---
