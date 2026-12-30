/* The Telegram bot, as a Cloudflare Worker: a webhook, not a polling loop.

   It answers with the SAME engine the published page uses - `../demo/answer.js`
   over `../demo/data.js`, the port that `check_parity.py` keeps honest - so the
   bot cannot answer differently from the page or from the Python.

   Two secrets, both from Worker secrets, never from this file:
     TELEGRAM_BOT_TOKEN         from BotFather
     TELEGRAM_WEBHOOK_SECRET    the secret_token you pass to setWebhook

   Routes:
     POST /telegram   the webhook (Telegram only: the secret header is checked)
     GET  /           a health line
*/
import './shim.js';
import '../demo/data.js';
import * as answerModule from '../demo/answer.js';
import { answerGenerative } from './generative.js';

/* The page script exports itself the CommonJS way (`module.exports`) because it
   was written for a <script> tag; a bundler hands that back as the default. */
const Rag = answerModule.default || globalThis.RagAnswer || answerModule;

const API = 'https://api.telegram.org/bot';
const MAX_TEXT = 3800;          // Telegram's cap is 4096; leave room

let engine = null;
function getEngine() {
  if (!engine) engine = new Rag.Extractive(globalThis.RAG_DATA);
  return engine;
}

/* Chunks by id, for the generative branch's passages. Built once. */
let chunkIndex = null;
function getChunks() {
  if (!chunkIndex) {
    chunkIndex = {};
    for (const chunk of globalThis.RAG_DATA.chunks || []) chunkIndex[chunk.id] = chunk;
  }
  return chunkIndex;
}

/* Which branch answers is a Worker setting, not a code change:
     ANSWER_BRANCH=generative   the model answers, the extractive path is the floor
     anything else (the default) the extractive path answers, exactly as before
   LLM_API_KEY holds the provider key; it is never read from the repository. */
export function branch(env) {
  return env && env.ANSWER_BRANCH === 'generative' && env.LLM_API_KEY
    ? 'generative' : 'extractive';
}

/* Telegram shows whatever it is given; no parse_mode is set, so nothing is
   interpreted. Markdown emphasis characters would still read as noise, so they
   are removed rather than escaped. */
