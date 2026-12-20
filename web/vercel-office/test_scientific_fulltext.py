"""Controlled OA XML/transport tests; not live registry evidence."""
import hashlib
import unittest
import socket
import ssl
from urllib.error import HTTPError, URLError
from unittest.mock import patch
from scientific_runtime import run, EngineProblem
from scientific_fulltext import FLAG, MAX_BYTES, XML_IDLE_SECONDS, extract_document, fetch_xml, fulltext_url, parse_xml, retrieve
from harness_contract import parameters

PMCID='PMC9992853'
ENV={FLAG:'1'}
def xml(body='<sec><title>Results</title><p>Teaching outcomes changed by 12 percentage points.</p></sec>',license_url='http://creativecommons.org/licenses/by/4.0/',ident=PMCID):
 return (f'''<?xml version="1.0" encoding="UTF-8"?><article xmlns:xlink="http://www.w3.org/1999/xlink"><front><article-meta>
<article-id pub-id-type="pmc">{ident}</article-id><title-group><article-title>Computational education methods</article-title></title-group>
<contrib-group><contrib contrib-type="author"><name><given-names>Public</given-names><surname>Author</surname></name></contrib></contrib-group>
<permissions><license xlink:href="{license_url}"><license-p>Attribution required.</license-p></license></permissions>
<abstract><p>A computational education study.</p></abstract></article-meta></front><body>{body}</body>
<back><ref-list><ref><mixed-citation>Public methods reference.</mixed-citation></ref></ref-list></back></article>''').encode()

