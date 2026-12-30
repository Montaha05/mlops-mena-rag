"""Numeral runs that the document itself proves are drawn backwards.

The rule is deliberately narrow: a reversed run is corrected only when a twin
inside the same document states the same number in readable order, and the
proof is recorded next to the correction. A run that merely looks odd (a
descending range, a misplaced thousands group) is left exactly as the page
shows it and stays flagged.

Keys are record ids from clean.jsonl.
"""

PROOFS = {
    # the FDE / LLMOps program price: the English twin on the same page says
    # "EGP 5000" for the same program, in the same paragraph group
    'p10-b05': [('000,5', '5000',
                 'same page, English twin of this paragraph: "LLM Ops program — '
                 '6 weeks, 5 h / week, EGP 5000"')],
    'p10-b08': [('000,5', '5000',
                 'continuation of the same paragraph; the English twin on the same '
                 'page says "EGP 5000"')],
    # enrolled count: stated twice elsewhere in readable order
    'p10-b04': [('.54', '54',
                 'page 3 table row "MLOps Practitioner enrolled | 54 students" and '
                 'page 7 "MLOps Practitioner = free, self-paced, 54 enrolled"'),
                # the pass mark of the session quiz: the same paragraph's English
                # twin on the same page draws it in order
                ('08٪', '80٪',
                 'same page, English twin of this paragraph: "quiz >= 80 . %"; the '
                 'FAQ answer on page 16 repeats "score at least 80 % on every '
                 'session quiz"')],
    # subscriber and video counts: the same line carries the English half
    'p14-b03': [('5.3', '3.5',
                 'same line, English half: "Subscribers: 3.52K (≈3,520)"'),
                ('.108', '108',
                 'same line, English half: "Videos: 108"')],
    # the beginner roadmap duration: the English table row for the same roadmap
    'p12-b08': [('9–6', '6–9',
                 'page 11 table row for the same roadmap: "Basic MLOps Engineer | '
                 'Beginner → job-ready | 6–9 months · 10–15h/wk"'),
                ('15–10', '10–15',
                 'page 11 table row for the same roadmap: "6–9 months · 10–15h/wk"')],
    # specialisation count: the English table row for the same roadmap
    'p12-b11': [('3–2', '2–3',
                 'page 12 table row for the same roadmap: "MLOps Roadmap for Seniors '
                 '| Ongoing — pick 2–3 specialisations"')],
}


def apply(record_id, text):
    """-> (text, corrections applied)."""
    applied = []
    for old, new, proof in PROOFS.get(record_id, []):
        if old in text:
            text = text.replace(old, new)
            applied.append({'original': old, 'corrected': new, 'proof': proof})
    return text, applied
