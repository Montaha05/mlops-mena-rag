/* The generative branch, in the Worker.

   The same shape as `src/answer.py --llm`: retrieve the same five chunks, ask a
   hosted model for a JSON reply that must quote the passage it used verbatim,
   and fall back to the extractive answer on every failure. Off unless the Worker
   has ANSWER_BRANCH=generative; the key is a Worker secret, never in this file.

   Differences from the Python branch, stated here so nobody has to guess:
   - the retrieval here is the page's BM25, not the Python hybrid, because that
     is the index the Worker carries;
   - the passages are the same chunks, with the same damage notes.
*/

const GEMINI_HOST = 'https://generativelanguage.googleapis.com/v1beta/models';
const GEMINI_MODELS = ['gemini-flash-lite-latest', 'gemini-flash-latest', 'gemini-2.5-pro'];
const GROQ_HOST = 'https://api.groq.com/openai/v1/chat/completions';
// The model names are Groq's, and they change: this list is what the account the
// bot was tested with can actually call (checked against GET /openai/v1/models).
// A retired name answers 404, so the chain moves on rather than failing the reply.
const GROQ_MODELS = ['openai/gpt-oss-120b', 'openai/gpt-oss-20b', 'qwen/qwen3.8-27b'];

export const PROMPT = `You answer questions about the MLOps MENA community using ONLY the passages below.

Rules, in order of importance:
1. Use only what the passages state. If the passages carry no part of the answer,
   set "decline": true. If a question has two parts and the passages carry one but
   not the other, answer the part they carry and say plainly, in one sentence, that
   the other is not stated: that is an answer, not a decline. A reply that is only
   a statement that the fact is not stated, with no other content, is a decline and
   must be sent as "decline": true.
2. Answer in the language the question is written in. If the question is Egyptian
   colloquial Arabic, answer in Egyptian colloquial Arabic, keeping technical terms
   in English as the passages do.
3. Quote the exact words you relied on in "evidence". It must be copied verbatim
   from one passage, character for character. Do not paraphrase it, do not join
   two passages, do not fix its spelling.
4. Give the passage id you used in "passage". The section and page are taken from
   that passage by the program, not from you. When the answer draws on more than one
   passage, list every passage you used in "citations", each with its own verbatim
   quote: [{"passage": "P1", "evidence": "..."}, {"passage": "P5", "evidence": "..."}].
   "evidence" and "passage" still carry the main one. A reader must be able to check
   every citation from the reply alone.
5. Some passages contain lines marked as direction-damaged: the mixed Arabic and
   Latin order scrambled them, so they cannot be read as printed. Never present
   such a line as a clean statement. If the only support for the answer is inside
   one, still answer, but put an explanation in "damaged_note".
6. Never guess, never use outside knowledge, never answer a question about a
   different community, a future plan, or an unpublished internal figure.
7. When the passage dates a figure - a date, a checked note, or a row marked as an
   older snapshot - the answer states that date and which page or source the figure
   came from. If the passages also hold an older figure for the same fact, name it
   and say which source it came from, so the reader can see which is current. If a
   fact carries no date, do not invent one and do not imply one. When two passages
   carry the same figure and one of them dates it, cite the dated one and state its date.

Reply with JSON only, no prose around it:
{"decline": true} when the passages do not carry the answer, or
{"decline": false, "answer": "...", "evidence": "...", "passage": "P1", "citations": [{"passage": "P1", "evidence": "..."}], "damaged_note": ""}

QUESTION:
{question}

PASSAGES:
{passages}`;

// A generated answer whose whole substance is "the passages do not say" is a
// refusal wearing an answer's clothes: it takes the decline path, exactly as the
// Python branch does.
/* What the user is told when the model could not be used: one sentence, in the
   language of the question, with no provider name, no status code and no JSON.
   The technical reason goes to the log and nowhere else. */
export function busyNote(question) {
  return /[\u0600-\u06FF]/.test(String(question || ''))
    ? 'الخدمة مشغولة دلوقتي، فالإجابة دي مقتبسة من الملف نفسه.'
    : 'The model is busy right now, so this answer is quoted straight from the file.';
}

