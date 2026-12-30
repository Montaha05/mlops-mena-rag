"""Date finding and normalisation for the MLOps MENA knowledge base.

The document is Egyptian and every numeric date in it is written day first:
05/08/2026 is 5 August 2026, not 8 May 2026. That rule is applied here, but a
numeric date whose two leading parts are both <= 12 is marked ambiguous,
because nothing in the string itself proves the order.

Every date keeps its original spelling next to the ISO form. Nothing is
guessed: a date with no year gets a reduced-precision ISO form ("--09-20")
rather than a year borrowed from the rest of the document.
"""
import re

AR_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')

AR_MONTHS = {
    'يناير': 1, 'فبراير': 2, 'مارس': 3, 'أبريل': 4, 'ابريل': 4, 'أبريل': 4,
    'مايو': 5, 'يونيو': 6, 'يوليو': 7, 'أغسطس': 8, 'اغسطس': 8,
    'سبتمبر': 9, 'أكتوبر': 10, 'اكتوبر': 10, 'نوفمبر': 11, 'ديسمبر': 12,
}
EN_MONTHS = {
    'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3,
    'apr': 4, 'april': 4, 'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7,
    'aug': 8, 'august': 8, 'sep': 9, 'sept': 9, 'september': 9,
    'oct': 10, 'october': 10, 'nov': 11, 'november': 11, 'dec': 12,
    'december': 12,
}

# longest month names first so "september" wins over "sep"
_EN_ALT = '|'.join(sorted(EN_MONTHS, key=len, reverse=True))
_AR_ALT = '|'.join(sorted(AR_MONTHS, key=len, reverse=True))

PATTERNS = [
    # 2026-09-20
    ('iso', re.compile(r'(?<![\d/-])(\d{4})-(\d{1,2})-(\d{1,2})(?![\d/-])')),
    # 05/08/2026  29-08-2026  10.09.2026
    ('numeric', re.compile(r'(?<![\d/-])(\d{1,2})([/.-])(\d{1,2})\2(\d{4})(?![\d/-])')),
    # 22 أغسطس 2026 / ١٠ ديسمبر ٢٠٢٦
    ('ar_dmy', re.compile(r'(?<![\d])(\d{1,2})\s+(' + _AR_ALT + r')\s*,?\s*(\d{4})(?![\d])')),
    # 28 Sep 2026 / Sept 12th 2026
    ('en_dmy', re.compile(r'(?<![\w])(\d{1,2})(?:st|nd|rd|th)?\s+(' + _EN_ALT + r')\.?,?\s+(\d{4})(?![\d])',
                          re.IGNORECASE)),
    # Aug 29 2026
    ('en_mdy', re.compile(r'(?<![\w])(' + _EN_ALT + r')\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})(?![\d])',
                          re.IGNORECASE)),
    # Dec 9 / Dec 8th  (no year)
    ('en_md', re.compile(r'(?<![\w])(' + _EN_ALT + r')\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?![\d])(?![\w])',
                         re.IGNORECASE)),
    # 20 Sept  (no year)
    ('en_dm', re.compile(r'(?<![\w])(\d{1,2})(?:st|nd|rd|th)?\s+(' + _EN_ALT + r')\.?(?!\s*\d)(?![\w])',
                         re.IGNORECASE)),
    # ١٠ ديسمبر (no year)
    ('ar_dm', re.compile(r'(?<![\d])(\d{1,2})\s+(' + _AR_ALT + r')(?!\s*\d)')),
]


def to_ascii_digits(s):
    return s.translate(AR_DIGITS)


def _iso(y, m, d):
    return f'{y:04d}-{m:02d}-{d:02d}'


def find_dates(text):
    """-> list of {original, iso, ambiguous, rule, precision, note}."""
    flat = to_ascii_digits(text)
    found, spans = [], []

    def overlaps(a, b):
        return any(a < e and s < b for s, e in spans)

    for kind, rx in PATTERNS:
        for m in rx.finditer(flat):
            if overlaps(m.start(), m.end()):
                continue
            g = m.groups()
            item = None
            if kind == 'iso':
                y, mo, d = int(g[0]), int(g[1]), int(g[2])
                if 1 <= mo <= 12 and 1 <= d <= 31:
                    item = dict(iso=_iso(y, mo, d), ambiguous=False,
                                rule='ISO 8601 as written', precision='day')
            elif kind == 'numeric':
                a, sep, b, y = int(g[0]), g[1], int(g[2]), int(g[3])
                d, mo, note = a, b, None
                ambiguous = False
                if a > 12 and b > 12:
                    note = 'both parts over 12: not a valid date'
                elif a > 12:
                    ambiguous = False
                elif b > 12:
                    # day-first reading impossible, so it must be month-first
                    d, mo = b, a
                    note = 'day-first impossible (second part > 12); read as month-first'
                else:
                    ambiguous = True
                    note = ('day-first per the document convention; the string alone '
                            'could also be read month-first')
                if 1 <= mo <= 12 and 1 <= d <= 31:
                    item = dict(iso=_iso(y, mo, d), ambiguous=ambiguous,
                                rule=f'numeric, day-first (separator {sep!r})',
                                precision='day', note=note)
            elif kind in ('ar_dmy', 'en_dmy'):
                d, mon, y = int(g[0]), g[1].lower(), int(g[2])
                mo = AR_MONTHS.get(mon) or EN_MONTHS.get(mon)
                if mo and 1 <= d <= 31:
                    item = dict(iso=_iso(y, mo, d), ambiguous=False,
                                rule='day, month name, year', precision='day')
            elif kind == 'en_mdy':
                mon, d, y = g[0].lower(), int(g[1]), int(g[2])
                mo = EN_MONTHS.get(mon)
                if mo and 1 <= d <= 31:
                    item = dict(iso=_iso(y, mo, d), ambiguous=False,
                                rule='month name, day, year', precision='day')
            elif kind == 'en_md':
                mon, d = g[0].lower(), int(g[1])
                mo = EN_MONTHS.get(mon)
                if mo and 1 <= d <= 31:
                    item = dict(iso=f'--{mo:02d}-{d:02d}', ambiguous=False,
                                rule='month name and day, no year in the text',
                                precision='month-day',
                                note='year absent; not filled in from the document')
            elif kind in ('en_dm', 'ar_dm'):
                d, mon = int(g[0]), g[1].lower()
                mo = AR_MONTHS.get(mon) or EN_MONTHS.get(mon)
                if mo and 1 <= d <= 31:
                    item = dict(iso=f'--{mo:02d}-{d:02d}', ambiguous=False,
                                rule='day and month name, no year in the text',
                                precision='month-day',
                                note='year absent; not filled in from the document')
            if item:
                item['original'] = text[m.start():m.end()]
                item['kind'] = kind
                spans.append((m.start(), m.end()))
                found.append(item)

    found.sort(key=lambda x: flat.find(to_ascii_digits(x['original'])))
    return found
