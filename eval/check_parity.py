#!/usr/bin/env python3
"""Release gate: the page and the Python must answer the 20 questions the same way.

There are now two implementations of one answer layer - `answer.py` and
`demo/answer.js` - and a change to either one can silently pull them apart. This
script is the check that catches it, and it is meant to be run before anything is
published:

    python check_parity.py

What it compares, all on the same 20 questions, the same answer keys and the same
grading rule:

  1. the page against the Python's BM25 configuration (`--method bm25`), which is
     the configuration the page runs. This must match exactly - verdict, status,
     quoted chunk and quote text - because they are the same arithmetic;
  2. the page against the measured system (hybrid retrieval). The pass/fail table
     must match question for question; the quoted passage may differ only for the
     questions listed in ALLOWED below, each with its reason;
  3. the numbers the page prints in its footer against the numbers measured here,
     so the page cannot go on claiming a score the repository no longer has.

Exit code 0 means the gate passed. Anything else is a failure, printed with the
question, the two values and which side said what.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import paths  # noqa: E402  (this import needs the path above)
paths.ensure_importable()
import json  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

ROOT = paths.ROOT
ALLOWED = {
    'q02': 'both pass; the page quotes the statistics row, the hybrid quotes the YouTube '
           'block, and both carry 108 and 3.52K',
    'q11': 'both pass; the hybrid now quotes the Arabic duplicate of the roadmap row '
           '(c030) and the page quotes the table itself (c027), after Arabic punctuation '
           'stopped being glued to the last word of a token',
    'q16': 'both fail; the hybrid answers from the Arabic "2-1" line, the page declines - '
           'neither is the key, so the verdict is the same',
    'q17': 'both decline; only the closest chunk differs, and the page does not show it',
    'q19': 'both decline; only the closest chunk differs',
    'q20': 'both decline; only the closest chunk differs',
}


def python_rows(method):
    import evaluate_answers
    from answer import Extractive
    return evaluate_answers.run(0.5, Extractive(str(paths.CHUNKS), method=method))


def js_rows():
    if not (ROOT / 'demo' / 'parity.js').exists():
        fail('demo/parity.js is missing')
    try:
        done = subprocess.run(['node', 'demo/parity.js', '--json'], cwd=str(ROOT),
                              capture_output=True, text=True, timeout=300)
    except FileNotFoundError:
        fail('node is not installed; the page cannot be checked without it')
    if done.returncode != 0:
        fail('node demo/parity.js failed:\n' + (done.stderr or done.stdout).strip()[:2000])
    return json.loads(done.stdout)


def fail(message):
    print('\nGATE FAILED: ' + message)
    raise SystemExit(1)


def compare(reference, page, label, strict, allowed=None):
    """-> list of problems. `strict` also compares status, chunk and quote text."""
    problems = []
    for rid in reference:
        a, b = reference[rid], page.get(rid)
        if b is None:
            problems.append(f'{rid}: the page returned no row')
            continue
        if a['verdict'] != b['verdict']:
            problems.append(f"{rid}: verdict {a['verdict']} (Python) vs {b['verdict']} (page) "
                            f"- {a['why']} / {b['why']}")
            continue
        if not strict:
            continue
        if allowed and rid in allowed:
            continue
        for field in ('status', 'chunk', 'quote'):
            if a[field] != b[field]:
                problems.append(f"{rid}: {field} differs (Python {str(a[field])[:60]!r} vs "
                                f"page {str(b[field])[:60]!r})")
    for rid in page:
        if rid not in reference:
            problems.append(f'{rid}: the page returned a row the Python did not')
    print(f'  {label}: ' + ('ok' if not problems else f'{len(problems)} problem(s)'))
    return problems


def bot_selfcheck():
    """The Worker bot must reply with the page's words, and refuse a forged call."""
    script = ROOT / 'bot' / 'selfcheck.js'
    if not script.exists():
        return ['bot/selfcheck.js is missing']
    try:
        done = subprocess.run(['node', str(script)], cwd=str(ROOT),
                              capture_output=True, text=True, timeout=300)
    except FileNotFoundError:
        return ['node is not installed; the bot cannot be checked without it']
    if done.returncode != 0:
        return ['node bot/selfcheck.js failed:\n' + (done.stderr or done.stdout).strip()[:1500]]
    tail = [l for l in done.stdout.strip().split('\n') if l.strip()][-4:]
    print('  bot vs page: ok (' + '; '.join(tail[:2]) + ')')
    return []