const NOT_STATED = /(not (?:stated|mentioned|specified|provided|disclosed)|isn'?t (?:stated|mentioned|specified)|(?:does not|doesn't|do not|don't) (?:state|mention|specify|say|contain)|cannot be (?:determined|found)|no information|no mention|غير مذكور|غير مذكورة|مش مذكور|لم يُذكر|لم يذكر|لا تذكر|لا يذكر|لا تحتوي|لا تتضمن)/i;

/* One clause is a statement of absence when the only thing it says is that the
   fact is not there. A clause that also carries a figure says something, so it is
   not an absence statement. */
function clauseIsAbsence(clause) {
  const match = NOT_STATED.exec(clause);
  NOT_STATED.lastIndex = 0;
  if (!match) return false;
  const rest = (clause.slice(0, match.index) + ' ' + clause.slice(match.index + match[0].length));
  return !/\d/.test(rest);
}

/* The same rule as src/answer.py: a sentence is a refusal when every clause in it
   is a statement of absence. Commas and semicolons are what separate the two cases
   without guessing at names - "سنة تأسيس المجتمع غير مذكورة" is one clause and a
   refusal, while "X was founded by Aya Nasser Salama, and the passages do not
   state if there is a co-founder" is two clauses and an answer. */
export function saysNotStated(text) {
  const t = String(text || '').trim();
  if (!t) return false;
  const parts = t.split(/(?<=[.!?\u061F\n])\s+/).map(s => s.trim()).filter(Boolean);
  return parts.length > 0 && parts.every(function (part) {
    const clauses = part.split(/[;,]/).map(c => c.trim()).filter(Boolean);
    return clauses.length > 0 && clauses.every(clauseIsAbsence);
  });
}

export function detectProvider(key) {
  if (!key) return null;
  if (key.startsWith('AIza') && key.length >= 30) return 'gemini';
  if (key.startsWith('AQ.') && key.length >= 40) return 'gemini';
  if (key.startsWith('gsk_') || key.startsWith('sk-')) return 'groq';
  return null;
}

function squash(s) {
  return String(s || '').replace(/\s+/g, ' ').trim();
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

/* One request. A 429 or a 5xx is worth trying again - the free tier is busy, not
   broken - so it is marked retryable and the caller backs off. A rejected key is
   not: that would fail the same way forever. */
async function postOnce(url, payload, headers, timeoutMs) {
  const control = new AbortController();
  const timer = setTimeout(() => control.abort(), timeoutMs);
  try {
    const response = await fetch(url, {
      method: 'POST', headers, body: JSON.stringify(payload), signal: control.signal,
    });
    if (response.status === 401 || response.status === 403) {
      const error = new Error('key rejected - HTTP ' + response.status);
      error.fatal = true;
      throw error;
    }
    if (!response.ok) {
      let why = '';
      try { why = (await response.text()).slice(0, 200); } catch (e) { why = ''; }
      const error = new Error('HTTP ' + response.status + ' ' + why);
      error.retryable = response.status === 429 || response.status >= 500;
      throw error;
    }
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}

async function postJson(url, payload, headers, timeoutMs, attempts) {
  const tries = attempts || 3;
  let last = null;
  for (let i = 0; i < tries; i++) {
    try {
      return await postOnce(url, payload, headers, timeoutMs);
    } catch (error) {
      last = error;
      if (error.fatal || !error.retryable || i === tries - 1) break;
      await sleep(300 * Math.pow(2, i));
    }
  }
  throw last;
}

async function askGemini(key, prompt) {
  const payload = {
    contents: [{ parts: [{ text: prompt }] }],
    generationConfig: { temperature: 0, maxOutputTokens: 900, responseMimeType: 'application/json' },
  };
  const failures = [];
  for (const model of GEMINI_MODELS) {
    try {
      const data = await postJson(`${GEMINI_HOST}/${model}:generateContent`, payload,
        { 'Content-Type': 'application/json', 'x-goog-api-key': key }, 20000);
      const text = data && data.candidates && data.candidates[0] &&
        data.candidates[0].content && data.candidates[0].content.parts &&
        data.candidates[0].content.parts[0] && data.candidates[0].content.parts[0].text;
      if (text) return text;
      failures.push(model + ': no text');
    } catch (error) {
      if (/key rejected/.test(error.message)) throw error;
      failures.push(model + ': ' + String(error.message).replace(/\s+/g, ' ').slice(0, 70));
    }
  }
  throw new Error(failures.join(' | ').slice(0, 240));
}

async function askGroq(key, prompt) {
  const failures = [];
  for (const model of GROQ_MODELS) {
    try {
      const data = await postJson(GROQ_HOST, {
        model, temperature: 0,
        max_tokens: 700, response_format: { type: 'json_object' },
        messages: [{ role: 'user', content: prompt }],
      }, { 'Content-Type': 'application/json', Authorization: 'Bearer ' + key }, 20000);
      const text = data && data.choices && data.choices[0] && data.choices[0].message &&
        data.choices[0].message.content;
      if (text) return text;
      failures.push(model + ': no text');
    } catch (error) {
      if (/key rejected/.test(error.message)) throw error;
      failures.push(model + ': ' + String(error.message).replace(/\s+/g, ' ').slice(0, 70));
    }
  }
  throw new Error(failures.join(' | ').slice(0, 240));
}

export function parseReply(text) {
  let cleaned = String(text || '').trim();
  const fence = cleaned.match(/```(?:json)?\s*([\s\S]+?)\s*```/);
  if (fence) cleaned = fence[1];
  try {
    return JSON.parse(cleaned);
  } catch (error) {
    const start = cleaned.indexOf('{');
    const end = cleaned.lastIndexOf('}');
    if (start === -1 || end <= start) throw new Error('reply was not JSON');
    return JSON.parse(cleaned.slice(start, end + 1));
  }
}

/* Dates the answer states must be dates the passage states. A model asked to give a
   date will sometimes supply one for a figure the corpus never dated, which is the
   invention this project refuses. Anything date-shaped in the answer that is not in
   the cited passage is caught here. */
const MONTHS = '(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|' +
  '\u064a\u0646\u0627\u064a\u0631|\u0641\u0628\u0631\u0627\u064a\u0631|\u0645\u0627\u0631\u0633|' +
  '\u0623\u0628\u0631\u064a\u0644|\u0627\u0628\u0631\u064a\u0644|\u0645\u0627\u064a\u0648|' +
  '\u064a\u0648\u0646\u064a\u0648|\u064a\u0648\u0644\u064a\u0648|\u0623\u063a\u0633\u0637\u0633|' +
  '\u0627\u063a\u0633\u0637\u0633|\u0633\u0628\u062a\u0645\u0628\u0631|\u0623\u0643\u062a\u0648\u0628\u0631|' +
  '\u0627\u0643\u062a\u0648\u0628\u0631|\u0646\u0648\u0641\u0645\u0628\u0631|\u062f\u064a\u0633\u0645\u0628\u0631)';
const DATE_LIKE = new RegExp(
  '\\d{1,2}\\s*' + MONTHS + '\\s*\\d{4}|' + MONTHS + '\\s*\\d{4}|' +
  '\\d{4}-\\d{2}-\\d{2}|\\d{1,2}[-/.]\\d{1,2}[-/.]\\d{2,4}', 'gi');

export function inventedDates(answer, passage) {
  const haystack = squash(passage).toLowerCase();
  const found = String(answer || '').match(DATE_LIKE) || [];
  return found.filter(function (d) { return haystack.indexOf(squash(d).toLowerCase()) === -1; });
}

/* A source named in the answer must be a source in the cited passages: an appendix
   letter, a section number, a page number. A missing date is visible; a made-up
   appendix is not, and it is worse in front of a reader who checks. */
const SOURCE_REF = [
  [/appendix\s+([a-z])\b/gi, function (v) { return new RegExp('appendix\\s+' + v + '\\b', 'i'); }],
  [/(?:section|قسم)\s*(\d+)/gi, function (v) { return new RegExp('section:?\\s*' + v + '\\b', 'i'); }],
  [/(?:page|صفحة)\s*(\d+)/gi, function (v) { return new RegExp('page\\s*' + v + '\\b', 'i'); }]
];

export function inventedSources(answer, passages) {
  const hay = squash(passages).toLowerCase();
  const bad = [];
  const text = String(answer || '');
  SOURCE_REF.forEach(function (pair) {
    const re = pair[0];
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(text)) !== null) {
      const probe = pair[1](m[1].toLowerCase());
      if (!probe.test(hay)) bad.push(m[0].trim());
    }
  });
  return bad;
}

function passagesFor(chunks, ids) {
  const blocks = [];
  const index = {};
  ids.forEach((id, i) => {
    const chunk = chunks[id];
    if (!chunk) return;
    const label = 'P' + (i + 1);
    index[label] = chunk;
    const pages = (chunk.pages || []).join(', ');
    const damaged = (chunk.direction_damaged || []).length
      ? '\n(direction-damaged lines in this passage, do not quote them as clean)'
      : '';
    blocks.push(`[${label}] section: ${chunk.section || 'front matter'} · page ${pages} · chunk ${id}${damaged}\n${chunk.text}`);
  });
  return { passages: blocks.join('\n\n'), index };
}

/* -> { out, branch, reason } where out is the same shape the page uses. */
export async function answerGenerative(question, engine, chunks, env, timeoutMs) {
  const key = env && env.LLM_API_KEY;
  const provider = detectProvider(key);
  if (!provider) {
    return { out: engine.answer(question), branch: 'extractive', reason: 'unrecognised key shape', note: busyNote(question) };
  }
  let reply;
  let index = {};
  let passages = '';
  try {
    // Ten passages, not five: this engine carries the page's BM25 index, which is
    // weaker than the Python hybrid, and the chunk that holds the fact sits as far
    // down as rank 9 for a colloquial question. The Python branch keeps its five.
    const ids = engine.rankedIds(question).slice(0, 10);
    const built = passagesFor(chunks, ids);
    index = built.index;
    passages = built.passages;
    const prompt = PROMPT.replace('{question}', question).replace('{passages}', passages);
    try {
      const raw = provider === 'gemini' ? await askGemini(key, prompt) : await askGroq(key, prompt);
      reply = parseReply(raw);
    } catch (primaryError) {
      // A second free provider, before giving up on the model entirely. It runs only
      // when a key for the other provider is configured.
      const second = provider === 'gemini' ? (env && env.GROQ_API_KEY) : null;
      if (!second) throw primaryError;
      const raw = await askGroq(second, prompt);
      reply = parseReply(raw);
      console.log('generative: primary failed (' + String(primaryError.message).slice(0, 120) +
                  '), answered by the second provider');
    }
  } catch (error) {
    console.log('generative: no provider answered: ' + String(error.message).slice(0, 200));
    return { out: engine.answer(question), branch: 'extractive', reason: String(error.message).slice(0, 200), note: busyNote(question) };
  }

  if (reply && reply.decline) {
    const out = engine.decline(question, 'the model found no answer in the retrieved passages');
    return { out, branch: 'generative', reason: null };
  }
  if (saysNotStated(reply && reply.answer)) {
    const out = engine.decline(question, 'the model said the passages do not state it');
    return { out, branch: 'generative', reason: null };
  }

  let span = String((reply && reply.evidence) || '').trim();
  let label = String((reply && reply.passage) || '').trim();
  let chunk = index[label] || index[label.toUpperCase()];
  if (!chunk) {
    return { out: engine.answer(question), branch: 'extractive', reason: 'the model cited a passage that was not retrieved', note: busyNote(question) };
  }
  const badDates = inventedDates((reply && reply.answer) || '', chunk.text)
    .concat(inventedSources((reply && reply.answer) || '', passages));
  if (badDates.length) {
    try {
      const retryPrompt = PROMPT.replace('{question}', question).replace('{passages}', passages) +
        '\n\nYour previous reply carried detail the passages do not: ' +
        badDates.slice(0, 3).join(', ') + '. Use only dates and sources that appear in the passages, ' +
        'and do not name an appendix, section or page the passages do not contain.';
      const raw3 = provider === 'gemini' ? await askGemini(key, retryPrompt) : await askGroq(key, retryPrompt);
      const third = parseReply(raw3);
      if (third && third.decline) {
        return { out: engine.decline(question, 'the model found no answer in the retrieved passages'), branch: 'generative', reason: null };
      }
      if (third && !saysNotStated(third.answer)) {
        reply = third;
        span = String(third.evidence || '').trim();
        label = String(third.passage || '').trim();
        chunk = index[label] || index[label.toUpperCase()];
      }
    } catch (error) { /* the check below decides */ }
    if (!chunk || inventedDates(reply.answer || '', chunk.text).length ||
        inventedSources(reply.answer || '', passages).length) {
      return { out: engine.answer(question), branch: 'extractive',
               reason: 'the model dated a figure the passage does not date',
               note: busyNote(question) };
    }
  }

  if (!span || squash(chunk.text).indexOf(squash(span)) === -1) {
    // One retry, with the rejection told to the model: a quote that is nearly right
    // is the common failure, and asking again for the exact characters is cheaper
    // than dropping to the extractive answer. Bounded to one extra call.
    try {
      const retryPrompt = PROMPT.replace('{question}', question).replace('{passages}', passages) +
        '\n\nYour previous reply was rejected because its "evidence" is not copied ' +
        'character for character from the passage you named. Reply again with the exact ' +
        'characters, taken from one passage only, or set "decline": true.';
      const raw2 = provider === 'gemini' ? await askGemini(key, retryPrompt) : await askGroq(key, retryPrompt);
      const second = parseReply(raw2);
      if (second && second.decline) {
        return { out: engine.decline(question, 'the model found no answer in the retrieved passages'), branch: 'generative', reason: null };
      }
      if (saysNotStated(second && second.answer)) {
        return { out: engine.decline(question, 'the model said the passages do not state it'), branch: 'generative', reason: null };
      }
      span = String((second && second.evidence) || '').trim();
      label = String((second && second.passage) || '').trim();
      chunk = index[label] || index[label.toUpperCase()];
      reply = second;
    } catch (error) {
      return { out: engine.answer(question), branch: 'extractive', reason: String(error.message).slice(0, 120) };
    }
    if (!chunk || !span || squash(chunk.text).indexOf(squash(span)) === -1) {
      return { out: engine.answer(question), branch: 'extractive', reason: 'the model quoted words that are not in the passage it cited', note: busyNote(question) };
    }
  }
  // Every passage the answer draws on, each with the quote that supports it. Only
  // citations whose quote is verbatim in the passage they name survive: a citation
  // that cannot be checked from the reply is worse than a citation left out.
  const sources = [{ section: chunk.section, pages: chunk.pages, chunk: chunk.id, quote: span, text: chunk.text }];
  const extra = Array.isArray(reply && reply.citations) ? reply.citations : [];
  for (const citation of extra) {
    if (sources.length >= 3) break;
    const citedLabel = String((citation && citation.passage) || '').trim();
    const citedQuote = String((citation && citation.evidence) || '').trim();
    const citedChunk = index[citedLabel] || index[citedLabel.toUpperCase()];
    if (!citedChunk || !citedQuote) continue;
    if (sources.some(function (s) { return s.chunk === citedChunk.id; })) continue;
    if (squash(citedChunk.text).indexOf(squash(citedQuote)) === -1) continue;
    sources.push({ section: citedChunk.section, pages: citedChunk.pages, chunk: citedChunk.id, quote: citedQuote, text: citedChunk.text });
  }

  const out = {
    status: 'answered',
    question,
    answer: String((reply && reply.answer) || '').trim(),
    quote: span,
    section: chunk.section,
    pages: chunk.pages,
    chunk: chunk.id,
    sources,
    evidence_damaged: (chunk.direction_damaged || []).length > 0,
  };
  return { out, branch: 'generative', reason: null };
}
