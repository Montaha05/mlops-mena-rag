/* The answer layer, in the browser. A port of answer.py and retrieval.py.

   Everything here is the same arithmetic as the Python: the same Arabic folding,
   the same tokeniser, the same BM25, the same window scoring, the same gate and
   the same refusal text. Nothing is generated; an answer is a verbatim quote from
   a chunk, with its section and page.

   The one thing that is not the same is the retrieval method. Python fuses BM25
   with a dense E5 model; a static page has no model to run, so this uses BM25
   alone, which is a method the Python already supports (`--method bm25`). On the
   20 evaluation questions the two produce the same pass/fail table; see
   docs/demo-parity.md.

   Loaded as a plain script: `window.RagAnswer`. Under Node: module.exports. */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.RagAnswer = api;
}(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // ---------------------------------------------------------------- folding
  var ALEF = { 0x0622: 'ا', 0x0623: 'ا', 0x0625: 'ا', 0x0671: 'ا' };
  var YA = { 0x0649: 'ي', 0x06CC: 'ي' };
  var TA = { 0x0629: 'ه' };
  var TASHKEEL = [0x064B, 0x064C, 0x064D, 0x064E, 0x064F, 0x0650, 0x0651, 0x0652,
                  0x0653, 0x0654, 0x0655, 0x0670];

  function normalise(text) {
    var t = String(text).normalize('NFKC');
    t = t.replace(/[\u0660-\u0669]/g, function (d) { return String(d.charCodeAt(0) - 0x0660); });
    t = t.replace(/[\u06F0-\u06F9]/g, function (d) { return String(d.charCodeAt(0) - 0x06F0); });
    t = t.replace(/\u0640/g, '');
    t = t.replace(/[؛؟،٫٬-٭۔«»“”]/g, ' ');
    t = t.toLowerCase();
    var out = '';
    for (var i = 0; i < t.length; i++) {
      var ch = t[i];
      var o = t.charCodeAt(i);
      if (TASHKEEL.indexOf(o) !== -1) continue;
      out += ALEF[o] || YA[o] || TA[o] || ch;
    }
    return out;
  }

  var WORD = /[0-9a-z\u0600-\u06FF]+/g;

  function tokenise(text) {
    return normalise(text).match(WORD) || [];
  }

  var STOP = {};
  ('a an the is are was were do does did can could should would i you we they he she it ' +
   'of in on at to for from with by about as that this these those there here what which ' +
   'who whom whose when where why how much many my our your their its and or but ' +
   'if then than so such not no yes please tell give show me know long take takes ' +
   'من في على عن إلى الى مع بدون عند لدي هل ما ماذا متى ايمتى إمتى فين وين كام كم كمية ' +
   'ايه إيه هو هي هم انا أنا انت أنت احنا إحنا ازاي إزاي عشان علشان ده دي دا دة كده ' +
   'و او أو لكن بس يعني فيه فيها كان كانت يكون تكون ال لي له لها بي با')
    .split(/\s+/).forEach(function (w) { if (w) STOP[w] = true; });

  function contentTerms(text) {
    return tokenise(text).filter(function (t) { return !STOP[t] && t.length > 1; });
  }

  // ------------------------------------------------------------------- BM25
  function BM25(docs, k1, b) {
    this.k1 = k1 === undefined ? 1.2 : k1;
    this.b = b === undefined ? 0.75 : b;
    this.docs = docs.map(tokenise);
    this.N = this.docs.length;
    var total = 0;
    this.tf = [];
    for (var i = 0; i < this.N; i++) {
      var counts = {};
      for (var j = 0; j < this.docs[i].length; j++) {
        var t = this.docs[i][j];
        counts[t] = (counts[t] || 0) + 1;
      }
      this.tf.push(counts);
      total += this.docs[i].length;
    }
    this.avg = total / Math.max(1, this.N);
    var df = {};
    for (var d = 0; d < this.N; d++) {
      for (var key in this.tf[d]) df[key] = (df[key] || 0) + 1;
    }
    this.df = df;
    this.idf = {};
    for (var term in df) {
      this.idf[term] = Math.log(1 + (this.N - df[term] + 0.5) / (df[term] + 0.5));
    }
  }

  BM25.prototype.scores = function (query) {
    var q = tokenise(query);
    var out = new Float64Array(this.N);
    for (var k = 0; k < q.length; k++) {
      var idf = this.idf[q[k]];
      if (idf === undefined) continue;
      for (var i = 0; i < this.N; i++) {
        var f = this.tf[i][q[k]] || 0;
        if (!f) continue;
        var dl = this.docs[i].length;
        out[i] += idf * f * (this.k1 + 1) /
          (f + this.k1 * (1 - this.b + this.b * dl / this.avg));
      }
    }
    return out;
  };

  // ---------------------------------------------------------------- windows
  function windows(chunk) {
    var raw = chunk.text.split('\n');
    var pairs = [];
    for (var i = 0; i < raw.length; i++) {
      var line = raw[i].trim();
      if (line) pairs.push({ text: line, index: i });
    }
    if (pairs.length && pairs[0].text[0] === '[' && pairs[0].text.indexOf(']') !== -1) {
      pairs = pairs.slice(1);
    }
    var isTable = chunk.text.indexOf('|') !== -1 && chunk.roles &&
      chunk.roles.indexOf('table-row') !== -1;
    var damaged = {};
    (chunk.damagedLines || []).forEach(function (n) { damaged[n] = true; });

    function windowOf(parts) {
      var indexes = parts.map(function (p) { return p.index; });
      var text = parts.map(function (p) { return p.text; }).join('\n');
      var isDamaged = false;
      for (var j = 0; j < parts.length; j++) {
        if (damaged[parts[j].index]) { isDamaged = true; break; }
      }
      return { text: text, lines: indexes, damaged: isDamaged };
    }

    var out = [];
    if (isTable) {
      var header = null;
      for (var h = 0; h < pairs.length; h++) {
        if (pairs[h].text.indexOf('|') !== -1) { header = pairs[h]; break; }
      }
      var rows = pairs.filter(function (p) {
        return p.text.indexOf('|') !== -1 && (!header || p.text !== header.text);
      });
      for (var r = 0; r < rows.length; r++) {
        for (var n = 1; n <= 4; n++) {
          var part = rows.slice(r, r + n);
          if (!part.length) break;
          out.push(windowOf((header ? [header] : []).concat(part)));
        }
      }
    }
    for (var s = 0; s < pairs.length; s++) {
      for (var m = 1; m <= 4; m++) {
        var win = pairs.slice(s, s + m);
        if (win.length < m) break;
        out.push(windowOf(win));
      }
    }
    return out;
  }

  // ------------------------------------------------------------------ layer
  var DECLINE = {
    en: 'This is not in the knowledge base, so I will not guess. ' +
        'Ask the community: hello@mlopsmena.com, or the academy contact page ' +
        'academy.mlopsmena.com/en/contact.',
    ar: 'الموضوع ده مش موجود في قاعدة المعرفة، فمش هخمّن. اسأل المجتمع على ' +
        'hello@mlopsmena.com، أو صفحة التواصل مع الأكاديمية ' +
        'academy.mlopsmena.com/en/contact.'
  };

  var NOT_PUBLISHED = /(TODO|not published|not announced|no bio|غير مذكورة|غير معلن|مش منشور|not on site|prices?: none published|not published publicly)/i;
  var NUMBER_IN_QUESTION = /[\d\u0660-\u0669]/;
  var NUMBER_IN_WINDOW = /[\d\u0660-\u0669]/;
  var DATE_ASK = /(متى|امتى|إمتى|when|deadline|date|ميعاد|وقت)/i;
  var DATE_HAS = /(\d{4}|\d{1,2}\s*[/.-]\s*\d{1,2}|january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر)/i;

  var HINTS = [
    { name: 'duration',
      ask: /(how long|duration|take|takes|مدة|مدتها|قد ايه|قد إيه|كم ساعة|كم شهر|أسابيع|اسابيع)/i,
      has: /(\d+\s*(min|mins|minute|minutes|h|hr|hrs|hour|hours|day|days|week|weeks|month|months|mo|ساعة|ساعات|يوم|أيام|ايام|أسبوع|أسابيع|اسابيع|شهر|شهور|دقيقة|دقائق))/i },
    { name: 'price',
      ask: /(بكام|السعر|سعر|ثمن|cost|price|fee|fees)/i,
      has: /(EGP|جنيه|ج\.م|USD|\$|€)/i },
    { name: 'count',
      ask: /(how many|كم عدد|عدد|كم)/i,
      has: /\d/ }
  ];

  function Extractive(data) {
    this.chunks = data.chunks;
    this.byId = {};
    var texts = [];
    for (var i = 0; i < this.chunks.length; i++) {
      this.byId[this.chunks[i].id] = this.chunks[i];
      texts.push(this.chunks[i].text);
    }
    this.bm25 = new BM25(texts);
    this.idf = this.bm25.idf;
    this.dfCut = Math.max(2, Math.floor(0.2 * this.chunks.length));
  }

  Extractive.prototype.idfOf = function (term) {
    var v = this.idf[term];
    return v === undefined ? 0 : v;
  };

  Extractive.prototype.rankedIds = function (question) {
    var scores = this.bm25.scores(question);
    var order = [];
    for (var i = 0; i < scores.length; i++) order.push(i);
    order.sort(function (a, b) {
      if (scores[b] !== scores[a]) return scores[b] - scores[a];
      return a - b;
    });
    return order.map(function (i) { return this.chunks[i].id; }, this);
  };

  Extractive.prototype.distinctive = function (text) {
    var tokens = tokenise(text);
    var numbers = {}, words = {};
    for (var i = 0; i < tokens.length; i++) {
      var t = tokens[i];
      if (/[0-9]/.test(t)) { numbers[t] = true; continue; }
      if (!STOP[t] && t.length > 1 && (this.bm25.df[t] || 0) <= this.dfCut) words[t] = true;
    }
    return { numbers: numbers, words: words };
  };

  function intersects(a, b) {
    for (var k in a) if (b[k]) return true;
    return false;
  }

  function subset(a, b) {
    for (var k in a) if (!b[k]) return false;
    return true;
  }

  Extractive.prototype.best = function (question, topK) {
    topK = topK || 5;
    var hits = this.rankedIds(question).slice(0, topK);
    var qTerms = contentTerms(question);
    var qSet = {};
    qTerms.forEach(function (t) { qSet[t] = true; });
    if (!qTerms.length) return { decline: 'no content words', coverage: 0.0 };
    var inVocab = {};
    var total = 0;
    for (var t in qSet) {
      if (this.idf[t] !== undefined) { inVocab[t] = true; total += this.idf[t]; }
    }
    if (!total) total = 1.0;
    var self = this;
    var anchors = Object.keys(inVocab).sort(function (a, b) {
      var d = self.idf[b] - self.idf[a];
      return d !== 0 ? d : (a < b ? -1 : a > b ? 1 : 0);
    }).slice(0, 2);
    var wantsNumber = NUMBER_IN_QUESTION.test(question);
    var hint = null;
    for (var h = 0; h < HINTS.length; h++) {
      if (HINTS[h].ask.test(question)) { hint = HINTS[h]; break; }
    }

    var candidates = [];
    for (var rank = 1; rank <= hits.length; rank++) {
      var chunk = this.byId[hits[rank - 1]];
      var wins = windows(chunk);
      for (var w = 0; w < wins.length; w++) {
        var win = wins[w];
        var wt = {};
        contentTerms(win.text).forEach(function (term) { wt[term] = true; });
        var wtKeys = Object.keys(wt);
        if (!wtKeys.length) continue;
        var cov = 0;
        for (var ti = 0; ti < wtKeys.length; ti++) {
          if (inVocab[wtKeys[ti]]) cov += self.idf[wtKeys[ti]];
        }
        cov = cov / total;
        var anchorHits = 0;
        anchors.forEach(function (a) { if (wt[a]) anchorHits++; });
        var score = cov + 0.15 * anchorHits + 0.4 / rank - 0.02 * (win.text.split('\n').length - 1);
        if (hint && !hint.has.test(win.text)) continue;
        candidates.push({
          score: score, coverage: cov, quote: win.text, chunk: chunk, rank: rank,
          anchorHits: anchorHits,
          hasNumber: NUMBER_IN_WINDOW.test(win.text),
          damaged: win.damaged
        });
      }
    }
    if (!candidates.length) {
      if (hint) return { decline: 'no passage has the ' + hint.name + ' the question asks for', coverage: 0.0 };
      return { decline: 'nothing retrieved', coverage: 0.0 };
    }
    candidates.sort(function (a, b) { return b.score - a.score; });
    var best = {};
    for (var k in candidates[0]) best[k] = candidates[0][k];
    best.candidates = candidates;
    best.anchors = anchors;
    best.wantsNumber = wantsNumber;
    return best;
  };

  Extractive.prototype.refusal = function (question, b, minCoverage, anchorNeed) {
    var need = Math.min(anchorNeed, b.anchors.length);
    if (b.anchorHits < need) {
      return this.decline(question, 'the words that carry the question are not in the evidence', b);
    }
    if (b.coverage < minCoverage) {
      return this.decline(question, 'the evidence covers too little of the question', b);
    }
    if (DATE_ASK.test(question) && !DATE_HAS.test(b.quote)) {
      return this.decline(question, 'the question asks for a date and the evidence has none', b);
    }
    if (b.wantsNumber && !b.hasNumber) {
      return this.decline(question, 'the question asks for a number and the evidence has none', b);
    }
    if (NOT_PUBLISHED.test(b.quote)) {
      return this.decline(question, 'the knowledge base says this is not published', b,
        'The document itself marks this as not published, so there is no answer to quote.');
    }
    return null;
  };

  Extractive.prototype.cleanAlternative = function (question, damaged, minCoverage, anchorNeed) {
    var d = this.distinctive(damaged.quote);
    for (var i = 0; i < damaged.candidates.length; i++) {
      var cand = damaged.candidates[i];
      if (cand.damaged || cand.chunk.id !== damaged.chunk.id) continue;
      var c = this.distinctive(cand.quote);
      if (!subset(d.numbers, c.numbers)) continue;
      if (!intersects(d.words, c.words)) continue;
      var probe = {};
      for (var k in cand) probe[k] = cand[k];
      probe.anchors = damaged.anchors;
      probe.wantsNumber = damaged.wantsNumber;
      if (this.refusal(question, probe, minCoverage, anchorNeed) !== null) continue;
      var out = {};
      for (var key in cand) out[key] = cand[key];
      out.replacedDamaged = damaged.damaged;
      return out;
    }
    return null;
  };

  Extractive.prototype.answered = function (question, b) {
    var out = {
      status: 'answered',
      question: question,
      quote: b.quote,
      section: b.chunk.section,
      pages: b.chunk.pages,
      chunk: b.chunk.id,
      coverage: Math.round(b.coverage * 1000) / 1000,
      rank: b.rank,
      evidence_damaged: !!b.damaged
    };
    if (b.damaged) {
      out.damage_note = 'The line this answer is quoted from is direction-damaged: the ' +
        'mixed Arabic and Latin order scrambled it, so it cannot be read as printed. ' +
        'Quote it as the page\'s raw text, not as a clean statement, and check the fact ' +
        'on another page before relying on it.';
    }
    return out;
  };

  Extractive.prototype.decline = function (question, why, b, extra) {
    var lang = /[\u0600-\u06FF]/.test(question) ? 'ar' : 'en';
    return {
      status: 'declined',
      question: question,
      why: why,
      message: DECLINE[lang] + (extra ? ' ' + extra : ''),
      best_coverage: b && b.coverage !== undefined ? Math.round(b.coverage * 1000) / 1000 : 0.0,
      closest: b ? b.quote : null,
      closest_chunk: b ? b.chunk.id : null
    };
  };

  Extractive.prototype.answer = function (question, minCoverage, anchorNeed) {
    var b = this.best(question, 5);
    return this.gate(question, b,
      minCoverage === undefined ? 0.5 : minCoverage,
      anchorNeed === undefined ? 1 : anchorNeed);
  };

  Extractive.prototype.gate = function (question, b, minCoverage, anchorNeed) {
    if (b.decline) return this.decline(question, b.decline, b);
    var refusal = this.refusal(question, b, minCoverage, anchorNeed);
    if (refusal !== null) return refusal;
    if (b.damaged) {
      var clean = this.cleanAlternative(question, b, minCoverage, anchorNeed);
      if (clean !== null) b = clean;
    }
    return this.answered(question, b);
  };

  return {
    normalise: normalise,
    tokenise: tokenise,
    contentTerms: contentTerms,
    windows: windows,
    BM25: BM25,
    Extractive: Extractive,
    DECLINE: DECLINE
  };
}));