def footer_claim():
    """The score the page tells a stranger, as three numbers."""
    html = (ROOT / 'demo' / 'index.html').read_text(encoding='utf-8')
    match = re.search(r'(\d+) of (\d+) answerable, (\d+) of (\d+) correctly declined', html)
    if not match:
        return None
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)), int(match.group(4)))


# Questions that are NOT part of the evaluation set. They hold the two engines
# together on a class of Arabic phrasing the 20 questions do not cover: a
# question ending in Arabic punctuation, where a tokeniser that keeps the "?"
# glued to the last word matches nothing and the two engines drift apart.
PROBES = [
    # q07's phrasing, both halves: the answer layer must not treat a two-part reply
    # ("X is the founder; no co-founder is stated") as a refusal, and the page and
    # the Python must keep answering it the same way.
    'Who founded MLOps MENA, and is there a co-founder?',
    'مين مؤسس MLOps MENA؟',
    'كام مشترك في قناة اليوتيوب؟',
    'إيه كتاب الـ Book Club الحالي ومين اللي بيقدمه؟',
]


def probe_parity():
    """The page and Python --method bm25 must answer each probe identically."""
    from answer import Extractive
    engine = Extractive(str(paths.CHUNKS), method='bm25')
    problems = []
    for question in PROBES:
        mine = engine.answer(question)
        try:
            done = subprocess.run(['node', 'demo/parity.js', '--ask', question], cwd=str(ROOT),
                                  capture_output=True, text=True, timeout=120)
        except FileNotFoundError:
            return ['node is not installed, so the page cannot be run']
        if done.returncode != 0:
            problems.append('probe "' + question + '": the page failed: ' + done.stderr.strip()[:160])
            continue
        theirs = json.loads(done.stdout)
        if mine['status'] != theirs['status']:
            problems.append('probe "' + question + '": page says ' + theirs['status']
                            + ', Python says ' + mine['status'])
        elif mine['status'] == 'answered':
            a = ' '.join((mine.get('quote') or '').split())
            b = ' '.join((theirs.get('quote') or '').split())
            if a != b:
                problems.append('probe "' + question + '": the two engines quote different text')
    if not problems:
        print('  probes: ' + str(len(PROBES)) + ' Arabic phrasings answered identically by both engines')
    return problems


def main():
    print('parity gate: the page against the Python answer layer, 20 questions\n')
    page = {r['id']: r for r in js_rows()}
    problems = []

    # 1. the page must be exact against the configuration it runs
    bm25 = {r['id']: r for r in python_rows('bm25')}
    problems += compare(bm25, page, 'page vs Python --method bm25 (must be exact)', strict=True)

    # 2. and must keep the measured system's verdicts
    try:
        hybrid = {r['id']: r for r in python_rows('hybrid')}
    except SystemExit as exc:                     # the embedding model is not installed
        print(f'  page vs Python hybrid: SKIPPED (no embedding model: {str(exc)[:120]}...)')
        hybrid = None
    if hybrid is not None:
        problems += compare(hybrid, page, 'page vs Python hybrid (verdicts must match)',
                            strict=True, allowed=ALLOWED)
        for rid in sorted(ALLOWED):
            a, b = hybrid.get(rid), page.get(rid)
            if a and b and a['verdict'] != b['verdict']:
                problems.append(f'{rid}: an allowed difference is no longer verdict-neutral')

    # 2b. the two engines must not drift on phrasings the question set does not cover
    problems += probe_parity()

    # 3. the Telegram worker must answer with the page's words, and refuse a forged call
    problems += bot_selfcheck()

    # 4. the page must not claim a score the repository does not have
    claim = footer_claim()
    measured = bm25
    in_scope = [r for r in measured.values() if r['scope'] == 'in']
    out_scope = [r for r in measured.values() if r['scope'] == 'out']
    have = (sum(1 for r in in_scope if r['verdict'] == 'PASS'), len(in_scope),
            sum(1 for r in out_scope if r['verdict'] == 'PASS'), len(out_scope))
    if claim is None:
        problems.append('the page footer no longer states a score; update docs/demo-parity.md')
    elif claim != have:
        problems.append(f'the page claims {claim[0]} of {claim[1]} answerable and '
                        f'{claim[2]} of {claim[3]} declined; the code measures {have}')
    else:
        print(f'  page footer: ok ({have[0]} of {have[1]} answerable, '
              f'{have[2]} of {have[3]} declined)')

    if problems:
        print('\nGATE FAILED\n')
        for p in problems:
            print(' -', p)
        print('\nThe page and the Python have diverged. Fix the side that is wrong before '
              'publishing; a demo that answers differently from the measured system is worse '
              'than no demo.')
        return 1

    print('\nGATE PASSED: the page and the Python answer all 20 questions the same way.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
