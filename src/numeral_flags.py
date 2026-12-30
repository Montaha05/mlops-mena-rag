"""Spot numeral runs whose drawn order reads backwards.

The file's generator reversed some cells character by character and reordered
others properly, so a handful of numbers are drawn in the reverse of the order
they mean: a range "3-5" is drawn "5-3", a price "5,000" is drawn "000,5".
Extraction keeps what is drawn, because that is what the page shows; this
module only marks those runs so nothing silently passes as correct.
"""
import re

RANGE = re.compile(r'(?<![\d.])(\d{1,3})\s*[–-]\s*(\d{1,3})(?![\d.])')
THOUSANDS = re.compile(r'(?<![\d.])(\d{3})[٬,](\d{1,2})(?![\d])')
DECIMAL = re.compile(r'(?<![\d])([٬,])(\d{1,3})(?![\d])')
LEADING_DOT = re.compile(r'(?<![\d])\.(\d{2,4})(?![\d])')


def suspects(text, dates=()):
    """-> list of {run, reason} for numeral runs that look reversed.

    Matches inside a recognised date are skipped: "12-10" in "12-10-2026" is
    a date, not a range.
    """
    masked = list(text)
    for d in dates:
        for m in re.finditer(re.escape(d['original']), text):
            for i in range(m.start(), m.end()):
                masked[i] = '#'
    text = ''.join(masked)
    out = []
    for m in RANGE.finditer(text):
        a, b = int(m.group(1)), int(m.group(2))
        if a > b:
            out.append({'run': m.group(0),
                        'reason': 'range drawn high-to-low: the page shows the pair '
                                  'in the order it is written here, which reads as reversed'})
    for m in THOUSANDS.finditer(text):
        out.append({'run': m.group(0),
                    'reason': 'thousands group sits after a 1-2 digit tail, '
                              'so the number is drawn backwards'})
    for m in DECIMAL.finditer(text):
        out.append({'run': m.group(0),
                    'reason': 'separator with no digits before it: the number is '
                              'drawn backwards'})
    for m in LEADING_DOT.finditer(text):
        out.append({'run': m.group(0),
                    'reason': 'a decimal point with no digits before it'})
    return out
