/* Prove the bot's reply is the page's answer, without Telegram and without a network.

   Imports the worker the way Cloudflare does, calls its exported answerText() for
   the 20 evaluation questions, and compares each reply with what demo/answer.js
   produces directly. It also drives the worker's fetch() with a forged update and
   checks that a request without the secret header is refused.

     node selfcheck.js
*/
import './shim.js';
import '../demo/data.js';
import * as answerModule from '../demo/answer.js';
import '../demo/eval-set.js';

const Rag = answerModule.default || globalThis.RagAnswer || answerModule;

const worker = (await import('./worker.js')).default;
const { answerText, renderAnswer } = await import('./worker.js');
const engine = new Rag.Extractive(globalThis.RAG_DATA);
const questions = globalThis.EVAL_SET.questions;

let mismatches = 0;
for (const q of questions) {
  const direct = renderAnswer(engine.answer(q.question, 0.5, 1));
  if (direct !== answerText(q.question)) {
    mismatches += 1;
    console.log('MISMATCH ' + q.id);
  }
}
console.log(`questions: ${questions.length} · bot replies identical to the page: ` +
            `${questions.length - mismatches}/${questions.length}`);

const forged = new Request('https://bot.example/telegram', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ update_id: 1, message: { text: 'hi', chat: { id: 1 } } }),
});
const refused = await worker.fetch(forged, { TELEGRAM_WEBHOOK_SECRET: 'expected' });
const wrongSecret = await worker.fetch(new Request('https://bot.example/telegram', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', 'X-Telegram-Bot-Api-Secret-Token': 'nope' },
  body: JSON.stringify({ update_id: 2, message: { text: 'hi', chat: { id: 1 } } }),
}), { TELEGRAM_WEBHOOK_SECRET: 'expected' });
console.log(`webhook without secret: HTTP ${refused.status} (want 403)`);
console.log(`webhook with wrong secret: HTTP ${wrongSecret.status} (want 403)`);

globalThis.fetch = async () => new Response('{"ok":true}', { status: 200 });
const good = await worker.fetch(new Request('https://bot.example/telegram', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', 'X-Telegram-Bot-Api-Secret-Token': 'expected' },
  body: JSON.stringify({ update_id: 3, message: { text: 'Who founded MLOps MENA?', chat: { id: 1 } } }),
}), { TELEGRAM_WEBHOOK_SECRET: 'expected', TELEGRAM_BOT_TOKEN: 'unused' });
console.log(`webhook with the right secret: HTTP ${good.status} (want 200)`);

const ok = mismatches === 0 && refused.status === 403 && wrongSecret.status === 403 &&
           good.status === 200;
console.log(ok ? 'SELFCHECK PASSED' : 'SELFCHECK FAILED');
process.exit(ok ? 0 : 1);