class FullTextTests(unittest.TestCase):
 def params(self,**extra):return {'pmcid':PMCID,'approved_public_value':PMCID,**extra}
 def test_full_text_provenance_offsets_and_common_runtime_zero_tokens(self):
  raw=xml('<sec><title>Methods</title><p>Đà Nẵng 😀 methods.</p><table-wrap><table><tr><th>Year</th><th>Count</th></tr><tr><td>2025</td><td>12</td></tr></table></table-wrap></sec>')
  _,_,document,chunks,_=extract_document(raw,PMCID)
  result=retrieve(self.params(),env=ENV,transport=lambda _:raw);doc=result['document']
  self.assertEqual(doc['authors'],['Public Author'])
  self.assertEqual(doc['license_url'],'https://creativecommons.org/licenses/by/4.0/')
  self.assertEqual(doc['raw_sha256'],hashlib.sha256(raw).hexdigest())
  self.assertEqual(doc['document_sha256'],hashlib.sha256(document.encode()).hexdigest())
  self.assertEqual(doc['verification'],'retrieved_not_fact_verified');self.assertIsNone(doc['page'])
  self.assertIn('2025\t12',document);self.assertIn('Đà Nẵng 😀 methods.',document);self.assertIn('Public methods reference.',document)
  self.assertEqual(''.join(c['text'] for c in chunks),document)
  for match in result['matches']:self.assertEqual(match['text'],document[match['start']:match['end']])
  with patch('scientific_fulltext.fetch_xml',return_value=raw):response=run({'revision':7},{'operation':'evidence','parameters':self.params()},env=ENV)
  self.assertTrue(response['network_used']);self.assertEqual(response['llm_calls'],response['ai_tokens'],0)
  self.assertEqual(response['project_revision'],7)
 def test_flag_consent_and_public_identifier_guards_before_network(self):
  with patch('scientific_fulltext.fetch_xml') as network:
   with self.assertRaises(EngineProblem) as blocked:retrieve(self.params(),env={})
   self.assertEqual(blocked.exception.status,503)
   for bad in ('https://example.org/','PMC1/../private','PMC0','pmc123',None):
    with self.assertRaises(EngineProblem):retrieve(self.params(pmcid=bad,approved_public_value=bad),env=ENV)
   for extra in ({'approved_public_value':'PMC123'},{'query':'private notes'},{'pdf_base64':'private'},
                 {'section_start':0},{'section_count':5},{'section_count':True},{'expected_document_sha256':'bad'}):
    with self.subTest(extra=extra),self.assertRaises(EngineProblem):retrieve(self.params(**extra),env=ENV)
  network.assert_not_called()
 def test_license_and_identifier_verified_not_inferred_from_access(self):
  for raw in (xml(license_url='https://creativecommons.org/licenses/by-nc/4.0/'),xml(license_url='https://example.org/claims-open'),xml(ident='PMC123'),xml().replace(b'license xlink:href=',b'license-copy xlink:href=').replace(b'</license>',b'</license-copy>')):
   with self.assertRaises(EngineProblem):parse_xml(raw,PMCID)
  self.assertIn('publicdomain/zero/1.0',parse_xml(xml(license_url='https://creativecommons.org/publicdomain/zero/1.0/'),PMCID)[2])
 def test_license_receipt_rejects_conflicts_and_keeps_equivalent_declarations(self):
  for alternate in (
    b'https://creativecommons.org/publicdomain/zero/1.0/',
    b'https://creativecommons.org/licenses/by/3.0/',
    b'https://creativecommons.org/licenses/by-nc/4.0/',
  ):
   for edited in (
     xml().replace(b'<license-p>',b'<license-p><ext-link xlink:href="'+alternate+b'"/>'),
     xml().replace(b'<license xlink:href=',b'<license href="'+alternate+b'" xlink:href='),
   ):
    with self.subTest(alternate=alternate):
     with self.assertRaises(EngineProblem) as error:
      parse_xml(edited,PMCID)
     self.assertEqual(error.exception.status,422)
  duplicate=xml().replace(b'<license-p>',b'<license-p><ext-link href="https://creativecommons.org/licenses/by/4.0"/>')
  self.assertEqual(parse_xml(duplicate,PMCID)[2],'https://creativecommons.org/licenses/by/4.0/')
 def test_external_dtd_never_loaded_and_entity_subsets_rejected(self):
  raw=xml().replace(b'<article xmlns',b'<!DOCTYPE article PUBLIC "JATS article" "https://example.org/never-fetched.dtd"><article xmlns')
  with patch('scientific_fulltext.build_opener',side_effect=AssertionError('DTD fetch')):self.assertEqual(parse_xml(raw,PMCID)[1],'Computational education methods')
  for declaration in (b'<!DOCTYPE article [<!ENTITY x "expanded">]>',b'<!DOCTYPE article SYSTEM "https://example.org/dtd" [ ]>'):
   with self.assertRaises(EngineProblem):parse_xml(xml().replace(b'<article xmlns',declaration+b'<article xmlns'),PMCID)
  for raw in (b'\xff\xfe<article/>',b'<article>\x00</article>',b'<article>'+b'<'*20,b'x'*(MAX_BYTES+1)):
   with self.assertRaises(EngineProblem):parse_xml(raw,PMCID)
 def test_continuation_covers_every_character_and_checks_changed_document(self):
  raw=xml('<sec><title>Large methods</title>'+''.join('<p>'+('Sentence %d. '%i)*300+'</p>' for i in range(12))+'</sec>')
  _,_,document,chunks,_=extract_document(raw,PMCID)
  self.assertGreater(len(chunks),4);self.assertEqual(chunks[0]['start'],0);self.assertEqual(chunks[-1]['end'],len(document))
  self.assertEqual(''.join(c['text'] for c in chunks),document)
  for a,b in zip(chunks,chunks[1:]):self.assertEqual(a['end'],b['start'])
  first=retrieve(self.params(section_count=2),env=ENV,transport=lambda _:raw)
  second=retrieve(self.params(section_start=3,expected_document_sha256=first['document']['document_sha256']),env=ENV,transport=lambda _:raw)
  self.assertEqual(second['matches'][0]['text'],chunks[2]['text'])
  with self.assertRaises(EngineProblem) as changed:retrieve(self.params(section_start=3,expected_document_sha256='0'*64),env=ENV,transport=lambda _:raw)
  self.assertEqual(changed.exception.status,409)
 def test_continuation_heading_follows_first_content_not_separator(self):
  heading = 'Results — primary outcome'
  raw = xml('<sec><title>Methods</title><p>' + 'Methods sentence. '*439 + '</p></sec>'
            '<sec><title>' + heading + '</title><p>' + 'Results sentence. '*350 + '</p></sec>')
  _, _, document, chunks, _ = extract_document(raw, PMCID)
  self.assertEqual(len(chunks), 2)
  second = chunks[1]
  self.assertTrue(second["text"].startswith("\n" + heading))
  self.assertEqual(second["section_title"], heading)
  self.assertEqual("".join(chunk["text"] for chunk in chunks), document)
  self.assertEqual(second["start"], document.index(heading) - 1)
  digest = hashlib.sha256(document.encode()).hexdigest()
  first = retrieve(self.params(), env=ENV, transport=lambda _:raw)
  result = retrieve(self.params(section_start=2, expected_document_sha256=first["document"]["document_sha256"]),
                    env=ENV, transport=lambda _:raw)
  match, = result["matches"]
  self.assertTrue(match["title"].endswith(" · " + heading))
  self.assertEqual((match["start"], match["end"]), (second["start"], second["end"]))
  self.assertEqual(match["text"], document[match["start"]:match["end"]])
  self.assertEqual(match["source_sha256"], digest)
  key = f'{PMCID}:{digest}:{match["start"]}:{match["end"]}'
  self.assertEqual(match["evidence_id"], "oa-" + hashlib.sha256(key.encode()).hexdigest())

 def test_transport_fixed_endpoint_single_attempt_and_no_credentials(self):
  self.assertEqual(fulltext_url(PMCID),'https://www.ebi.ac.uk/europepmc/webservices/rest/'+PMCID+'/fullTextXML')
  for code in (404,429,500,301):
   with patch('scientific_fulltext.build_opener') as opener:
    opener.return_value.open.side_effect=HTTPError(fulltext_url(PMCID),code,'failed',{},None)
    with self.assertRaises(EngineProblem) as error:fetch_xml(PMCID)
    self.assertEqual(error.exception.status,code if code in (404,429) else 502)
    opener.return_value.open.assert_called_once();request=opener.return_value.open.call_args.args[0]
    self.assertEqual(request.full_url,fulltext_url(PMCID));self.assertNotIn('Authorization',request.headers)
 def test_transport_distinguishes_dns_tls_headers_and_body_without_retry(self):
  for failing_stage,reason,expected in (
      ('open',socket.gaierror('private host'),'DNS unavailable'),
      ('open',ssl.SSLError('private certificate'),'TLS failed'),
      ('open',TimeoutError('private message'),'timed out during connection or response headers'),
      ('body',TimeoutError('private message'),'timed out during response body'),
  ):
   with self.subTest(stage=failing_stage,expected=expected),patch('scientific_fulltext.build_opener') as make:
    opener=make.return_value
    if failing_stage=='open':
     opener.open.side_effect=URLError(reason)
    else:
     body=opener.open.return_value.__enter__.return_value
     body.headers.get_content_type.return_value='application/xml'
     body.headers.get.return_value='identity'
     body.read.side_effect=reason
    with self.assertRaises(EngineProblem) as error:fetch_xml(PMCID)
    self.assertEqual(error.exception.status,503)
    self.assertIn(expected,str(error.exception))
    self.assertNotIn('private',str(error.exception))
    opener.open.assert_called_once()
    self.assertEqual(opener.open.call_args.kwargs['timeout'],XML_IDLE_SECONDS)
    if failing_stage=='body':body.read.assert_called_once_with(MAX_BYTES+1)

 def test_common_harness_tool_checks_fulltext_variant(self):
  self.assertEqual(parameters('sofia','evidence',self.params()),self.params())
  for extra in ({'query':'private'},{'approved_public_value':'different'}):
   with self.assertRaises(EngineProblem):parameters('sofia','evidence',self.params(**extra))

