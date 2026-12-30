#!/usr/bin/env python3
"""
Stage 1 of the RAG pipeline: PDF -> clean, section-tagged JSONL.

Why this exists
---------------
The knowledge-base PDF has a real text layer, but the Arabic in it is stored the
way the page is *drawn*, not the way it is *read*:

  * every Arabic word is stored as its shaped glyphs (initial/medial/final
    presentation forms, U+FE70..U+FEFF), written out left to right, i.e. in
    visual order, so a naive extractor returns "المؤشر" as "رشؤملا";
  * a lam-alef ligature is a single glyph, so it has to be decoded back into
    two letters (ل + ا) in the right order;
  * the file is deliberately messy: some glyphs are drawn 3-5 pt below their
    neighbours, some words carry space glyphs dropped inside them, and every
    page repeats the same header and footer.

So the pipeline is: read every glyph with its position and its presentation
form, rebuild the lines from geometry, undo the visual ordering with the
Unicode bidi rules, repair the spacing, then strip boilerplate and attach
section + page metadata.

Dependencies: PyMuPDF and pdfplumber. PyMuPDF decodes the letters, pdfplumber
gives the presentation form of each glyph (the shape is what tells a real word
gap from a space glyph the generator dropped inside a word).

Usage
-----
    python extract.py in.pdf -o clean.jsonl
    python extract.py in.pdf -o clean.jsonl --check      # verify the anchors
    python extract.py in.pdf -o clean.jsonl --keep-arabic-digits

Output: one JSON object per text block (a paragraph or a table row) with
`doc`, `page`, `section`, `block`, `role`, `lang`, `text` and `lines`.
The chunker downstream groups blocks into chunks and inherits section + page.
"""

from __future__ import annotations

import argparse
import collections
import dates as datemod
import direction_damage
import paths
import numeral_corrections
import numeral_flags
import json
import re
import sys
import unicodedata

import pymupdf
import pdfplumber

# ---------------------------------------------------------------- constants

