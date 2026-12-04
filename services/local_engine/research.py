"""Explicit public bibliographic discovery. Metadata is not full-text evidence.

No arbitrary URLs, redirects, proxy settings, API keys, automatic retries or AI.
Trusted local embedding only; not an unauthenticated web search endpoint.
"""
import hashlib
import hmac
import json
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlencode, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError

from .queue import encoded
from .files import Denied

ENDPOINTS = {
    'crossref': 'https://api.crossref.org/works',
    'pubmed_search': 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi',
    'pubmed_summary': 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi',
}
MAX_BYTES = 2 * 1024 * 1024
NOTICE = 'Public registry metadata only; not full text, independent fact verification, or proof of publication status.'
DOI = re.compile(r'10\.\d{4,9}/[^\s<>"?#\\]+', re.I)


def digest(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def doi(value):
    if not isinstance(value, str):
        return None
    value = re.sub(r'^(?:https://(?:dx\.)?doi\.org/|doi:\s*)', '', value.strip(), flags=re.I)
    return value.lower() if len(value)<=255 and DOI.fullmatch(value) and value.isascii() and not any(ord(c)<32 for c in value) else None


def _text(value, cap=500):
    if not isinstance(value, str):
        return ''
    return ''.join(c for c in value if ord(c)>=32 and not 0xD800<=ord(c)<=0xDFFF).strip()[:cap]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _fetch(endpoint, params):
    # No environmental proxies or arbitrary URL values from documents/metadata.
    url = ENDPOINTS[endpoint] + '?' + urlencode(params)
    request = Request(url, headers={'Accept':'application/json','User-Agent':'AIWritingOffice/1.0 (bibliographic metadata; public API)'})
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=8) as response:
            raw = response.read(MAX_BYTES+1)
    except HTTPError as exc:
        raise Denied('Registry rate limit; try later manually' if exc.code==429 else 'Registry request failed; no automatic retry') from None
    except (URLError, TimeoutError, OSError):
        raise Denied('Registry unavailable; no automatic retry') from None
    if len(raw)>MAX_BYTES:
        raise Denied('Registry response too large')
    try:
        data=json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        raise Denied('Invalid registry response') from None
    if not isinstance(data,dict):
        raise Denied('Invalid registry response')
    return data, hashlib.sha256(raw).hexdigest()


def prepare_search(source, query, *, limit=5):
    if source not in ('crossref','pubmed') or type(limit) is not int or not 1<=limit<=10:
        raise Denied('Choose a supported public registry and 1–10 results')
    if (not isinstance(query,str) or not query.strip() or len(query)>180
            or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in query)):
        raise Denied('Enter a bounded public search query')
    plan={'schema':'office.research-query.v1','source':source,'query':query.strip(),
          'limit':limit,'notice':'The public query will be sent to the selected registry. Do not include private document content.'}
    return {'plan':plan,'approval_sha256':digest(plan)}


def _record(source, registry_id, title, authors, published, journal, ident, accessed, raw_hash):
    title=_text(title)
    if not title or not registry_id:
        return None
    link=('https://doi.org/'+quote(ident,safe='/') if source=='crossref'
          else 'https://pubmed.ncbi.nlm.nih.gov/'+registry_id+'/')
    data={'source':source,'registry_id':registry_id,'title':title,
          'authors':[_text(a,120) for a in authors[:12] if _text(a,120)],
          'published':_text(published,40) or None,'journal':_text(journal,250) or None,
          'doi':ident,'url':link,'accessed_at':accessed,'response_sha256':raw_hash,
          'verification':'registry_metadata_only'}
    return {'id':'ref-'+digest(data),**data}


def _crossref(data, limit, accessed, raw_hash):
    try:
        items=data['message']['items']
    except (KeyError,TypeError):
        raise Denied('Invalid Crossref response') from None
    if not isinstance(items,list):
        raise Denied('Invalid Crossref items')
    out=[]
    for item in items[:limit]:
        if not isinstance(item,dict):
            continue
        ident=doi(item.get('DOI'))
        if not ident:
            continue
        titles=item.get('title')
        authors=item.get('author')
        journal=item.get('container-title')
        date=item.get('published') or item.get('issued')
        parts=date.get('date-parts') if isinstance(date,dict) else None
        p=parts[0] if isinstance(parts,list) and parts else None
        published='-'.join(str(n).zfill(2) for n in p) if isinstance(p,list) and 1<=len(p)<=3 and all(type(n)is int and 0<n<=9999 for n in p) else ''
        record=_record('crossref',ident,titles[0] if isinstance(titles,list) and titles else '',
            [' '.join(filter(None,(_text(a.get('given'),120),_text(a.get('family'),120)))) for a in authors[:12] if isinstance(a,dict)] if isinstance(authors,list) else [],
            published,journal[0] if isinstance(journal,list) and journal else '',ident,accessed,raw_hash)
        if record:out.append(record)
    return out