if __name__=='__main__':unittest.main()

class NcbiScientificTests(unittest.TestCase):
 def params(self,**extra):
  return {"pmcid":PMCID,"pmc_provider":"ncbi","approved_destination":"pmc.ncbi.nlm.nih.gov",
          "approved_public_value":PMCID,**extra}
 def test_ncbifulltext_reuses_bounded_scientific_evidence_and_continuation(self):
  from contextlib import contextmanager
  from ncbi_pmc_oai import FLAG as NCBI_FLAG,oai_id,url_for
  raw=(f'<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><GetRecord><record>'
       f'<header><identifier>{oai_id(PMCID)}</identifier></header><metadata>').encode()+xml(
       '<sec>'+''.join('<p>'+('Careful reporting on teaching. '*220)+'</p>' for _ in range(5))+'</sec>'
       ).split(b'?>',1)[1].replace(b'<article xmlns:',b'<article xmlns="" xmlns:',1)+b'</metadata></record></GetRecord></OAI-PMH>'
  calls=[]
  @contextmanager
  def lease():
   calls.append("claim");yield;calls.append("finish")
  env={NCBI_FLAG:"1"}
  with patch("ncbi_pmc_oai.fetch_record",return_value=raw) as provider,patch("scientific_fulltext.fetch_xml") as ebi:
   def read(**extra):
    return run({"revision":3},{"operation":"evidence","parameters":self.params(**extra)},env=env,ncbi_permit=lease)
   first=read()
   doc=first["document"];next_block=doc["next_block"]
   second=read(section_start=next_block,expected_document_sha256=doc["document_sha256"])
   self.assertEqual((first["ai_tokens"],first["llm_calls"],first["project_revision"]),(0,0,3))
   self.assertEqual(doc["retrieval_url"],url_for(PMCID))
   self.assertEqual(doc["raw_sha256"],hashlib.sha256(raw).hexdigest())
   self.assertEqual(doc["verification"],"retrieved_not_fact_verified")
   self.assertEqual(doc["url"],"https://pmc.ncbi.nlm.nih.gov/articles/"+PMCID+"/")
   self.assertEqual(second["matches"][0]["start"],first["matches"][0]["end"])
   with self.assertRaises(EngineProblem) as changed:
    read(section_start=next_block,expected_document_sha256="e"*64)
   self.assertEqual(changed.exception.status,409)
   self.assertEqual(provider.call_count,3)
   self.assertEqual(calls,["claim","finish"]*3)
   ebi.assert_not_called()
 def test_ncbifulltext_blocks_wrong_approval_and_missing_permit_before_fetch(self):
  from ncbi_pmc_oai import FLAG as NCBI_FLAG
  env={NCBI_FLAG:"1"}
  with patch("ncbi_pmc_oai.fetch_record") as provider,patch("scientific_fulltext.fetch_xml") as ebi:
   for params in (self.params(approved_destination="europepmc.org"),self.params(pmc_provider="alternate"),
                  self.params(approved_public_value="PMC1"),self.params(query="private")):
    with self.subTest(params=params),self.assertRaises(EngineProblem) as problem:
     run({},{"operation":"evidence","parameters":params},env=env,ncbi_permit=lambda:self.fail("lease"))
    self.assertEqual(problem.exception.status,400)
   for cfg,lease in (({},lambda:self.fail("lease")),(env,None)):
    with self.assertRaises(EngineProblem) as blocked:
     run({},{"operation":"evidence","parameters":self.params()},env=cfg,ncbi_permit=lease)
    self.assertEqual(blocked.exception.status,503)
   provider.assert_not_called();ebi.assert_not_called()
