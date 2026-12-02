#!/usr/bin/env python3
"""Unified search gateway: one endpoint rotating across Tavily (x2 accounts),
Exa and Firecrawl free quotas, with automatic fallback.

POST /v1/search  {"query": "...", "max_results": 5, "provider": "tavily|exa|firecrawl" (optional)}
Auth: Authorization: Bearer <gateway-key>  (or x-api-key header)
GET  /health
"""
import json, os, threading, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.environ.get('SEARCH_KEYS_DIR', os.path.expanduser('~/workspace/search-apis'))
GW_KEY = os.environ.get('SEARCH_GW_KEY') or open(os.environ.get('SEARCH_GW_KEY_FILE',
              os.path.expanduser('~/workspace/search-gateway/gateway-key.txt'))).read().strip()
PORT = int(os.environ.get('PORT') or os.environ.get('SEARCH_GW_PORT', '3000'))
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'

ENV_KEYS = {'key-tavily.txt': 'TAVILY_KEY_1', 'key-tavily-2.txt': 'TAVILY_KEY_2',
            'key-exa.txt': 'EXA_KEY', 'key-firecrawl.txt': 'FIRECRAWL_KEY'}

def load(name):
    v = os.environ.get(ENV_KEYS.get(name, ''))
    if v:
        return v.strip()
    p = os.path.join(BASE, name)
    return open(p).read().strip() if os.path.exists(p) else None

TAVILY_KEYS = [k for k in (load('key-tavily.txt'), load('key-tavily-2.txt')) if k]
EXA_KEY = load('key-exa.txt')
FIRECRAWL_KEY = load('key-firecrawl.txt')

_lock = threading.Lock()
_rr = {'start': 0, 'tavily': 0}

def call(url, headers, payload, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json', 'User-Agent': UA, **headers},
                                 method='POST')
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())

def s_tavily(query, n):
    with _lock:
        i = _rr['tavily']; _rr['tavily'] += 1
    key = TAVILY_KEYS[i % len(TAVILY_KEYS)]
    d = call('https://api.tavily.com/search', {'Authorization': f'Bearer {key}'},
             {'query': query, 'max_results': n})
    return [{'title': r.get('title', ''), 'url': r.get('url', ''), 'content': r.get('content', '')}
            for r in d.get('results', [])]

def s_exa(query, n):
    d = call('https://api.exa.ai/search', {'x-api-key': EXA_KEY},
             {'query': query, 'type': 'fast', 'numResults': n,
              'contents': {'text': {'maxCharacters': 1200}}})
    return [{'title': r.get('title', ''), 'url': r.get('url', ''), 'content': r.get('text', '')}
            for r in d.get('results', [])]

def s_firecrawl(query, n):
    d = call('https://api.firecrawl.dev/v2/search', {'Authorization': f'Bearer {FIRECRAWL_KEY}'},
             {'query': query, 'limit': n})
    web = (d.get('data') or {}).get('web') or []
    return [{'title': r.get('title', ''), 'url': r.get('url', ''), 'content': r.get('description', '')}
            for r in web]

PROVIDERS = [('tavily', s_tavily), ('exa', s_exa), ('firecrawl', s_firecrawl)]

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/health':
            self._json(200, {'ok': True, 'providers': [n for n, _ in PROVIDERS],
                             'tavily_keys': len(TAVILY_KEYS)})
        else:
            self._json(404, {'error': 'not found'})

    def do_POST(self):
        if self.path != '/v1/search':
            return self._json(404, {'error': 'not found'})
        auth = self.headers.get('Authorization', '') or self.headers.get('x-api-key', '')
        if auth.replace('Bearer ', '') != GW_KEY:
            return self._json(401, {'error': 'unauthorized'})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            query = body['query']
            n = int(body.get('max_results', 5))
        except Exception:
            return self._json(400, {'error': 'bad request: need {"query": "..."}'})
        forced = body.get('provider')
        if forced:
            order = [(nm, fn) for nm, fn in PROVIDERS if nm == forced]
            if not order:
                return self._json(400, {'error': f'unknown provider {forced}'})
        else:
            with _lock:
                s = _rr['start']; _rr['start'] += 1
            order = [PROVIDERS[(s + i) % len(PROVIDERS)] for i in range(len(PROVIDERS))]
        errors = {}
        for name, fn in order:
            try:
                results = fn(query, n)
                if results:
                    return self._json(200, {'query': query, 'provider': name, 'results': results})
                errors[name] = 'empty results'
            except urllib.error.HTTPError as e:
                errors[name] = f'HTTP {e.code}'
            except Exception as e:
                errors[name] = str(e)[:120]
        self._json(502, {'error': 'all providers failed', 'detail': errors})

if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', PORT), H).serve_forever()
