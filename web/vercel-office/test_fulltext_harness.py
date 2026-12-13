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

if __name__=='__main__':unittest.main()
