/* The page: take a question, ask the answer layer, show the quote and its source.

   No framework and no network. `data.js` holds the 50 chunks, `answer.js` is the
   port of the Python answer layer, and this file only touches the DOM.

   The examples are chosen, not arbitrary: each of the three was checked against
   the engine and returns a quote with no direction damage. A question whose quote
   comes back scrambled is not offered, because a scrambled first click reads as a
   broken page even when the quote is exactly what the file holds. */
(function () {
  'use strict';

  var EXAMPLES = [
    'How many LinkedIn followers does MLOps MENA have?',
    'مين بيقود فريق MLOps MENA؟',
    'What is the Book Club reading?'
  ];

  var OUT_OF_SCOPE = 'Who is the CEO of OpenAI?';

  var ex = new RagAnswer.Extractive(window.RAG_DATA);
  var byId = {};
  window.RAG_DATA.chunks.forEach(function (c) { byId[c.id] = c; });

  var form = document.getElementById('ask');
  var input = document.getElementById('q');
  var result = document.getElementById('result');
  var examples = document.getElementById('examples');

  EXAMPLES.forEach(function (text) {
    examples.appendChild(exampleButton(text, false));
  });
  examples.appendChild(exampleButton(OUT_OF_SCOPE, true));

  function exampleButton(text, off) {
    var b = document.createElement('button');
    b.type = 'button';
    b.className = off ? 'plain off' : 'plain';
    b.dir = 'auto';
    b.textContent = off ? text + ' — not in the document' : text;
    b.addEventListener('click', function () {
      input.value = text;
      ask(text);
    });
    return b;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  /* The source passage, with the quoted lines marked. The quote is a verbatim
     run of consecutive lines, so it can be located by matching line by line. */
  function sourcePassage(chunk, quote) {
    var lines = chunk.text.split('\n');
    var quoted = quote.split('\n').map(function (l) { return l.trim(); });
    var start = -1;
    for (var i = 0; i < lines.length; i++) {
      var ok = true;
      for (var j = 0; j < quoted.length; j++) {
        if ((lines[i + j] || '').trim() !== quoted[j]) { ok = false; break; }
      }
      if (ok) { start = i; break; }
    }
    // one element per line, each with its own direction: a line that is mostly
    // Arabic reads right to left, a line that is mostly Latin reads left to
    // right, and neither re-orders the other
    var wrap = el('div', 'source');
    for (var k = 0; k < lines.length; k++) {
      var line = lines[k];
      var row = el('div');
      row.dir = 'auto';
      if (k === 0 && /^\[.*\]$/.test(line.trim())) {
        row.className = 'head';
        row.textContent = line;
      } else if (start !== -1 && k >= start && k < start + quoted.length) {
        var mark = el('mark');
        mark.textContent = line || ' ';
        row.appendChild(mark);
      } else {
        row.textContent = line || ' ';
      }
      wrap.appendChild(row);
    }
    return wrap;
  }

  function renderAnswer(out) {
    result.textContent = '';
    var card = el('div', 'card');

    if (out.status === 'answered') {
      card.appendChild(el('p', 'status', 'الإجابة من الملف · answered from the document'));

      var quote = el('blockquote', null, out.quote);
      quote.dir = 'auto';
      card.appendChild(quote);

      var cite = el('p', 'cite');
      cite.dir = 'auto';
      cite.appendChild(el('span', null, out.section || 'front matter'));
      cite.appendChild(el('span', 'dot', '·'));
      cite.appendChild(el('span', null, 'page ' + (out.pages || []).join(', ')));
      cite.appendChild(el('span', 'dot', '·'));
      cite.appendChild(el('span', null, 'chunk ' + out.chunk));
      card.appendChild(cite);

      if (out.evidence_damaged && out.damage_note) {
        card.appendChild(el('p', 'note', out.damage_note));
      }

      var details = el('details');
      // a flagged line is worth showing without a click: the reader needs to see
      // what the damage looks like to judge the quote
      if (out.evidence_damaged) details.open = true;
      details.appendChild(el('summary', null, 'الاقتباس من الملف · source passage'));
      details.appendChild(sourcePassage(byId[out.chunk], out.quote));
      card.appendChild(details);
    } else {
      card.appendChild(el('p', 'status declined', 'مش موجود في الملف · not in the document'));
      var message = el('p', 'message', out.message);
      message.dir = 'auto';
      card.appendChild(message);
      if (out.why) card.appendChild(el('p', 'why', 'Why: ' + out.why));
    }

    result.appendChild(card);
  }

  function ask(question) {
    question = (question || '').trim();
    if (!question) return;
    renderAnswer(ex.answer(question, 0.5, 1));
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    ask(input.value);
  });

  // a shared link can carry the question: ?q=...
  var preset = new URLSearchParams(window.location.search).get('q');
  if (preset) {
    input.value = preset;
    ask(preset);
  } else {
    input.focus();
  }
}());
