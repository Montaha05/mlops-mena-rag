/* Run the 20 evaluation questions through the browser answer layer and grade them
   with the same rule evaluate_answers.py uses.

   node demo/parity.js            # table
   node demo/parity.js --json     # rows, for comparing against the Python run
*/
'use strict';
const fs = require('fs');
const path = require('path');

global.window = {};
require(path.join(__dirname, 'data.js'));
require(path.join(__dirname, 'eval-set.js'));
const DATA = global.window.RAG_DATA;
const EVAL = global.window.EVAL_SET;
const Rag = require(path.join(__dirname, 'answer.js'));

function norm(s) {
  s = String(s || '').toLowerCase();
  s = s.replace(/[\u0660-\u0669]/g, d => String(d.charCodeAt(0) - 0x0660));
  s = s.replace(/[\u2013\u2014\u2212]/g, '-');
  s = s.replace(/[,،]/g, '');
  return s.replace(/\s+/g, ' ').trim();
}

function grade(q, out) {
  if (q.scope === 'out') {
    return out.status === 'declined' ? ['PASS', 'declined'] : ['FAIL', 'answered an out-of-scope question'];
  }
  if (out.status === 'declined') return ['FAIL', 'declined an answerable question'];
  const quote = norm(out.quote);
  const missing = q.keys.filter(k => quote.indexOf(norm(k)) === -1);
  if (missing.length) return ['FAIL', 'quote lacks ' + JSON.stringify(missing)];
  return ['PASS', 'quoted the fact'];
}

const ex = new Rag.Extractive(DATA);
const rows = EVAL.questions.map(q => {
  const out = ex.answer(q.question, 0.5, 1);
  const [verdict, why] = grade(q, out);
  return {
    id: q.id, scope: q.scope, lang: q.lang, status: out.status, verdict, why,
    coverage: out.coverage !== undefined ? out.coverage : out.best_coverage,
    chunk: out.chunk || out.closest_chunk, section: out.section, pages: out.pages,
    quote: out.quote || out.closest, evidence_damaged: !!out.evidence_damaged,
    message: out.message
  };
});

// --ask <question> answers one arbitrary question, for the parity probes in
// eval/check_parity.py: the same Arabic phrasing must give the same answer here
// and in the Python engine, whatever the question set says.
const askIndex = process.argv.indexOf('--ask');
if (askIndex !== -1 && process.argv[askIndex + 1]) {
  const q = process.argv[askIndex + 1];
  const out = new Rag.Extractive(DATA).answer(q);
  process.stdout.write(JSON.stringify({
    question: q, status: out.status, quote: out.quote || null,
    chunk: out.chunk || null, message: out.message || null
  }, null, 1));
  process.exit(0);
}

if (process.argv.includes('--json')) {
  process.stdout.write(JSON.stringify(rows, null, 1));
} else {
  const pass = rows.filter(r => r.verdict === 'PASS').length;
  const inScope = rows.filter(r => r.scope === 'in');
  const out = rows.filter(r => r.scope === 'out');
  console.log(`questions: ${rows.length} · pass ${pass}/${rows.length}`);
  console.log(`in scope: ${inScope.filter(r => r.verdict === 'PASS').length}/${inScope.length} · ` +
              `out of scope: ${out.filter(r => r.verdict === 'PASS').length}/${out.length}\n`);
  for (const r of rows) {
    const cov = r.coverage === null || r.coverage === undefined ? '  - ' : Number(r.coverage).toFixed(2);
    console.log(`${r.id} ${r.scope.padEnd(4)} ${String(r.lang).padEnd(6)} ${r.status.padEnd(9)} ` +
                `${cov.padStart(5)} ${r.verdict.padEnd(5)} ${r.chunk || '-'} ${r.why.slice(0, 46)}`);
  }
}
