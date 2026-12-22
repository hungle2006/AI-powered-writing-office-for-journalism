"""Shared bounded execution contract; role identity never grants credentials."""
import re,uuid
from office_canonical_json import text as encoded, sha256 as digest
from agent_registry import ROLE_IDS,ROLE_INSTRUCTIONS
from scientific_runtime import EngineProblem,descriptive_variance_requested,validate_knowledge_source_ids
SCHEMA='office.harness.v1'
BACKGROUND_FLAG='OFFICE_HARNESS_BACKGROUND_ENABLED'
BACKGROUND_PROTOCOL='office.harness-background.v1'
STATES=('idle','planning','queued','waiting_approval','retrieving','researching','reading','analyzing','computing','writing','reviewing','waiting_dependency','paused','retryable_error','failed','cancelled','completed')
ACTIVE=('planning','retrieving','researching','reading','analyzing','computing','writing','reviewing')
TOOL_ROLES={
 'native_search':('sofia',),'search':('sofia',),'evidence':('sofia','leo','noah','oliver','kai','mia','eva','hugo'),
 'citation':('oliver','kai','hugo','iris'),'statistics':('leo','noah','hugo'),
 'knowledge':ROLE_IDS,'review':('atlas','kai','eva','emma','luna','hugo','iris'),
 'publication':('luna','iris')}
PARAMS={'native_search':{'query','limit','approved_public_value'},'search':{'query','limit','registry','approved_public_value'},'citation':{'doi','approved_public_value'},'evidence':{'query','pmcid','approved_public_value','section_start','section_count','expected_document_sha256','pmc_provider','approved_destination'},'knowledge':{'query','source_ids'},'statistics':{'method','values','paired_values','x','y','groups','observed','expected','mu','alpha','planned_sample_size','standardized_effect','include_variance'},'review':set(),'publication':{'format'}}
PHASE={'native_search':'researching','search':'researching','citation':'retrieving','evidence':'reading','knowledge':'retrieving','statistics':'computing','review':'reviewing','publication':'writing'}
ROLE_PHASE={'atlas':'planning','sofia':'researching','leo':'analyzing','noah':'analyzing','oliver':'reviewing','kai':'reviewing','mia':'writing','eva':'reviewing','emma':'writing','luna':'writing','hugo':'reviewing','iris':'writing'}
def require(ok,message,status=400):
 if not ok:raise EngineProblem(status,message)
def identifier(value):
 try:require(isinstance(value,str) and str(uuid.UUID(value))==value,'Invalid UUID');return value
 except (ValueError,TypeError,AttributeError):raise EngineProblem(400,'Invalid UUID') from None
def task_identifier(value):
 return isinstance(value,str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,40}',value) is not None

def fingerprint_valid(value):
 return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{64}',value) is not None

def approval_batch(batch,limit,message):
 require(isinstance(batch,list) and 1<=len(batch)<=limit,message)
 require(all(isinstance(row,dict) and set(row)=={'task_id','version','input_sha256'}
             and task_identifier(row['task_id']) and type(row['version']) is int and row['version']>0
             and fingerprint_valid(row['input_sha256']) for row in batch),'Invalid approval batch')
 require(len({row['task_id'] for row in batch})==len(batch),'Duplicate approval')

def public_tools():
 out=[]
 for name,roles in TOOL_ROLES.items():
  properties={k:{'type':'array' if k in ('values','paired_values','x','y','groups','observed','expected') else 'integer' if k in ('limit','section_start','section_count','planned_sample_size') else 'number' if k in ('mu','alpha','standardized_effect') else 'string'} for k in sorted(PARAMS[name])}
  required={'native_search':['query','approved_public_value'],'search':['query','approved_public_value'],'citation':['doi','approved_public_value'],'knowledge':['query'],'statistics':['values']}.get(name,[])
  out.append({'tool_id':name,'version':'1','description':'Approved public index snapshots through the existing Native Search gateway; not whole-web or fact verification' if name=='native_search' else 'Existing bounded scientific '+name+' operation; results require review','input_schema':{'type':'object','properties':properties,'additionalProperties':False,'required':required if name!='statistics' else []},'output_schema':{'type':'object','required':['schema','operation','llm_calls','ai_tokens']},'roles':list(roles),'max_input_bytes':20000,'max_output_bytes':64000,'timeout_seconds':12 if name in ('search','citation') else 30 if name=='evidence' else 20,'estimated_ai_tokens':0,'estimated_cost':'no LLM; existing infrastructure usage, not a billing guarantee','confirmation':'exact_preview_and_public_value_for_network','availability':'owner_scoped_native_gateway' if name=='native_search' else 'scientific_runtime','error_policy':'hold; never replay ambiguous network requests'})
  if name=='knowledge':
   properties['source_ids']={'type':'array','minItems':1,'maxItems':12,'uniqueItems':True,
                             'items':{'type':'string','pattern':r'^S(?:[1-9]|1[0-2])$'}}
  if name=='statistics':
   properties['include_variance']={'type':'boolean','description':'Include sample variance (n−1 denominator); descriptive method only.'}
  if name=='evidence':
   properties['pmc_provider']['const']='ncbi'
   properties['approved_destination']['const']='pmc.ncbi.nlm.nih.gov'
   out[-1]['input_schema']['oneOf']=[
    {'required':['query'],'maxProperties':1},
    {'required':['pmcid','approved_public_value'],
     'not':{'anyOf':[{'required':[k]} for k in ('query','pmc_provider','approved_destination')]}},
    {'required':['pmcid','approved_public_value','pmc_provider','approved_destination'],'not':{'required':['query']}},
   ]

 return out
