"""The optional generative branch: one call to a hosted model, with a hard floor.

This module knows two providers and nothing else:

  Google AI Studio (Gemini)  POST generativelanguage.googleapis.com/v1beta/models/<model>:generateContent
  Groq                       POST api.groq.com/openai/v1/chat/completions   (OpenAI-compatible)

Which one is used is decided by the shape of the key, not by a config flag:
Gemini keys begin "AIza", Groq keys begin "gsk_". The key is read from a file the
caller names and is never logged, echoed or returned: every error this module
raises carries a status code and a short reason, never the request, never the
headers.

Everything here is optional. `ask()` raises `LLMUnavailable` for every reason a
call can fail - no key, wrong key, quota, rate limit, timeout, network, a reply
that is not JSON - and the caller (`answer.py --llm`) turns that into a fallback
to the extractive path rather than an exception a demo could die on.
"""
import json
import os
import re
import urllib.error
import urllib.request

GEMINI_HOST = 'https://generativelanguage.googleapis.com/v1beta/models'
GROQ_HOST = 'https://api.groq.com/openai/v1/chat/completions'
# tried in order: the alias the console hands out first, then two stable names
GEMINI_MODELS = ('gemini-flash-lite-latest', 'gemini-flash-latest', 'gemini-2.5-pro')
# Groq retires model names: a retired one answers 404, so this is a chain that
# moves on, exactly like the Gemini list above. These three are the ones the
# account this project was tested with can call (checked against
# GET https://api.groq.com/openai/v1/models).
GROQ_MODELS = ('openai/gpt-oss-120b', 'openai/gpt-oss-20b', 'qwen/qwen3.8-27b')


class LLMUnavailable(Exception):
    """Any reason the generative branch cannot answer. The message is safe to show."""

    def __init__(self, reason, detail=''):
        super().__init__(reason)
        self.reason = reason
        self.detail = detail


def detect_provider(key):
    """-> 'gemini', 'groq', or None. By shape only; the value is never echoed."""
    if not key:
        return None
    if key.startswith('AIza') and len(key) >= 30:
        return 'gemini'
    if key.startswith('AQ.') and len(key) >= 40:      # the newer Google AI Studio shape
        return 'gemini'
    if key.startswith('gsk_'):
        return 'groq'
    if key.startswith('sk-'):
        return 'groq'
    return None


def read_key(path):
    """Read a key from a private file, or raise LLMUnavailable('no key')."""
    if not path:
        raise LLMUnavailable('no key')
    try:
        with open(path, encoding='utf-8') as handle:
            key = handle.read().strip()
    except OSError:
        raise LLMUnavailable('no key', 'the key file could not be read')
    if not key:
        raise LLMUnavailable('no key', 'the key file is empty')
    return key


def _post(url, payload, headers, timeout=60):
    body = json.dumps(payload).encode('utf-8')
    request = urllib.request.Request(url, data=body, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode('utf-8'))
    except urllib.error.HTTPError as exc:
        # the body can echo the request; only the status and a short code are kept
        detail = ''
        try:
            parsed = json.loads(exc.read().decode('utf-8'))
            error = parsed.get('error') if isinstance(parsed, dict) else None
            if isinstance(error, dict):
                detail = str(error.get('status') or error.get('code') or '')[:60]
        except Exception:
            pass
        if exc.code in (401, 403):
            raise LLMUnavailable('key rejected', f'HTTP {exc.code} {detail}'.strip())
        if exc.code == 429:
            raise LLMUnavailable('rate limited or quota exhausted',
                                 f'HTTP 429 {detail}'.strip())
        if exc.code in (503, 500):
            raise LLMUnavailable('provider overloaded', f'HTTP {exc.code} {detail}'.strip())
        raise LLMUnavailable('provider error', f'HTTP {exc.code} {detail}'.strip())
    except urllib.error.URLError as exc:
        raise LLMUnavailable('network unreachable', str(exc.reason)[:80])
    except TimeoutError:
        raise LLMUnavailable('provider timed out')
    except json.JSONDecodeError:
        raise LLMUnavailable('provider replied with something that is not JSON')


def _gemini(key, prompt, timeout):
    """Try each model name in turn: a busy or retired model is not a failure."""
    payload = {
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {'temperature': 0, 'maxOutputTokens': 900,
                             'responseMimeType': 'application/json'},
    }
    last = None
    for model in GEMINI_MODELS:
        url = f'{GEMINI_HOST}/{model}:generateContent'
        try:
            data = _post(url, payload, {'Content-Type': 'application/json',
                                        'x-goog-api-key': key}, timeout)
        except LLMUnavailable as exc:
            last = exc
            if exc.reason in ('key rejected',):
                raise
            continue                       # a busy or retired model: try the next
        try:
            return data['candidates'][0]['content']['parts'][0]['text']
        except (KeyError, IndexError):
            last = LLMUnavailable('provider returned no text', 'empty candidate list')
            continue
    raise last or LLMUnavailable('provider error', 'no model answered')


def _groq(key, prompt, timeout):
    last = None
    for model in GROQ_MODELS:
        payload = {
            'model': model,
            'temperature': 0,
            'max_tokens': 700,
            'response_format': {'type': 'json_object'},
            'messages': [{'role': 'user', 'content': prompt}],
        }
        try:
            data = _post(GROQ_HOST, payload, {'Content-Type': 'application/json',
                                              'Authorization': 'Bearer ' + key}, timeout)
        except LLMUnavailable as exc:
            last = exc
            continue                       # a retired or busy model: try the next
        try:
            return data['choices'][0]['message']['content']
        except (KeyError, IndexError):
            last = LLMUnavailable('provider returned no text', 'empty choice list')
            continue
    raise last or LLMUnavailable('provider error', 'no Groq model answered')


def ask(prompt, key_file, timeout=60):
    """One call. -> (provider, raw reply text). Raises LLMUnavailable."""
    key = read_key(key_file)
    provider = detect_provider(key)
    if provider is None:
        raise LLMUnavailable('unrecognised key shape',
                             'expected a Gemini key (AIza...) or a Groq key (gsk_...)')
    try:
        if provider == 'gemini':
            return provider, _gemini(key, prompt, timeout)
        return provider, _groq(key, prompt, timeout)
    finally:
        # the key lives only in this frame
        key = None


def parse_reply(text):
    """-> dict. The model is asked for JSON; tolerate a fenced block around it."""
    if text is None:
        raise LLMUnavailable('empty reply')
    cleaned = text.strip()
    fence = re.search(r'```(?:json)?\s*(.+?)\s*```', cleaned, re.S)
    if fence:
        cleaned = fence.group(1)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find('{'), cleaned.rfind('}')
        if start == -1 or end <= start:
            raise LLMUnavailable('reply was not JSON')
        try:
            parsed = json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError:
            raise LLMUnavailable('reply was not JSON')
    if not isinstance(parsed, dict):
        raise LLMUnavailable('reply was not a JSON object')
    return parsed