def _pubmed(data, ids, accessed, raw_hash):
    result=data.get('result')
    if not isinstance(result,dict):
        raise Denied('Invalid PubMed summary')
    out=[]
    for uid in ids:
        item=result.get(uid)
        if not isinstance(item,dict) or item.get('uid')!=uid or item.get('error'):
            continue
        authors=item.get('authors')
        articleids=item.get('articleids')
        ident=next((d for a in articleids[:30] if isinstance(a,dict) and a.get('idtype')=='doi' and (d:=doi(a.get('value')))),None) if isinstance(articleids,list) else None
        record=_record('pubmed',uid,item.get('title'),[a.get('name') for a in authors[:12] if isinstance(a,dict)] if isinstance(authors,list) else [],
                       item.get('pubdate'),item.get('fulljournalname'),ident,accessed,raw_hash)
        if record:out.append(record)
    return out


def search(prepared, *, approved_sha256, fetch=_fetch, sleep=time.sleep, clock=time.time):
    """One reviewed public query; PubMed uses ESearch then ESummary, spaced apart."""
    if not isinstance(prepared,dict) or not isinstance(prepared.get('plan'),dict):
        raise Denied('Prepare public search first')
    p=prepared['plan']
    fresh=prepare_search(p.get('source'),p.get('query'),limit=p.get('limit'))
    if fresh!=prepared or not isinstance(approved_sha256,str) or not hmac.compare_digest(fresh['approval_sha256'],approved_sha256):
        raise PermissionError('Approve exact registry and query before network access')
    accessed=datetime.fromtimestamp(clock(),timezone.utc).isoformat()
    if p['source']=='crossref':
        data,raw_hash=fetch('crossref',{'query.bibliographic':p['query'],'rows':p['limit'],'select':'DOI,title,author,published,issued,container-title'})
        records=_crossref(data,p['limit'],accessed,raw_hash)
    else:
        data,_=fetch('pubmed_search',{'db':'pubmed','term':p['query'],'retmax':p['limit'],'retmode':'json','tool':'aiwritingoffice'})
        result=data.get('esearchresult')
        ids=result.get('idlist') if isinstance(result,dict) else None
        if not isinstance(ids,list) or len(ids)>p['limit'] or any(not isinstance(i,str) or not re.fullmatch(r'[1-9]\d{0,11}',i) for i in ids):
            raise Denied('Invalid PubMed identifiers')
        records=[]
        if ids:
            sleep(0.4)
            data,raw_hash=fetch('pubmed_summary',{'db':'pubmed','id':','.join(ids),'retmode':'json','tool':'aiwritingoffice'})
            records=_pubmed(data,ids,accessed,raw_hash)
    return {'schema':'office.research-catalog.v1','notice':NOTICE,'records':list({r['id']:r for r in records}.values())}


def select_catalog(catalog, ids):
    """Freeze explicitly selected bibliographic context, not evidence facts."""
    if (not isinstance(catalog,dict) or catalog.get('schema')!='office.research-catalog.v1'
            or not isinstance(catalog.get('records'),list) or len(catalog['records'])>40
            or not isinstance(ids,list) or not 1<=len(ids)<=5
            or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids)):
        raise Denied('Explicit bibliography selection required')
    available={}
    for r in catalog['records']:
        if not isinstance(r,dict) or r.get('verification')!='registry_metadata_only':
            raise Denied('Invalid registry record')
        if r.get('id')!='ref-'+digest({k:v for k,v in r.items() if k!='id'}):
            raise Denied('Registry record digest mismatch')
        available[r['id']]=r
    if any(i not in available for i in ids):
        raise Denied('Unknown bibliography record')
    selected=[available[i] for i in ids]
    if len(encoded(selected))>3000:
        raise Denied('Bibliography context budget exceeded')
    # Deduplicate DOI for grouping only; different registry records remain visible.
    groups={}
    for r in selected:
        groups.setdefault(r.get('doi') or r['source']+':'+r['registry_id'],[]).append(r['id'])
    return json.loads(encoded({'notice':NOTICE,'records':selected,'groups':groups}))