ARABIC_BLOCKS = ((0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
                 (0xFB50, 0xFDFF), (0xFE70, 0xFEFF))

MIRRORED = {'(': ')', ')': '(', '[': ']', ']': '[', '{': '}', '}': '{',
            '<': '>', '>': '<', '\u00ab': '\u00bb', '\u00bb': '\u00ab',
            '\u2039': '\u203a', '\u203a': '\u2039'}

TASHKEEL = set(range(0x064B, 0x0653)) | {0x0670}

ARABIC_INDIC = {0x0660 + i: str(i) for i in range(10)}
EXTENDED_ARABIC_INDIC = {0x06F0 + i: str(i) for i in range(10)}

# glyphs whose ToUnicode in this file points at a look-alike letter
LETTER_FIXES = {0x06D5: 0x0647,    # ARABIC LETTER AE -> heh
                0x066E: 0x064A,    # dotless beh used for yeh
                0x06A1: 0x0641,    # dotless feh used for feh
                0x06CC: 0x064A}    # Farsi yeh used for yeh
DROP_CHARS = {0x200E, 0x200F, 0x202A, 0x202B, 0x202C, 0x202D, 0x202E,
              0x2066, 0x2067, 0x2068, 0x2069, 0x00AD, 0xFFFD}

HEADING_RE = re.compile(r'^\s*(\d+[a-z]?\s*\.|Appendix\s+[A-Z])', re.IGNORECASE)
PAGE_NO_RE = re.compile(r'\bPage\s+\d+\s*(/|of)\s*\d+\b', re.IGNORECASE)


# ------------------------------------------------------------------ helpers

def is_arabic(ch: str) -> bool:
    """Arabic letters (not the Arabic-Indic digits, which are numbers)."""
    o = ord(ch)
    if 0x0660 <= o <= 0x0669 or 0x06F0 <= o <= 0x06F9:
        return False
    return any(lo <= o <= hi for lo, hi in ARABIC_BLOCKS)


def is_mark(ch: str) -> bool:
    return unicodedata.category(ch) == 'Mn'


def bidi_class(ch: str) -> str | None:
    """Collapse the Unicode classes to the four the reordering needs."""
    b = unicodedata.bidirectional(ch)
    if b in ('R', 'AL'):
        return 'R'
    if b == 'L':
        return 'L'
    if b in ('EN', 'AN'):
        return 'N'
    if b == 'NSM':
        return 'M'
    return None            # neutrals: spaces, punctuation, symbols


def form_of(presentation_form: str) -> str | None:
    """'initial' / 'medial' / 'final' / 'isolated' from the glyph's Unicode name."""
    name = unicodedata.name(presentation_form, '')
    for tag in ('INITIAL', 'MEDIAL', 'FINAL', 'ISOLATED'):
        if tag in name:
            return tag.lower()
    return None


# ------------------------------------------------------------------- reader

class Glyph:
    """One drawn glyph: the letters it carries, its box, its shape."""
    __slots__ = ('letters', 'x0', 'x1', 'y', 'size', 'font', 'form', 'marks')

    def __init__(self, letters, x0, x1, y, size, font, form=None):
        self.letters = letters
        self.x0, self.x1, self.y = x0, x1, y
        self.size, self.font, self.form = size, font, form
        self.marks = []

    def __repr__(self):  # pragma: no cover - debugging aid
        return f'<{self.letters!r} x{self.x0:.1f}-{self.x1:.1f} {self.form}>'

    @property
    def text(self):
        return self.letters + ''.join(self.marks)

    @property
    def is_space(self):
        return self.letters == ' '

    @property
    def joins_right(self):
        """Does this glyph join the letter drawn to its right (larger x)?"""
        return self.form in ('final', 'medial')

    @property
    def joins_left(self):
        """Does this glyph join the letter drawn to its left (smaller x)?"""
        return self.form in ('initial', 'medial')


def pymupdf_letters(page):
    """All Arabic letters PyMuPDF decoded, with their positions.

    PyMuPDF's letter for a glyph is the better one in this file: several
    subsetted fonts point a taa-marbuta glyph at heh, or a final-yeh glyph at
    Farsi yeh, while PyMuPDF reads the glyph itself.
    """
    out = []
    for block in page.get_text('rawdict')['blocks']:
        for line in block.get('lines', []):
            for span in line['spans']:
                for ch in span['chars']:
                    c = ch['c']
                    if not c or c in ('\x00', '\ufffd') or not is_arabic(c):
                        continue
                    if unicodedata.category(c) != 'Lo':   # letters only, not marks
                        continue
                    out.append({'x': ch['bbox'][0], 'y': ch['bbox'][1],
                                'c': c, 'used': False})
    out.sort(key=lambda p: p['x'])
    return out


def take_letter(pm_letters, x0, x1, y, slack=0.35):
    """The nearest unused decoded letter inside this glyph's box.

    Some glyphs sit up to 6 pt below their line, so the vertical window has to
    be generous; the horizontal box is what keeps the match honest.
    """
    best = None
    for p in pm_letters:
        if p['used'] or abs(p['y'] - y) >= 7.5:
            continue
        if not (x0 - slack <= p['x'] <= x1 + slack):
            continue
        d = abs(p['x'] - x0)
        if best is None or d < best[0] - 1e-6 or (abs(d - best[0]) < 1e-6
                                                 and abs(p['y'] - y) < abs(best[1]['y'] - y)):
            best = (d, p)
    if best is None:
        return None
    best[1]['used'] = True
    return best[1]['c']


def read_glyphs(pl_page, pm_page, stats):
    """pdfplumber characters -> Glyph objects (letters in reading order).

    pdfplumber gives every glyph's box and its presentation form (the shape);
    PyMuPDF gives the letter. Reading them together is what makes the Arabic
    come out as letters instead of shapes.

    Letters are handed out in two passes, wide glyphs first: the file also
    contains empty-width duplicate glyphs, and those must not steal a letter
    from the glyph that actually draws it.
    """
    pm_letters = pymupdf_letters(pm_page)
    items, marks = [], []

    for ch in sorted(pl_page.chars, key=lambda c: (c['x0'], c['top'])):
        t = ch['text'] or ''
        x0, x1 = ch['x0'], max(ch['x1'], ch['x0'])
        size, font = ch['size'], ch['fontname']
        width = x1 - x0

        if is_mark(t):
            marks.append((t, x0, ch['top'], size, font))
            continue
        if t == ' ':
            # sometimes the glyph's own ToUnicode says "space" while the glyph
            # draws a letter (a hamza carrier, for instance)
            letter = None
            for p in pm_letters:
                if p['used'] or abs(p['y'] - ch['top']) >= 7.5:
                    continue
                if abs(p['x'] - x0) <= 0.6 and width <= 3.4:
                    letter = p
                    break
            if letter is not None:
                letter['used'] = True
                items.append({'kind': 'glyph', 'text': letter['c'], 'x0': x0,
                              'x1': x1, 'y': ch['top'], 'size': size,
                              'font': font, 'form': None, 'width': width,
                              'nfkc': letter['c']})
                stats['letter_from_space_glyph'] += 1
                continue
            items.append({'kind': 'space', 'text': ' ', 'x0': x0, 'x1': x1,
                          'y': ch['top'], 'size': size, 'font': font,
                          'form': 'space', 'width': width})
            continue

        rec = {'kind': 'glyph', 'text': None, 'x0': x0, 'x1': x1, 'y': ch['top'],
               'size': size, 'font': font, 'form': None, 'width': width,
               'nfkc': None}
        if len(t) == 1 and (0xFE70 <= ord(t) <= 0xFEFF or 0xFB50 <= ord(t) <= 0xFDFF):
            rec['form'] = form_of(t)
            nfkc = unicodedata.normalize('NFKC', t)
            rec['nfkc'] = nfkc
            if len(nfkc) > 1:                  # ligature: two letters, one glyph
                rec['text'] = nfkc
                for p in pm_letters:
                    if not p['used'] and abs(p['y'] - ch['top']) < 5 and \
                            x0 - 0.35 <= p['x'] <= x1 + 0.35:
                        p['used'] = True
        elif t and t != '\x00':
            if is_arabic(t[0]):
                # an Arabic glyph: PyMuPDF's letter beats the raw code point,
                # which is often a look-alike (dotless beh, AE, Farsi yeh)
                rec['nfkc'] = t
            else:
                rec['text'] = t
        items.append(rec)

    # one-to-one matching between glyph boxes and decoded letters, nearest
    # first: a letter belongs to the glyph that starts at its position, and a
    # glyph must not steal the letter of its neighbour
    waiting = [r for r in items if r['kind'] == 'glyph' and r['text'] is None]
    pairs = []
    for rec in waiting:
        for p in pm_letters:
            if p['used'] or abs(p['y'] - rec['y']) >= 7.5:
                continue
            dx = abs(p['x'] - rec['x0'])
            if dx > 4.5:
                continue                    # belongs to the neighbouring glyph
            if not (rec['x0'] - 0.35 <= p['x'] <= rec['x1'] + 0.35):
                continue                    # the letter is not in this glyph
            # a glyph that draws something, and one whose shape is known, wins
            # over an empty-width or undecoded copy of the same letter
            rank = (dx + (0.3 if rec['nfkc'] is None else 0.0))
            # glyphs that draw something are served before empty-width copies,
            # so a duplicate can never take a letter away from a real glyph
            pairs.append((0 if rec['width'] >= 0.4 else 1, rank,
                          abs(p['y'] - rec['y']), rec, p))
    pairs.sort(key=lambda t: (t[0], t[1], t[2]))
    for _, _, _, rec, p in pairs:
        if rec['text'] is not None or p['used']:
            continue
        rec['text'] = p['c']
        p['used'] = True

    for rec in waiting:
        if rec['text'] is not None:
            continue
        if rec['nfkc']:
            rec['text'] = rec['nfkc']
        elif rec['width'] > 1.0:
            stats['undecoded_wide_glyphs'] += 1
            rec['kind'] = 'drop'
        else:
            stats['undecoded_glyphs'] += 1
            rec['kind'] = 'drop'

    glyphs = [Glyph(r['text'], r['x0'], r['x1'], r['y'], r['size'], r['font'], r['form'])
              for r in items if r['kind'] != 'drop']

    # a mark belongs to the letter it is drawn on; keep it as its own token just
    # before that letter in visual order, so reversing the line puts it right
    # after the letter, where NFC can compose it (alef + hamza -> أ)
    for mark, x0, y, size, font in marks:
        owner, best = None, 9.0
        for g in glyphs:
            if g.is_space or abs(g.y - y) > 6:
                continue
            gap = abs(x0 - g.x0)          # a mark is drawn at its letter's start
            if gap < best:
                best, owner = gap, g
        if owner is None or best > 3.5:
            stats['orphan_marks'] += 1
            continue
        if len(unicodedata.normalize('NFC', owner.letters[-1] + mark)) > 1:
            stats['redundant_marks'] += 1      # letter already carries this mark
            continue
        glyphs.append(Glyph(mark, owner.x0 - 0.05, owner.x0 - 0.05, y,
                            size, font, 'mark'))

    return glyphs


# --------------------------------------------------------------- line build

def build_lines(glyphs, tol_factor=0.55, min_tol=3.2):
    """Group glyphs into visual lines.

    Some glyphs in this file are drawn 3-5 pt below their line, so the
    tolerance has to be looser than that jitter and tighter than the line
    pitch (~10.5 pt here).
    """
    glyphs = sorted(glyphs, key=lambda g: (g.y, g.x0))
    lines = []
    for g in glyphs:
        if lines:
            cur = lines[-1]
            tol = max(min_tol, tol_factor * max(cur['size'], g.size))
            if g.y - cur['y0'] <= tol:
                cur['glyphs'].append(g)
                cur['size'] = max(cur['size'], g.size)
                continue
        lines.append({'y0': g.y, 'size': g.size, 'glyphs': [g]})
    for ln in lines:
        ln['glyphs'].sort(key=lambda g: (g.x0, g.y))
    return lines


def natural_space(size):
    """The font's own space advance: measured at ~0.22 em in this document."""
    return 0.225 * size


def cells_of_line(line):
    """Split a visual line into cells (table columns) on very wide gaps."""
    cells, cur = [], [line['glyphs'][0]]
    for prev, g in zip(line['glyphs'], line['glyphs'][1:]):
        if g.x0 - prev.x1 > max(10.0, 1.25 * line['size']):
            cells.append(cur)
            cur = [g]
        else:
            cur.append(g)
    cells.append(cur)
    return cells


def glyphs_to_visual(glyphs, stats):
    """Glyphs (x ascending) -> list of tokens in visual order, spaces repaired.

    One token per glyph, so the reordering can treat a ligature or a
    letter+mark as one indivisible unit.
    """
    size = max(g.size for g in glyphs)
    nat = natural_space(size)
    tokens = []
    prev = None
    for i, g in enumerate(glyphs):
        if g.is_space:
            if prev is None:
                continue                                   # leading space
            nxt = next((n for n in glyphs[i + 1:] if not n.is_space), None)
            if (g.x1 - g.x0) < 0.45 * nat:                 # phantom space glyph
                stats['space_phantom'] += 1
                continue
            both_ar = (nxt is not None
                       and is_arabic(prev.letters[:1] or ' ')
                       and is_arabic(nxt.letters[:1] or ' '))
            if both_ar and (prev.joins_right or nxt.joins_left):
                stats['space_inside_word'] += 1            # shaped as one word
                continue
            if both_ar:
                width = g.x1 - g.x0
                multiple = max(1, round(width / nat))
                if abs(width - multiple * nat) > 0.55 * nat:
                    stats['space_width'] += 1              # not the font's space
                    continue
            if tokens and tokens[-1] != ' ':
                tokens.append(' ')
            prev = g
            continue
        tokens.append(g.text)
        prev = g
    return tokens


# -------------------------------------------------------------------- bidi

ARABIC_DIGITS = '٠١٢٣٤٥٦٧٨٩'

MIRRORED = {'(': ')', ')': '(', '[': ']', ']': '[', '{': '}', '}': '{',
            '«': '»', '»': '«', '<': '>', '>': '<'}


def _word_kind(word) -> str | None:
    """R for an Arabic word, L for a Latin one, N for a bare number."""
    text = ''.join(word)
    if any(is_arabic(ch) for ch in text):
        return 'R'
    if any(ch.isascii() and ch.isalpha() for ch in text):
        return 'L'
    if any(ch.isdigit() or ch in ARABIC_DIGITS for ch in text):
        return 'N'
    return None


def to_logical(tokens) -> str:
    """Undo the visual ordering: the inverse of what a renderer did.

    The drawn line is the logical line after bidi reordering, so reordering it
    again restores reading order. Work is done per word, not per character: an
    Arabic word has its letters reversed, a Latin or numeric word keeps its own
    order and only moves as a block, so "2h53m" and "22/08/2026" stay whole.
    """
    if not tokens:
        return ''

    # words: maximal runs of tokens between spaces
    words, cur = [], []
    for tok in tokens:
        if tok == ' ':
            if cur:
                words.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        words.append(cur)
    if not words:
        return ''
    kinds = [_word_kind(w) for w in words]

    # base direction. The first strong character in *visual* order is the last
    # one in reading order, so it cannot decide this; the shape of the line
    # ends and the amount of each script can.
    head_run = ''.join(''.join(w) for w in words[:8])
    tail = ''.join(words[-1])
    arabic = sum(1 for tok in tokens for ch in tok if is_arabic(ch))
    latin = sum(1 for tok in tokens for ch in tok if ch.isascii() and ch.isalpha())
    if re.match(r'^\d+[a-z]?\.', head_run):
        base = 'L'                      # "11." / "2." numbering: an LTR heading
    elif tail[:1] in ('.', '،', ':', '؟', '!', ')'):
        base = 'R'                      # a closing mark sits at the end of an RTL line
    elif tail[-1:] in ('.', '،', ':', '؟', '!', '('):
        base = 'L'
    elif arabic or latin:
        base = 'R' if arabic > latin else 'L'
    else:
        base = 'L'

    # a neutral word takes the direction of its neighbours when they agree,
    # otherwise the paragraph's
    dirs = list(kinds)
    i = 0
    while i < len(dirs):
        if dirs[i] is not None:
            i += 1
            continue
        j = i
        while j + 1 < len(dirs) and dirs[j + 1] is None:
            j += 1
        before = next((d for d in reversed(kinds[:i]) if d), None)
        after = next((d for d in kinds[j + 1:] if d), None)
        b = 'R' if before in ('R', 'N') else ('L' if before == 'L' else None)
        a = 'R' if after in ('R', 'N') else ('L' if after == 'L' else None)
        fill = b if (b and b == a) else (b or a or base)
        for k in range(i, j + 1):
            dirs[k] = fill
        i = j + 1

    # a number belongs to the Arabic side only when it touches an Arabic word,
    # so "108 videos" in an Arabic sentence moves as one piece while "2h53m"
    # after a Latin run does not
    for i, kind in enumerate(kinds):
        if kind == 'N':
            near = any(0 <= k < len(kinds) and kinds[k] == 'R' for k in (i - 1, i + 1))
            dirs[i] = 'R' if near else 'L'

    # runs of one direction: a right-to-left paragraph swaps the order of the
    # runs and each Arabic run reverses internally, while a Latin phrase keeps
    # its own word order. A Latin paragraph only reorders the Arabic stretches.
    runs, i = [], 0
    while i < len(dirs):
        j = i
        while j + 1 < len(dirs) and dirs[j + 1] == dirs[i]:
            j += 1
        runs.append((dirs[i], i, j))
        i = j + 1

    def flip_word(word):
        """One word of a right-to-left run, read backwards.

        The word is split into script groups so a Latin stretch inside an
        Arabic word ("،Python") keeps its own letter order: only the order of
        the groups reverses, and only Arabic groups have their letters
        reversed.
        """
        groups = []                      # [(is_arabic_group, [tokens])]
        for t in word:
            if len(t) == 1 and t in MIRRORED:
                groups.append((None, [t]))
                continue
            g = 'R' if any(is_arabic(ch) for ch in t) else (
                'L' if any(ch.isascii() and ch.isalpha() for ch in t) else 'N')
            if g == 'N' and groups and groups[-1][0] in ('R', 'L'):
                groups[-1][1].append(t)      # a hyphen inside a word stays in it
            elif groups and groups[-1][0] == g:
                groups[-1][1].append(t)
            else:
                groups.append((g, [t]))
        out = []
        for g, toks in reversed(groups):
            if g is None:                # a bracket: mirror it if Arabic follows
                out.extend(''.join(MIRRORED.get(ch, ch) for ch in t) for t in toks)
            elif g == 'R':
                out.extend(reversed(toks))
            else:
                out.extend(toks)
        return out

    def flip(a, b):
        """An Arabic run, read backwards: word order and letters."""
        block = []
        for k in range(b, a - 1, -1):
            word = list(words[k])
            block.append(flip_word(word) if dirs[k] == 'R' else word)
        return block

    order = runs[::-1] if base == 'R' else runs
    out = []
    for direction, a, b in order:
        out.extend(flip(a, b) if direction == 'R' else [list(w) for w in words[a:b + 1]])
    return ' '.join(''.join(w) for w in out)


# ------------------------------------------------------------- normalising

def normalize(text, keep_arabic_digits=False):
    """Make the text searchable without changing its words."""
    text = unicodedata.normalize('NFKC', text)   # presentation forms -> letters
    text = unicodedata.normalize('NFC', text)    # compose alef + hamza/madda
    text = text.replace('\u0640', '')            # tatweel carries no meaning
    text = ''.join(ch for ch in text if ord(ch) not in TASHKEEL)
    fixed = []
    for ch in text:
        o = ord(ch)
        if o in DROP_CHARS:
            continue
        if o in LETTER_FIXES:
            fixed.append(chr(LETTER_FIXES[o]))
        elif not keep_arabic_digits and o in ARABIC_INDIC:
            fixed.append(ARABIC_INDIC[o])
        elif not keep_arabic_digits and o in EXTENDED_ARABIC_INDIC:
            fixed.append(EXTENDED_ARABIC_INDIC[o])
        else:
            fixed.append(ch)
    text = ''.join(fixed)
    if not keep_arabic_digits:
        # Arabic decimal and thousands separators, so numbers stay readable
        text = text.replace('\u066b', '.').replace('\u066c', ',')
    return ' '.join(text.split())


# -------------------------------------------------------------------- main

def cell_text(glyphs, stats):
    """One table cell -> text, keeping its own lines apart."""
    if not glyphs:
        return ''
    parts = []
    for ln in build_lines(glyphs):
        parts.append(to_logical(glyphs_to_visual(ln['glyphs'], stats)))
    return ' '.join(p for p in parts if p.strip())


def page_text_lines(pl_page, pm_page, stats):
    """-> list of elements in reading order: text lines and table rows.

    Tables are read from their ruling lines (pdfplumber finds them), not from
    the gaps between words: a cell boundary in this file can be as narrow as
    8 pt, narrower than a word gap, and a cell that wraps onto a second line
    (the date "٢٢ أغسطس / ٢٠٢٦") has to keep both lines in the same column.
    """
    glyphs = read_glyphs(pl_page, pm_page, stats)
    elements, used = [], set()

    for table in pl_page.find_tables():
        for row in table.rows:
            cells, sizes = [], []
            for box in row.cells:
                if not box:
                    cells.append('')
                    continue
                x0, y0, x1, y1 = box
                inside = [g for g in glyphs if g not in used
                          and x0 - 1.5 <= (g.x0 + g.x1) / 2 <= x1 + 1.5
                          and y0 - 1.5 <= g.y <= y1 + 1.5]
                for g in inside:
                    used.add(g)
                sizes.extend(g.size for g in inside)
                cells.append(cell_text(sorted(inside, key=lambda g: g.x0), stats))
            text = ' | '.join(c for c in cells if c.strip())
            if text.strip():
                elements.append({'y': row.bbox[1],
                                 'size': max(sizes) if sizes else 9.0,
                                 'cells': cells, 'bold': False, 'table': True,
                                 'text': text})

    rest = [g for g in glyphs if g not in used]
    for ln in build_lines(rest):
        cells = [to_logical(glyphs_to_visual(cell, stats))
                 for cell in cells_of_line(ln)]
        text = ' | '.join(c for c in cells if c.strip())
        if text.strip():
            bold = any('Bold' in g.font for g in ln['glyphs'])
            elements.append({'y': ln['y0'], 'size': ln['size'], 'cells': cells,
                             'bold': bold, 'table': False, 'text': text})

    elements.sort(key=lambda e: e['y'])
    return elements


def find_boilerplate(pages_lines, page_height, threshold=0.4):
    """Lines repeated on most pages near the top or bottom edge."""
    seen = collections.Counter()
    for lines in pages_lines:
        keys = set()
        for ln in lines:
            if ln['y'] < 0.10 * page_height or ln['y'] > 0.90 * page_height:
                # the running header differs per page only in its right-hand
                # cell, so the key is the first cell
                head = (ln['cells'][0] if ln.get('cells') else ln['text']) or ln['text']
                keys.add(PAGE_NO_RE.sub('#', re.sub(r'\d+', '#', head)))
        seen.update(keys)
    n = len(pages_lines)
    return {k for k, c in seen.items() if c >= max(3, threshold * n)}


def extract(pdf_path, keep_arabic_digits=False):
    doc = pymupdf.open(pdf_path)
    stats = collections.Counter()
    pages_lines = []
    with pdfplumber.open(pdf_path) as pl:
        for i, page in enumerate(doc):
            pages_lines.append(page_text_lines(pl.pages[i], page, stats))

    height = doc[0].rect.height
    boiler = find_boilerplate(pages_lines, height)

    records = []
    section = None
    for pno, lines in enumerate(pages_lines, start=1):
        blocks = []
        for ln in lines:
            key = PAGE_NO_RE.sub('#', re.sub(r'\d+', '#',
                                             (ln['cells'][0] if ln.get('cells') else ln['text'])
                                             or ln['text']))
            is_boiler = ((ln['y'] < 0.10 * height or ln['y'] > 0.90 * height)
                         and key in boiler)
            # a running header that names the source file ("... final_v2).docx")
            # differs per section, so the repeated-line test alone misses it
            file_header = (ln['y'] < 0.12 * height
                           and re.search(r'\.(docx|csv|txt|xlsx)\b', ln['text']))
            if is_boiler or file_header or PAGE_NO_RE.search(ln['text']):
                stats['boilerplate_lines'] += 1
                continue

            if ln.get('table'):
                ln['role'] = 'table-row'
            elif ln['size'] >= 13.5 and HEADING_RE.match(ln['text']):
                section = normalize(ln['text'], keep_arabic_digits)
                ln['role'] = 'heading'
            elif ln.get('bold') and ln['size'] >= 11.0 and len(ln['text']) < 90:
                ln['role'] = 'subheading'
            else:
                ln['role'] = 'body'

            if blocks and not ln.get('table'):
                prev = blocks[-1]['lines'][-1]
                gap = ln['y'] - prev['y']
                if (not prev.get('table') and prev['role'] == 'body' == ln['role']
                        and gap <= 1.45 * max(prev['size'], ln['size'])):
                    blocks[-1]['lines'].append(ln)
                    continue
            blocks.append({'lines': [ln]})

        for b_i, blk in enumerate(blocks, start=1):
            text = '\n'.join(normalize(l['text'], keep_arabic_digits)
                             for l in blk['lines'])
            text = '\n'.join(t for t in text.split('\n') if t.strip())
            if not text:
                continue
            text, corr = numeral_corrections.apply(f'p{pno:02d}-b{b_i:02d}', text)
            arabic = sum(1 for ch in text if is_arabic(ch))
            latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
            lang = 'mixed' if (arabic and latin) else ('ar' if arabic else 'en')
            records.append({
                'id': f'p{pno:02d}-b{b_i:02d}',
                'doc': pdf_path.split('/')[-1],
                'page': pno,
                'section': section,
                'block': b_i,
                'role': blk['lines'][0]['role'],
                'lang': lang,
                'text': text,
                'lines': [normalize(l['text'], keep_arabic_digits)
                          for l in blk['lines']],
                'dates': datemod.find_dates(text),
                'numeral_corrections': corr,
                'cells': blk['lines'][0].get('cells') if blk['lines'][0]['role'] == 'table-row' else None,
                'numeral_flags': numeral_flags.suspects(text, datemod.find_dates(text)),
            })
    return records, stats, boiler


# ------------------------------------------------------------------- checks

ANCHORS = {
    3: ['الأرقام', 'المؤشر', 'أعضاء الواتساب'],
    5: ['فريق العمل', 'آية ناصر', 'سلامة', 'المؤسسة', 'لا يوجد شريك مؤسس',
        'قائد فريق المحتوى: زكريا أحمد', 'قائد المدربين: محمد سامي منصور'],
}


def run_checks(records):
    ok = True
    for page, needles in ANCHORS.items():
        blob = '\n'.join(r['text'] for r in records if r['page'] == page)
        for needle in needles:
            hit = needle in blob
            ok &= hit
            print(('  PASS  ' if hit else '  FAIL  ') + f'page {page}: {needle!r}')
    return ok


LOOKALIKES = {'\u06A1': 'ف', '\u06CC': 'ي', '\u06BA': 'ن', '\u066E': 'ب',
              '\u06D5': 'ه', '\uFB9F': 'ن'}


def quality_report(records):
    """Pages where the extraction is worth a human look."""
    by_page = collections.defaultdict(list)
    for r in records:
        by_page[r['page']].append(r)
    out = []
    for page in sorted(by_page):
        why = []
        text = '\n'.join(r['text'] for r in by_page[page])
        look = sorted({ch for ch in text if ch in LOOKALIKES})
        if look:
            why.append('look-alike letters left: ' + ' '.join(look))
        mixed = 0
        for line in text.split('\n'):
            ar = sum(1 for ch in line if is_arabic(ch))
            la = sum(1 for ch in line if ch.isascii() and ch.isalpha())
            if ar and la and 0.5 <= ar / max(la, 1) <= 2.0:
                mixed += 1
        if mixed:
            why.append(f'{mixed} line(s) mixing Arabic and Latin with no clear '
                       f'paragraph direction')
        damaged = [r['id'] for r in by_page[page] if r.get('direction_damaged')]
        if damaged:
            why.append('direction damage a reader cannot undo: ' + ', '.join(damaged))
        if why:
            out.append((page, why))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf')
    ap.add_argument('-o', '--out', default=str(paths.CLEAN))
    ap.add_argument('--keep-arabic-digits', action='store_true',
                    help='keep ٠١٢٣ instead of unifying to 0123')
    ap.add_argument('--check', action='store_true', help='verify the anchor strings')
    args = ap.parse_args()

    records, stats, boiler = extract(args.pdf, args.keep_arabic_digits)
    # the mark is part of the record: a line the mixed-direction damage has
    # broken beyond reading travels with that fact, so the chunker and the
    # answer layer never have to re-judge it
    direction_damage.annotate(records)
    with open(args.out, 'w', encoding='utf-8') as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + '\n')

    print(f'{len(records)} blocks -> {args.out}')
    print(f'{sum(1 for r in records if r["direction_damaged"])} record(s) marked '
          f'direction-damaged: {", ".join(direction_damage.SEVERE) or "none"}')
    print(f'{len({r["page"] for r in records})} pages, '
          f'{len({r["section"] for r in records if r["section"]})} sections')
    for k, v in sorted(stats.items()):
        print(f'  {k}: {v}')
    print('boilerplate dropped:')
    for b in sorted(boiler):
        print('   ', b)
    print('pages worth checking by eye:')
    doubtful = quality_report(records)
    for page, why in doubtful:
        print(f'    page {page}: {", ".join(why)}')
    if not doubtful:
        print('    none')
    if args.check:
        print('anchors:')
        sys.exit(0 if run_checks(records) else 1)


if __name__ == '__main__':
    main()
