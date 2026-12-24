import re
import sqlite3
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import Mock

import browser_run_arxiv as b
import search_gateway as g
from live_search import Unavailable

OWNER='00000000-0000-4000-8000-000000000001'
ENV={'VERCEL_ENV':'production','OFFICE_INTELLIGENCE_OWNER_ID':OWNER,'OFFICE_BROWSER_RUN_ARXIV_ENABLED':'1',
     'OFFICE_BROWSER_RUN_ARXIV_KEY':'a'*40,'OFFICE_SEARCH_OWNERS':OWNER,'OFFICE_LIVE_SEARCH_ENABLED':'1'}
HTML='<html><head><meta name="citation_arxiv_id" content="1706.03762"><meta name="citation_title" content="Example public title"></head><body>fixture only</body></html>'
TARGET='arxiv-browser:1706.03762'


class BrowserRunTests(unittest.TestCase):
    def test_narrow_request(self):
        body=b.render_request('1706.03762')
        self.assertEqual(body['url'],'https://arxiv.org/abs/1706.03762')
        pattern=body['allowRequestPattern'][0]
        self.assertTrue(re.fullmatch(pattern,body['url']))
        for url in (body['url']+'?a=1',body['url']+'/extra','https://arxiv.org.evil/abs/1706.03762','https://127.0.0.1'):
            self.assertFalse(re.fullmatch(pattern,url))
        self.assertFalse(body['setJavaScriptEnabled'])
        self.assertEqual(body['allowResourceTypes'],['document'])
        self.assertNotIn('cookies',body)

    def test_metadata_only(self):
        r=b.receipt('1706.03762',HTML)
        self.assertEqual(r['title'],'Example public title')
        self.assertEqual(r['excerpt'],'arXiv ID: 1706.03762')
        self.assertNotIn('fixture only',str(r))
        self.assertEqual(r['verification'],'lookup_only_not_evidence')
        for html in (HTML.replace('1706.03762','1706.03763'),HTML.replace('<head>','<head><meta name="robots" content="noindex">'),HTML.replace('Example public title','Access denied')):
            with self.assertRaises(Unavailable):b.receipt('1706.03762',html)

    def test_requires_lease_and_respects_robots(self):
        calls=[]
        @contextmanager
        def permit():
            calls.append('claim');yield;calls.append('release')
        robots=Mock(return_value=(b'User-agent: *\nCrawl-delay: 15\nAllow: /abs\n','text/plain','','utf-8'))
        fetch=Mock(return_value=HTML)
        sleep=Mock()
        r=b.read(TARGET,OWNER,ENV,permit,fetch=fetch,robots=robots,sleep=sleep)
        self.assertEqual(r['receipt']['method'],'cloudflare_browser_run_metadata')
        sleep.assert_called_once_with(15)
        self.assertEqual(calls,['claim','release'])
        fetch.assert_called_once_with('1706.03762','a'*40)
        fetch.reset_mock()
        robots.return_value=(b'User-agent: *\nDisallow: /abs\n','text/plain','','utf-8')
        with self.assertRaises(Unavailable):b.read(TARGET,OWNER,ENV,permit,fetch=fetch,robots=robots,sleep=sleep)
        with self.assertRaises(Unavailable):b.read(TARGET,OWNER,ENV,None,fetch=fetch,robots=robots,sleep=sleep)
        with self.assertRaises(Unavailable):b.read(TARGET,'other',ENV,permit,fetch=fetch,robots=robots,sleep=sleep)
        fetch.assert_not_called()

    def test_gateway_consent(self):
        from unittest.mock import patch
        req={'action':'search_live_read','expected_owner':OWNER,'consent':True,'target':TARGET}
        bridge=Mock(return_value={'claimed':False})
        auth=lambda *_:OWNER
        with patch('browser_run_arxiv.get_raw') as fetch:
            with self.assertRaises(g.Problem) as err:g.dispatch({**req,'consent':False},'session',bridge,auth,ENV)
            self.assertEqual(err.exception.status,409)
            bridge.assert_not_called()
            with self.assertRaises(g.Problem) as err:g.dispatch(req,'session',bridge,auth,ENV)
            self.assertEqual(err.exception.status,429)
            self.assertEqual(bridge.call_args.args,('browser_run_arxiv_claim',))
            fetch.assert_not_called()
        self.assertTrue(g.dispatch({'action':'search_live_status'},'session',bridge,auth,ENV)['arxiv_browser_read'])

    def test_global_daily_budget(self):
        root=Path(__file__).resolve().parents[2]/'backend/cloudflare'
        source=(root/'worker-google.mjs').read_text(encoding="utf-8")
        claim=re.search(r'`(INSERT INTO office_browser_run_arxiv_lease[^`]+)`',source)[1]
        finish=re.search(r'`(UPDATE office_browser_run_arxiv_lease[^`]+)`',source)[1]
        with sqlite3.connect(':memory:') as db:
            db.executescript((root/'migration-browser-run-arxiv.sql').read_text(encoding="utf-8"))
            for i in range(20):
                now=100+i*15
                self.assertEqual(db.execute(claim,(OWNER,str(i),now+200,0,now,0)).fetchone(),(1,))
                self.assertIsNone(db.execute(claim,('other','0',now+201,0,now+1,0)).fetchone())
                self.assertEqual(db.execute(finish,(now+15,OWNER,str(i),now)).fetchone(),(1,))
            self.assertIsNone(db.execute(claim,(OWNER,'x',600,0,400,0)).fetchone())
            self.assertEqual(db.execute(claim,(OWNER,'new',86600,1,86400,1)).fetchone(),(1,))
            self.assertIsNone(db.execute(finish,(86416,OWNER,'x',86401)).fetchone())