def parameters(role,tool,data):
 require(tool in TOOL_ROLES and role in TOOL_ROLES[tool],'Agent is not allowed to call this tool',403)
 require(isinstance(data,dict) and set(data)<=PARAMS[tool] and len(encoded(data).encode())<=20000,'Invalid tool parameters')
 if tool=='knowledge' and 'source_ids' in data:
  validate_knowledge_source_ids(data['source_ids'])
 if tool=='statistics':
  descriptive_variance_requested(data)
  if data.get('method')=='normal_z_power_one_sample':
   from scientific_stats import normal_z_power_inputs
   normal_z_power_inputs(data)
 if tool=='evidence' and 'pmc_provider' in data:
  from ncbi_pmc_oai import section_selection
  section_selection(data)
 elif tool=='evidence' and 'pmcid' in data:
  from scientific_fulltext import selection
  selection(data)
 elif tool=='evidence':require(set(data)=={'query'} and isinstance(data['query'],str) and 1<=len(data['query'].strip())<=180,'Choose a saved-source query or an exact approved PMCID')
 if tool in ('search','citation','native_search'):
  key='doi' if tool=='citation' else 'query';value=data.get(key)
  require(isinstance(value,str) and value.strip() and data.get('approved_public_value')==value.strip(),'Approve exact public query or DOI')
 if tool=='native_search':
  query=data.get('query');require(isinstance(query,str) and 1<=len(query.strip())<=180 and not any(ord(c)<32 or ord(c)==127 for c in query),'Invalid public native query')
  require(type(data.get('limit',1)) is int and 1<=data.get('limit',1)<=3,'Native Search limit must be 1..3')
 if tool=='publication':require(data.get('format','markdown') in ('markdown','docx','pdf','latex','html'),'Unsupported publication format')
 return data

def plan(nodes,wid,owner):
 require(isinstance(nodes,list) and 1<=len(nodes)<=24,'Plan needs 1..24 tasks')
 out=[];ids=set()
 for n in nodes:
  require(isinstance(n,dict) and set(n)<={'id','role','kind','tool','parameters','instruction','deps','memory_ids','priority'},'Unknown task fields')
  key=n.get('id');require(task_identifier(key) and key not in ids,'Invalid or duplicate task ID');ids.add(key)
  role=n.get('role');kind=n.get('kind');deps=n.get('deps',[])
  require(role in ROLE_IDS and kind in ('tool','model'),'Invalid Agent or execution kind')
  require(isinstance(deps,list) and all(isinstance(x,str) for x in deps) and len(deps)==len(set(deps)),'Invalid dependencies')
  instruction=n.get('instruction','');require(isinstance(instruction,str) and len(instruction)<=2000,'Instruction limit')
  memory=n.get('memory_ids',[]);require(isinstance(memory,list) and len(memory)<=8,'Memory reference limit');[identifier(x) for x in memory]
  priority=n.get('priority',0);require(type(priority) is int and 0<=priority<=9,'Priority must be 0..9')
  tool=n.get('tool');data=n.get('parameters',{})
  if kind=='tool':parameters(role,tool,data)
  else:require(tool is None and data=={},'Model task cannot grant a tool call')
  out.append({'id':key,'request_id':str(uuid.uuid5(uuid.UUID(wid),owner+':'+key)),'role':role,'kind':kind,'tool':tool,'parameters':data,'instruction':instruction,'deps':deps,'memory_ids':memory,'priority':priority})
 require(all(set(n['deps'])<=ids and n['id'] not in n['deps'] for n in out),'Unknown/self dependency')
 done=set()
 while len(done)<len(out):
  ready={n['id'] for n in out if set(n['deps'])<=done}-done
  require(bool(ready),'Cyclic task graph');done|=ready
 require(len(encoded(out).encode())<=16000,'Plan exceeds durable workflow budget')
 return out
