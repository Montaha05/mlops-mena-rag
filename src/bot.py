#!/usr/bin/env python3
"""A Telegram bot that answers with the same words as the command line.

Long polling, no webhook, so it runs on any host that can keep a process alive
without a public URL. It is a thin wrapper: every reply comes from
`answer.Extractive.answer()` (or `answer.Generative` when `--llm` is passed), so
the bot cannot answer differently from the system that was measured - the same
quote, the same section and page, the same refusal, the same damaged-line note.

    python src/bot.py --token-file /path/to/token
    python src/bot.py --token-file /path/to/token --llm --key-file /path/to/key
    python src/bot.py --token-file /path/to/token --once     # one polling round, then exit
    python src/bot.py --self-test                            # no network, no token

The token is read from a file at run time. It is never printed, never logged and
never written into an error message: this module builds every message it shows
from a status code and a short reason, and it never puts the request URL (which
contains the token) into one.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import paths  # noqa: E402  (src/ is on sys.path when this runs as a script)

API = 'https://api.telegram.org/bot'
MAX_MESSAGE = 3800          # Telegram's limit is 4096; leave room for the footer
POLL_TIMEOUT = 50
TOKEN_SHAPE = re.compile(r'^\d{6,12}:[A-Za-z0-9_-]{30,}$')


class BotUnavailable(Exception):
    """Any reason the bot cannot run. The message is safe to show."""


def read_token(path):
    if not path:
        raise BotUnavailable('no token: pass --token-file')
    try:
        with open(path, encoding='utf-8') as handle:
            token = handle.read().strip()
    except OSError:
        raise BotUnavailable('no token: the token file could not be read')
    if not token:
        raise BotUnavailable('no token: the token file is empty')
    if not TOKEN_SHAPE.match(token):
        raise BotUnavailable('unrecognised token shape: a BotFather token looks like '
                             '123456789:AA...')
    return token


def call(token, method, payload=None, timeout=POLL_TIMEOUT + 15):
    """One Bot API call. Errors carry a status and a reason, never the URL."""
    url = f'{API}{token}/{method}'
    body = json.dumps(payload or {}).encode('utf-8')
    request = urllib.request.Request(url, data=body,
                                     headers={'Content-Type': 'application/json'},
                                     method='POST')
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        detail = ''
        try:
            parsed = json.loads(exc.read().decode('utf-8'))
            detail = str(parsed.get('description') or '')[:80]
        except Exception:
            pass
        if exc.code == 401:
            raise BotUnavailable(f'token rejected - HTTP 401 {detail}'.strip())
        if exc.code == 409:
            raise BotUnavailable('another process is polling this bot (HTTP 409 Conflict)')
        if exc.code == 429:
            retry = 5
            try:
                retry = int(json.loads('{}') or retry)
            except Exception:
                pass
            raise BotUnavailable('rate limited by Telegram (HTTP 429); back off and retry')
        raise BotUnavailable(f'Telegram error - HTTP {exc.code} {detail}'.strip())
    except urllib.error.URLError as exc:
        raise BotUnavailable(f'network unreachable: {str(exc.reason)[:60]}')
    except TimeoutError:
        raise BotUnavailable('Telegram timed out')
    except json.JSONDecodeError:
        raise BotUnavailable('Telegram replied with something that is not JSON')
    if not isinstance(data, dict) or not data.get('ok'):
        raise BotUnavailable('Telegram refused the call')
    return data.get('result')


# ------------------------------------------------------------------ replies
def render(out, limit=MAX_MESSAGE):
    """The reply text for one answer. Plain text: no Markdown, no escaping bugs."""
    if out['status'] == 'answered':
        lines = ['«' + out['quote'].strip() + '»', '']
        where = [out.get('section') or 'front matter']
        pages = out.get('pages') or []
        if pages:
            where.append('page ' + ', '.join(str(p) for p in pages))
        if out.get('chunk'):
            where.append('chunk ' + out['chunk'])
        lines.append('— ' + ' · '.join(where))
        if out.get('evidence_damaged') and out.get('damage_note'):
            lines += ['', 'Note: ' + out['damage_note']]
        elif out.get('answer'):
            lines = [out['answer'].strip(), '', '«' + out['quote'].strip() + '»', '']
            lines.append('— ' + ' · '.join(where))
    else:
        lines = [out.get('message') or 'This is not in the knowledge base.']
        if out.get('why'):
            lines += ['', '(why: ' + out['why'] + ')']
    text = '\n'.join(lines).strip()
    if len(text) > limit:
        text = text[:limit - 1].rstrip() + '…'
    return text


def answer_for(question, extractive, generative=None):
    """The one place a reply is produced, so the bot cannot diverge."""
    if generative is not None:
        return generative.answer(question)
    return extractive.answer(question)


def self_test():
    """Render a few real answers without any network. Proves the code path."""
    from answer import Extractive
    extractive = Extractive()
    for question in ('Who founded MLOps MENA?',
                     'كورس الـ FDE بكام، وبياخد قد إيه؟',
                     'إمتى اتأسس مجتمع MLOps MENA؟'):
        out = answer_for(question, extractive)
        print('=' * 70)
        print('Q:', question)
        print(render(out))
    return 0


# -------------------------------------------------------------------- loop
def run(args):
    from answer import Extractive, Generative
    token = read_token(args.token_file)
    extractive = Extractive()
    generative = Generative(key_file=args.key_file) if args.llm else None

    offset = 0
    failures = 0
    while True:
        try:
            updates = call(token, 'getUpdates',
                           {'offset': offset, 'timeout': POLL_TIMEOUT,
                            'allowed_updates': ['message']})
            failures = 0
        except BotUnavailable as exc:
            if str(exc).startswith(('token rejected', 'unrecognised token',
                                    'another process')):
                raise
            failures += 1
            print(f'polling failed ({exc.reason if hasattr(exc, "reason") else exc}); '
                  f'attempt {failures}', file=sys.stderr)
            if failures >= 5:
                raise BotUnavailable(f'giving up after {failures} failed polls')
            time.sleep(min(2 ** failures, 30))
            continue

        for update in updates or []:
            offset = update['update_id'] + 1
            message = update.get('message') or {}
            text = (message.get('text') or '').strip()
            chat_id = (message.get('chat') or {}).get('id')
            if not text or chat_id is None:
                continue
            if text.startswith('/start') or text.startswith('/help'):
                reply = ('Ask me about MLOps MENA: courses, prices, roadmaps, sessions, '
                         'policies, the team. I quote the knowledge base and show the page. '
                         'If it is not in there, I say so instead of guessing.')
            else:
                out = answer_for(text, extractive, generative)
                reply = render(out)
                if (out.get('llm') or {}).get('fell_back_to'):
                    reply += '\n\n(generative path unavailable: ' + \
                             str(out['llm'].get('reason', 'unknown')) + '; ' \
                             'answered from the extractive path)'
            try:
                call(token, 'sendMessage', {'chat_id': chat_id, 'text': reply})
            except BotUnavailable as exc:
                print(f'could not reply to {chat_id}: {exc}', file=sys.stderr)
        if args.once:
            return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--token-file', help='file holding the BotFather token')
    parser.add_argument('--llm', action='store_true',
                        help='answer with the generative path, falling back to extractive')
    parser.add_argument('--key-file', help='file holding the model API key, for --llm')
    parser.add_argument('--once', action='store_true', help='one polling round, then exit')
    parser.add_argument('--self-test', action='store_true',
                        help='render three answers without a token or the network')
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    try:
        return run(args)
    except BotUnavailable as exc:
        print(f'bot cannot run: {exc}', file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
