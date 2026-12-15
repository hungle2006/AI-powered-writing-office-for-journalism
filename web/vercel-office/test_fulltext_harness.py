"""Real SQLite/Worker claim boundary with controlled OA XML, not live retrieval."""
import unittest
import json
from unittest.mock import patch
import test_harness_runtime as fixture
from test_scientific_fulltext import PMCID, xml
from scientific_fulltext import FLAG

class FullTextHarness(unittest.TestCase):
 setUp=fixture.Harness.setUp
 tearDown=fixture.Harness.tearDown
 bridge=fixture.Harness.bridge
 api=fixture.Harness.api
 create=fixture.Harness.create
 preview=fixture.Harness.preview
 step=fixture.Harness.step
 adapter=fixture.Harness.adapter
 def test_exact_preview_before_retrieval_and_checkpoint_before_handoff(self):
  with patch.dict(fixture.ENV,{FLAG:'1'}),patch('scientific_fulltext.fetch_xml',return_value=xml()) as network:
   self.create([{'id':'oa','role':'sofia','kind':'tool','tool':'evidence','parameters':{'pmcid':PMCID,'approved_public_value':PMCID}},
                {'id':'draft','role':'mia','kind':'model','deps':['oa']}])
   prepared=self.preview('oa');network.assert_not_called()
   disclosure=prepared['preview']['external_request']
   self.assertEqual(disclosure['public_value'],PMCID)
   self.assertEqual(disclosure['data_sent'],'public_identifier_only')
   self.assertTrue(disclosure['destination'].endswith('/'+PMCID+'/fullTextXML'))
   completed=self.step('oa',prepared)['workflow'];network.assert_called_once_with(PMCID)
   receipt=next(node for node in completed['nodes'] if node['task_id']=='oa')['result']['scientific']
   self.assertEqual(receipt['document']['pmcid'],PMCID)
   self.assertEqual(receipt['document']['verification'],'retrieved_not_fact_verified')
   self.assertEqual(self.invocations,[])
   draft=self.preview('draft')['preview']['payload']['task']
   context=json.loads(draft[draft.index('{'):])
   self.assertEqual(context['dependencies'][0]['result']['scientific']['matches'][0]['text'],receipt['matches'][0]['text'])
   self.assertIn('creativecommons.org/licenses/by/4.0',draft)
   self.assertIn(receipt['document']['document_sha256'],draft)
   network.assert_called_once()

 def test_ncbi_exact_preview_and_checkpoint_require_one_shared_lease(self):
  from contextlib import contextmanager
  import account_ai
  from ncbi_pmc_oai import FLAG as NCBI_FLAG,url_for,oai_id
  from search_gateway import Problem as SearchProblem
  params={"pmcid":PMCID,"pmc_provider":"ncbi","approved_destination":"pmc.ncbi.nlm.nih.gov",
          "approved_public_value":PMCID}
  raw=(f'<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><GetRecord><record>'
       f'<header><identifier>{oai_id(PMCID)}</identifier></header><metadata>').encode()+xml().split(
        b"?>",1)[1].replace(b"<article xmlns:",b'<article xmlns="" xmlns:',1)+b"</metadata></record></GetRecord></OAI-PMH>"
  trace=[]
  allow=False
  @contextmanager
  def lease(bridge,token,owner):
   self.assertEqual((bridge,token,owner),(self.bridge,"fixture",fixture.OWNER))
   trace.append("claim")
   if not allow:raise SearchProblem(429,"fixture held")
   try:yield
   finally:trace.append("finish")
  with patch.dict(fixture.ENV,{NCBI_FLAG:'1','OFFICE_HARNESS_ASSISTED_ENABLED':'1',
                              'OFFICE_HARNESS_ROLE_CONTEXT_ENABLED':'1'}),patch(
    'harness_runtime.ncbi_lease',side_effect=lease),patch('ncbi_pmc_oai.fetch_record',return_value=raw) as network,patch(
    'scientific_fulltext.fetch_xml') as ebi:
   def create(p):
    return self.create([{'id':'oa','role':'sofia','kind':'tool','tool':'evidence','parameters':p},
                        {'id':'draft','role':'mia','kind':'model','deps':['oa']}])
   with self.assertRaises(account_ai.Problem):
    create({**params,'approved_destination':'europepmc.org'})
   create(params)
   prepared=self.preview('oa')
   self.assertEqual(prepared['preview']['external_request'],{
    'destination':url_for(PMCID),'action':'evidence','public_value':PMCID,'data_sent':'public_identifier_only'})
   with self.assertRaises(account_ai.Problem) as offline:
    self.api('run_bounded',workflow_id=self.wid,approvals=[{'task_id':'oa','version':prepared['version'],'input_sha256':prepared['input_sha256']}])
   self.assertEqual(offline.exception.status,409)
   with self.assertRaises(account_ai.Problem) as stale:
    self.step('oa',{**prepared,'input_sha256':'0'*64})
   self.assertEqual(stale.exception.status,409)
   self.assertEqual(trace,[]);network.assert_not_called()
   held=self.step('oa',prepared)
   self.assertEqual(held['status'],'retryable_error')
   self.assertEqual(trace,['claim']);network.assert_not_called()
   allow=True;create(params);prepared=self.preview('oa')
   completed=self.step('oa',prepared)['workflow']
   network.assert_called_once_with(PMCID);ebi.assert_not_called()
   self.assertEqual(trace,['claim','claim','finish'])
   receipt=next(node for node in completed['nodes'] if node['task_id']=='oa')['result']['scientific']
   self.assertEqual(receipt['document']['retrieval_url'],url_for(PMCID))
   self.assertEqual(receipt['document']['verification'],'retrieved_not_fact_verified')
   prepared_draft=self.preview('draft')
   draft=prepared_draft['preview']['payload']['task']
   self.assertIn(receipt['document']['document_sha256'],draft)
   self.assertIn(receipt['matches'][0]['text'].splitlines()[0],draft)
   role_preview=self.api('preview',workflow_id=self.wid,task_id='draft',
                         version=prepared_draft['version'],role_context=True)
   prompt=role_preview['preview']['payload']['task']
   projected=json.loads(prompt[prompt.index('{'):])
   hit=receipt['matches'][0]
   self.assertEqual(projected['citation_ids'],sorted([PMCID,hit['evidence_id']]))
   self.assertEqual(projected['inputs'][0]['data']['matches'][0]['text'],hit['text'])
   from harness_profiles import has_unselected_citations
   allowed=frozenset(projected['citation_ids'])
   self.assertFalse(has_unselected_citations('Measured ['+hit['evidence_id']+'].',allowed))
   self.assertTrue(has_unselected_citations('Measured [oa-'+'0'*64+'].',allowed))
   self.assertEqual(self.invocations,[])
   network.assert_called_once_with(PMCID)

 def test_assisted_explicit_ncbi_plan_is_read_only_until_exact_preview_approval(self):
  import account_ai
  from ncbi_pmc_oai import FLAG as NCBI_FLAG, url_for
  with patch.dict(fixture.ENV,{'OFFICE_HARNESS_ASSISTED_ENABLED':'1',NCBI_FLAG:'0'}),patch(
       'ncbi_pmc_oai.fetch_record') as network,patch('scientific_fulltext.fetch_xml') as ebi:
   def advise(value,**options):
    return self.api('assisted_plan',goal='Tìm và đọc tài liệu khoa học',
                    inputs={'public_value':value,**options})
   disabled=advise('pmc-ncbi:'+PMCID)
   self.assertEqual(disabled['nodes'],[])
   self.assertIn('ncbi_evidence_unavailable',disabled['missing'])
   fixture.ENV[NCBI_FLAG]='1'
   for value in ('pmc-ncbi:PMC0','pmc-ncbi:'+PMCID+' more','pmc-ncbi:https://example.org'):
    bad=advise(value)
    self.assertEqual(bad['nodes'],[])
    self.assertIn('invalid_ncbi_identifier',bad['missing'])
   plan=advise('pmc-ncbi:'+PMCID,write_draft=True,export_draft=True)
   self.assertEqual(len(plan['nodes']),1)
   self.assertFalse(plan['execution'])
   self.assertIn('review_ncbi_excerpts_before_draft',plan['missing'])
   self.assertEqual(plan['nodes'][0]['parameters'],{'pmcid':PMCID,'approved_public_value':PMCID,
       'pmc_provider':'ncbi','approved_destination':'pmc.ncbi.nlm.nih.gov'})
   self.create(plan['nodes'])
   preview=self.preview('evidence')
   self.assertEqual(preview['preview']['external_request']['destination'],url_for(PMCID))
   self.assertEqual(preview['preview']['external_request']['public_value'],PMCID)
   with self.assertRaises(account_ai.Problem):
    self.step('evidence',{**preview,'input_sha256':'0'*64})
   network.assert_not_called();ebi.assert_not_called()
   self.assertEqual(self.invocations,[])

 def test_assisted_native_then_ncbi_uses_two_distinct_approvals(self):
  from contextlib import contextmanager
  from ncbi_pmc_oai import FLAG as NCBI_FLAG, url_for, oai_id
  import account_ai
  import hashlib
  import search_gateway
  fixture_env=fixture.Harness.native_env(self)
  fixture_env.update({NCBI_FLAG:'1','OFFICE_HARNESS_ASSISTED_ENABLED':'1'})
  raw=(f'<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><GetRecord><record>'
       f'<header><identifier>{oai_id(PMCID)}</identifier></header><metadata>').encode()+xml().split(
        b"?>",1)[1].replace(b"<article xmlns:",b'<article xmlns="" xmlns:',1)+b"</metadata></record></GetRecord></OAI-PMH>"
  @contextmanager
  def lease(bridge,token,owner):
   self.assertEqual((bridge,token,owner),(self.bridge,"fixture",fixture.OWNER))
   yield
  empty=fixture.Harness.native_packet(self)
  empty['packet']['sources']=[]
  empty['sha256']=hashlib.sha256(search_gateway.encoded(empty['packet'])).hexdigest()
  with patch.dict(fixture.ENV,fixture_env),patch('search_gateway.upstream',return_value=empty) as native,patch(
       'harness_runtime.ncbi_lease',side_effect=lease),patch('ncbi_pmc_oai.fetch_record',return_value=raw) as ncbi:
   def advise(second):
    return self.api('assisted_plan',goal='Tìm tài liệu khoa học',
         inputs={'public_value':'example domain','public_followup':second,'write_draft':True,'export_draft':True})
   followup='pmc-ncbi:'+PMCID
   plan=advise(followup)
   self.assertEqual([n['id'] for n in plan['nodes']],['native_search','ncbi_followup'])
   self.assertEqual(plan['nodes'][1]['deps'],['native_search'])
   self.assertIn('review_ncbi_excerpts_before_draft',plan['missing'])
   bad=advise(followup+' extra')
   self.assertEqual(bad['nodes'],[])
   self.assertIn('invalid_ncbi_identifier',bad['missing'])
   with patch.dict(fixture.ENV,{NCBI_FLAG:'0'}):
    blocked=advise(followup)
    self.assertEqual(blocked['nodes'],[])
    self.assertIn('ncbi_evidence_unavailable',blocked['missing'])
   self.create(plan['nodes'])
   with self.assertRaises(account_ai.Problem):self.preview('ncbi_followup')
   first=self.preview('native_search')
   ncbi.assert_not_called();native.assert_not_called()
   self.assertEqual(self.step('native_search',first)['status'],'completed')
   self.assertEqual(native.call_args.args[3],{'query':'example domain','limit':1})
   observed=self.api('assisted_observe',workflow_id=self.wid)
   self.assertEqual(observed['missing_source_tasks'],['native_search'])
   self.assertEqual(observed['next_action'],'request_approval')
   ncbi.assert_not_called()
   second=self.preview('ncbi_followup')
   self.assertEqual(second['preview']['external_request']['destination'],url_for(PMCID))
   with self.assertRaises(account_ai.Problem):self.step('ncbi_followup',{**second,'input_sha256':first['input_sha256']})
   ncbi.assert_not_called()
   saved=self.step('ncbi_followup',second)['workflow']
   self.assertEqual([n['state'] for n in saved['nodes']],['completed','completed'])
   observed=self.api('assisted_observe',workflow_id=self.wid)
   self.assertEqual(observed['missing_source_tasks'],['native_search'])
   self.assertEqual(observed['next_action'],'finish')
   self.assertEqual(self.api('get',workflow_id=self.wid)['workflow']['nodes'][1]['result'],saved['nodes'][1]['result'])
   self.assertEqual(self.invocations,[])
   native.assert_called_once();ncbi.assert_called_once_with(PMCID)

 def test_legacy_pmc_is_not_an_offline_batch_tool(self):
  import account_ai
  with patch.dict(fixture.ENV,{FLAG:'1','OFFICE_HARNESS_ASSISTED_ENABLED':'1'}),patch('scientific_fulltext.fetch_xml') as network:
   self.create([{'id':'oa','role':'sofia','kind':'tool','tool':'evidence','parameters':{'pmcid':PMCID,'approved_public_value':PMCID}}])
   prepared=self.preview('oa')
   with self.assertRaises(account_ai.Problem) as offline:
    self.api('run_bounded',workflow_id=self.wid,approvals=[{'task_id':'oa','version':prepared['version'],'input_sha256':prepared['input_sha256']}])
   self.assertEqual(offline.exception.status,409)
   network.assert_not_called()

if __name__=='__main__':unittest.main()
