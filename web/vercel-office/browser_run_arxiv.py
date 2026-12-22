"""Optional, owner-approved public arXiv metadata read; no index, source text or AI."""
from datetime import datetime, timezone
import hashlib
import json
import os
import re
import time
import http.client
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from live_search import Unavailable, get_raw
from live_retrieval import HEADERS, literal_robots_delay, TextPage

ENDPOINT = 'https://api.cloudflare.com/client/v4/accounts/90c90d03971e5659d09001d9f04b66a6/browser-rendering/content'
ID = re.compile(r'[0-9]{4}\.[0-9]{4,5}')
PREFIX = 'arxiv-browser:'
AGENT = 'AIWritingOffice/1.0 (explicit public source retrieval)'


def available(owner, env=os.environ):
    return (env.get('VERCEL_ENV') == 'production' and env.get('OFFICE_BROWSER_RUN_ARXIV_ENABLED') == '1'
            and bool(owner) and owner == env.get('OFFICE_INTELLIGENCE_OWNER_ID')
            and bool(re.fullmatch(r'[A-Za-z0-9_-]{32,128}', env.get('OFFICE_BROWSER_RUN_ARXIV_KEY', ''))))


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def render_request(ident):
    if not isinstance(ident, str) or not ID.fullmatch(ident):
        raise ValueError('Invalid arXiv identity')
    url = 'https://arxiv.org/abs/' + ident
    return {'url': url, 'allowRequestPattern': ['^' + url.replace('.', r'\.') + '$'],
            'allowResourceTypes': ['document'], 'setJavaScriptEnabled': False,
            'userAgent': AGENT, 'gotoOptions': {'waitUntil':'domcontentloaded','timeout':10000},
            'actionTimeout': 5000}


def _fetch(ident, key):
    req = Request(ENDPOINT, data=json.dumps(render_request(ident)).encode(), method='POST',
                  headers={'Authorization': 'Bearer '+key, 'Content-Type': 'application/json',
                           'Accept': 'application/json', 'Cache-Control':'no-store'})
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(req, timeout=20) as response:
            if response.status != 200:
                raise Unavailable('invalid_response')
            raw = response.read(512001)
        if len(raw) > 512000:
            raise Unavailable('invalid_response')
        result = json.loads(raw)
        if not isinstance(result,dict) or result.get('success') is not True or not isinstance(result.get('result'),str):
            raise Unavailable('invalid_response')
        return result['result']
    except HTTPError as exc:
        raise Unavailable('http_429' if exc.code == 429 else 'network_unavailable') from None
    except (OSError,ValueError,TypeError,RecursionError,http.client.HTTPException):
        raise Unavailable('network_unavailable') from None


class Metadata(TextPage):
    def __init__(self):
        super().__init__()
        self.identity = set()
        self.article_title = set()

    def collect_meta(self, attrs):
        name = (attrs.get('name') or '').lower()
        value = (attrs.get('content') or '').strip()
        if name == 'citation_arxiv_id':
            self.identity.add(value)
        if name == 'citation_title' and 1 <= len(value) <= 300 and not re.search(r'[\x00-\x1f\x7f<>]',value):
            self.article_title.add(value)
        super().collect_meta(attrs)


def receipt(ident, html):
    if not isinstance(html,str) or not 1 <= len(html.encode('utf-8')) <= 500000:
        raise Unavailable('invalid_response')
    parsed = Metadata(); parsed.feed(html); parsed.close()
    if parsed.denied or parsed.identity != {ident} or len(parsed.article_title) != 1:
        raise Unavailable('access_requires_review')
    title = next(iter(parsed.article_title))
    if re.search(r'captcha|access denied|verify (?:that )?you are human|just a moment', title, re.I):
        raise Unavailable('access_requires_review')
    # Metadata only: Cloudflare REST does not expose the origin's full HTTP headers.
    return {'url':'https://arxiv.org/abs/'+ident,'title':title,'excerpt':'arXiv ID: '+ident,
            'method':'cloudflare_browser_run_metadata','verification':'lookup_only_not_evidence',
            'raw_sha256':hashlib.sha256(html.encode()).hexdigest(),
            'license_note':'Public page metadata, not a full-text read or scientific validation.'}


def read(target,owner,env,permit,*,fetch=_fetch,robots=get_raw,sleep=time.sleep):
    if not available(owner,env):
        raise Unavailable('browser_arxiv_disabled')
    if not isinstance(target,str) or not target.startswith(PREFIX) or not ID.fullmatch(target[len(PREFIX):]):
        raise ValueError('Invalid arXiv identity')
    if permit is None:
        raise Unavailable('browser_arxiv_lease_required')
    ident=target[len(PREFIX):]
    with permit():
        # Follow actual robots rules; accept at most a 30s crawl delay, no fail-open.
        raw,_,_,_=robots('https://arxiv.org/robots.txt',{**HEADERS,'Accept':'text/plain'},
                        limit=64000, media_types=('text/plain',))
        sleep(max(15,literal_robots_delay(raw,'/abs/'+ident,max_delay=30)))
        item=receipt(ident,fetch(ident,env['OFFICE_BROWSER_RUN_ARXIV_KEY']))
    return {'schema':'office.live-read.v1','target':target,'receipt':item,
            'retrieved_at':datetime.now(timezone.utc).isoformat(),'storage':'none','ai_calls':0}
