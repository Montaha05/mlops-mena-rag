# What it costs

The README is the summary. This file is the detail behind it.

Everything that ships is free and runs on the machine it is installed on.

| what | service | free tier / limit that applies | expected monthly cost |
|---|---|---|---|
| PDF extraction, chunking, retrieval, answering, evaluation | local Python, CPU only | none — no service is called | **$0** |
| embeddings | `intfloat/multilingual-e5-small`, ONNX int8, run locally | none — the model file is read from disk | **$0** |
| the published demo | GitHub Pages, static | public repository; published site ≤ 1 GB; soft bandwidth limit 100 GB/month; soft limit of 10 builds/hour; deployments time out at 10 minutes ([GitHub's own limits page](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)) | **$0** |
| the LLM branch (optional, off by default) | a hosted model API | the limits and the price are the provider's, and this project does not quote them: check the provider's own page before relying on one | **$0** while it is off, which is how it ships; each call is billed by the provider when it is on |

| the bot's second provider (used only when the first fails) | Groq, free tier | one model call, only after the first provider failed on that reply; the model list is checked against the account's own `GET /openai/v1/models`, and the limits are the provider's: [rate limits](https://console.groq.com/docs/rate-limits) | **$0** on the free tier |
| the bot's generative branch (live now; off if ANSWER_BRANCH is unset) | Google AI Studio, Gemini free tier, with an optional second free provider (Groq) used only when the first fails | one model call per reply, two when the quote needs a retry, about ten passages each. The free tier's requests-per-minute and requests-per-day limits are the provider's and differ by model: [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits), [pricing](https://ai.google.dev/gemini-api/docs/pricing) | **$0** on the free tier; a paid key would be billed per token by the provider, and this project quotes no per-token price |

The demo's cost being zero is not a marketing line, it is a property of the design: 50 chunks
and a BM25 index fit in a 69 KB page, so there is no vector database, no inference service and
no server to pay for. The only thing that would cost money is the LLM branch, which is exactly
why the shipped answer layer does not use one.

---

## What happens when a free-tier limit is hit

The system degrades in a fixed order, and every step of it is free:

1. **A 429 or a 5xx from the model provider** is retried twice on the same model with a short
   backoff, then on the next model in the list (three Gemini names, three Groq names).
2. **If the second provider has a key**, the same question goes to it with the same prompt.
3. **If neither answers**, the extractive path answers: the same retrieved passages, a verbatim
   quote, no model call, no quota. The reply then ends with one short sentence saying the model
   is busy and the answer is quoted from the file, so a reader knows which path answered.
4. **Retrieval has no quota at all.** BM25 is arithmetic, and the embedding model runs on the
   CPU of the machine serving the request, so a day with no model quota still answers - at the
   extractive branch's score, not the LLM branch's.

Nothing in that chain needs a card. The failure mode of a hit limit is a lower-quality answer,
never a bill and never an error page.
