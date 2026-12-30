#!/usr/bin/env python3
"""Check the rule that keeps a generated refusal on the refusal path.

    python eval/check_refusal_rule.py

A model that writes "the passages do not state this" instead of setting
`decline: true` has still refused. The answer layer must route that reply through
the same decline path as the extractive branch, so the message, the language and
the channel pointer are identical. This checks the screen on real phrasings, both
ways: what must decline, and what must not.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402

paths.ensure_importable()

import answer  # noqa: E402

# Must take the decline path: nothing but a statement that the fact is not there.
DECLINE_CASES = [
    'سنة تأسيس مجتمع MLOps MENA غير مذكورة في الوقت الحالي',
    'The passages do not state when the community was founded.',
    'This is not mentioned in the provided passages.',
    'No information about a co-founder is provided. The passages do not mention one.',
    'السعر غير مذكور في الصفحات المتاحة.',
]

# Must be answered: a real fact, even when the answer also notes an absence.
ANSWER_CASES = [
    'Aya Nasser Salama is the founder. No co-founder is mentioned on the site.',
    'المؤسسة هي آية ناصر سلامة. لا يوجد شريك مؤسس مذكور على الموقع.',
    'The roadmap takes six weeks. The price is not stated in this passage.',
    '322 resources across eight roadmaps.',
    '',
]

failures = []
for text in DECLINE_CASES:
    if not answer.says_not_stated(text):
        failures.append(('should decline', text))
for text in ANSWER_CASES:
    if answer.says_not_stated(text):
        failures.append(('should be answered', text))

# The refusal itself: both languages, and the channel pointer in both.
for lang in ('en', 'ar'):
    msg = answer.DECLINE[lang]
    if 'hello@mlopsmena.com' not in msg or 'academy.mlopsmena.com/en/contact' not in msg:
        failures.append(('refusal lost its channel pointer', lang))

if failures:
    for what, item in failures:
        print(f'FAIL  {what}: {item}')
    print(f'REFUSAL RULE FAILED: {len(failures)} case(s)')
    sys.exit(1)

print(f'REFUSAL RULE PASSED: {len(DECLINE_CASES)} not-stated phrasings decline, '
      f'{len(ANSWER_CASES)} answers with a fact are kept, refusal text carries the '
      f'channel pointer in both languages.')