export function plain(text) {
  return String(text || '')
    .replace(/[*_`~]+/g, '')
    .replace(/^\s*[-•]\s+/gm, '· ')
    .trim();
}

export function renderAnswer(out) {
  let text;
  if (out.status === 'answered') {
    const where = [out.section || 'front matter'];
    if (out.pages && out.pages.length) where.push('page ' + out.pages.join(', '));
    if (out.chunk) where.push('chunk ' + out.chunk);
    text = '«' + plain(out.quote) + '»\n\n— ' + where.join(' · ');
    if (out.evidence_damaged && out.damage_note) {
      text += '\n\nNote: ' + plain(out.damage_note);
    }
  } else {
    text = plain(out.message);
    if (out.why) text += '\n\n(why: ' + plain(out.why) + ')';
  }
  return text.length > MAX_TEXT ? text.slice(0, MAX_TEXT - 1) + '…' : text;
}

export function answerText(question) {
  return renderAnswer(getEngine().answer(question, 0.5, 1));
}

function timingSafeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

async function send(token, chatId, text) {
  const response = await fetch(`${API}${token}/sendMessage`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chat_id: chatId, text, parse_mode: 'HTML' }),
  });
  if (!response.ok) {
    // Telegram's own description is the diagnosis ("chat not found", "message is
    // too long"). It carries no secret, and the URL is never logged.
    let why = '';
    try {
      const body = await response.json();
      why = body && body.description ? ': ' + String(body.description).slice(0, 120) : '';
    } catch (error) { /* body was not JSON; the status is enough */ }
    console.log(`sendMessage failed: HTTP ${response.status}${why}`);
  }
}

/* A generative answer says what it found in its own words, then shows the words it
   relied on and where they are, and which branch answered. */
/* Telegram is given HTML, so every piece of text that comes from the corpus or the
   model is escaped. The layout is: the answer, one source line, then the verbatim
   quote folded into an expandable blockquote. The branch is named only when the
   extractive path answered, and then in one sentence. */
export function esc(text) {
  return String(text || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

const LIMIT = 3800;                       // Telegram's cap is 4096; keep headroom

/* A figure the corpus dates should carry its date where it can be seen, not only
   inside the folded quote. This finds a date or a checked marker already written in
   the quoted line and repeats it verbatim in the source line. If the quote has none,
   nothing is added - no date is ever invented. */
const DATE_MARK = /(\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})|(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?,?\s+\d{4})|(checked\s+\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})/i;

export function datedMarker(quote) {
  // Only a date written on the same line as a figure counts: a date elsewhere in the
  // chunk may belong to something else, and repeating it would date the wrong fact.
  for (const line of String(quote || '').split('\n')) {
    const found = line.match(DATE_MARK);
    if (!found) continue;
    if (/\d/.test(line.replace(found[0], ''))) return found[0].trim();
  }
  return '';
}
                       // Telegram's cap is 4096; keep headroom

/* The corpus names a section bilingually - "2. Statistics - community size (الأرقام)"
   - so the source line takes the half that matches the answer's language, without the
   numbering. Nothing is invented: with no Arabic half, the English one stands. */
export function sectionLabel(section, arabic) {
  let name = String(section || '').replace(/^\s*\d+[.)]\s*/, '').trim();
  const arabicPart = name.match(/\(([^)]*[\u0600-\u06FF][^)]*)\)/);
  if (arabic) {
    if (arabicPart) return arabicPart[1].trim();
    const after = name.split('/');
    if (after.length > 1 && /[\u0600-\u06FF]/.test(after[1])) return after[1].trim();
    return name;
  }
  name = name.replace(/\([^)]*\)/g, '').trim();
  return name.split(' \u2014 ')[0].split(' / ')[0].trim() || name;
}

/* An appendix chunk is labelled by its own heading letter, not by the section
   heading the file gave the page: "Appendix A" reads as "الملحق أ" in Arabic. Only
   a chunk whose section is an appendix is relabelled, so a passing mention of an
   appendix elsewhere changes nothing. */
const ARABIC_LETTER = { A: 'أ', B: 'ب', C: 'ج', D: 'د', E: 'ه' };

export function appendixLabel(section, text, arabic, quote) {
  if (!/appendix/i.test(String(section || ''))) return '';
  const body = String(text || '');
  const firstLine = String(quote || '').split('\n')[0];
  const at = firstLine ? body.indexOf(firstLine) : -1;
  let before = '';
  let any = '';
  let offset = 0;
  body.split('\n').forEach(function (line) {
    // A bracketed line is the page header the cleaner added, not a heading: its
    // "Appendix C" names the section, not the appendix the quoted text sits under.
    const found = /^\s*\[/.test(line) ? null : line.match(/Appendix\s+([A-Z])\b/);
    if (found) {
      if (at >= 0 && offset <= at) before = found[1];
      if (!any) any = found[1];
    }
    offset += line.length + 1;
  });
  const letter = before || any;
  if (!letter) return '';
  return arabic ? 'الملحق ' + (ARABIC_LETTER[letter] || letter) : 'Appendix ' + letter;
}

export function renderBranch(done) {
  const out = done.out || {};
  const arabic = /[\u0600-\u06FF]/.test(String(out.question || ''));
  const label = arabic ? 'المصدر' : 'Source';
  const pageWord = arabic ? 'صفحة' : 'page';
  const sources = (out.sources && out.sources.length) ? out.sources
    : [{ section: out.section, pages: out.pages, quote: out.quote }];
  // One line for every passage the answer used, in the order it used them.
  const whereParts = sources.map(function (item) {
    const where = appendixLabel(item.section, item.text, arabic, item.quote) ||
      (item.section ? sectionLabel(item.section, arabic) : (arabic ? 'المقدمة' : 'front matter'));
    const pages = (item.pages || []).join(', ');
    return where + (pages ? ' · ' + pageWord + ' ' + pages : '');
  });
  // The source line is metadata, not part of the answer: italic sets it apart without
  // shouting, and it keeps the three-part shape (answer, source, quote) intact.
  const source = '<i>' + esc(label + ': ' + whereParts.join(' · ')) + '</i>';

  if (out.status !== 'answered') {
    let text = esc(plain(out.message));
    if (done.branch !== 'generative') text += '\n\n' + esc(done.note || '');
    return text.trim();
  }

  const quote = esc(plain(out.quote));
  const answer = esc(plain(out.answer || ''));

  if (done.branch === 'generative') {
    // Every cited passage is quoted, stacked in the one folded block with a blank
    // line between. The source line is never dropped; the quotes are, if they
    // would push the message past the limit.
    const quotes = sources.map(function (item) { return esc(plain(item.quote)); })
      .filter(function (q) { return q; });
    const folded = '<blockquote expandable>' + quotes.join('\n\n') + '</blockquote>';
    let text = (answer ? answer + '\n\n' : '') + source + '\n\n' + folded;
    if (text.length > LIMIT) text = (answer ? answer + '\n\n' : '') + source;
    if (text.length > LIMIT) text = text.slice(0, LIMIT - 1) + '\u2026';
    return text;
  }

  // The extractive path stands in: the quote is the answer, and one sentence says why.
  const marker = datedMarker(out.quote);
  const sourceDated = marker ? source.replace('</i>', ' \u00b7 ' + esc(marker) + '</i>') : source;
  let text = quote + '\n\n' + sourceDated + (done.note ? '\n\n' + esc(done.note) : '');
  if (text.length > LIMIT) text = text.slice(0, LIMIT - 1) + '\u2026';
  return text;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === 'GET' && url.pathname === '/') {
      return new Response('MLOps MENA bot: webhook at POST /telegram\n', { status: 200 });
    }
    if (url.pathname !== '/telegram') return new Response('not found', { status: 404 });
    if (request.method !== 'POST') return new Response('method not allowed', { status: 405 });

    const secret = request.headers.get('X-Telegram-Bot-Api-Secret-Token') || '';
    if (!env.TELEGRAM_WEBHOOK_SECRET ||
        !timingSafeEqual(secret, env.TELEGRAM_WEBHOOK_SECRET)) {
      return new Response('forbidden', { status: 403 });
    }

    let update;
    try {
      update = await request.json();
    } catch (error) {
      return new Response('bad request', { status: 400 });
    }

    const message = update.message || {};
    const text = (message.text || '').trim();
    const chatId = message.chat && message.chat.id;
    if (!text || chatId === undefined || chatId === null) {
      return new Response('ignored', { status: 200 });
    }

    console.log(`update ${update.update_id} chat ${chatId} chars ${text.length}`);

    let reply;
    if (text.startsWith('/start') || text.startsWith('/help')) {
      // The first thing a new user sees: what it answers, and two questions to try.
      reply = '<b>بوت بيجاوب من قاعدة معرفة MLOps MENA</b> (١٩ صفحة، عربي وإنجليزي). ' +
              'كل إجابة اقتباس من الملف مع القسم والصفحة، ولو الإجابة مش موجودة بقول كده ' +
              'وبوجّهك لقنوات المجتمع.\n\n' +
              'كل رد بيجي على تلات أجزاء: الإجابة، وبعدها سطر المصدر (القسم والصفحة)، ' +
              'وبعدها الاقتباس مطوي، دوس عليه يتفتح.\n\n' +
              '<b>جرّب:</b>\n• كام عدد الـroadmaps؟\n' +
              '• How many LinkedIn followers does MLOps MENA have?\n\n' +
              'Ask in Arabic or English; the answer comes back as a quote with its section and page.';
    } else if (text.startsWith('/about')) {
      reply = 'بوت مبني على قاعدة معرفة MLOps MENA (19 صفحة، عربي وإنجليزي): بحث BM25 ومحرك ' +
              'اقتباس بدون أي موديل لغوي، فكل إجابة نص من الملف نفسه.\n\n' +
              'Built on the MLOps MENA knowledge base: BM25 search plus a quote-only answer ' +
              'layer with no language model, so every answer is text from the document itself.';
    } else if (branch(env) === 'generative') {
      try {
        const done = await answerGenerative(text, getEngine(), getChunks(), env, 20000);
        reply = renderBranch(done);
        console.log('generative: branch ' + done.branch +
                    (done.reason ? ' fallback(' + done.reason + ')' : '') +
                    ' chars ' + reply.length);
      } catch (error) {
        reply = answerText(text) + '\n\n- answered by the extractive branch';
        console.log('generative failed: ' + String(error && error.message).slice(0, 120));
      }
    } else {
      try {
        reply = answerText(text);
      } catch (error) {
        reply = 'Something went wrong on my side. Try again, or ask the community: ' +
                'hello@mlopsmena.com';
        console.log('answer failed: ' + String(error && error.message).slice(0, 120));
      }
    }

    console.log('reply: ' + reply.slice(0, 1500));
    try {
      await send(env.TELEGRAM_BOT_TOKEN, chatId, reply);
    } catch (error) {
      console.log('send failed: ' + String(error && error.message).slice(0, 120));
    }
    // always 200: a non-2xx makes Telegram retry the same update
    return new Response('ok', { status: 200 });
  },
};
