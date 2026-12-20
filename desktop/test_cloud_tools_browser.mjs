import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { resolve, extname, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium, webkit } from 'playwright-core';

const root = fileURLToPath(new URL('../web/vercel-office/public/', import.meta.url));
const mime = { '.html':'text/html', '.css':'text/css', '.mjs':'text/javascript', '.woff2':'font/woff2' };
const owner = '11111111-1111-1111-1111-111111111111';
const query = 'tuổi thọ Việt Nam 2024';
const evidence = 'Đoạn nguồn mẫu dùng riêng cho kiểm thử giao diện.';
const ncbiExcerpt='Đoạn trích NCBI kiểm thử';
const ncbiReceipt={title:'Bài nghiên cứu giáo dục mẫu',url:'https://pmc.ncbi.nlm.nih.gov/articles/PMC9992853/',excerpt:ncbiExcerpt,
 method:'ncbi_pmc_oai_getrecord',verification:'retrieved_not_fact_verified',
 retrieval_url:'https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?verb=GetRecord&identifier=oai%3Apubmedcentral.nih.gov%3A9992853&metadataPrefix=pmc',
 license_url:'https://creativecommons.org/licenses/by/4.0/',offset:0,end:Array.from(ncbiExcerpt).length,
 raw_sha256:'a'.repeat(64),document_sha256:'b'.repeat(64),excerpt_sha256:createHash('sha256').update(ncbiExcerpt).digest('hex')};
const citationReceipt={schema:'office.scientific.v1',operation:'citation',project_revision:2,
 registry:'crossref',records:[{title:'Bài thử Crossref',doi:'10.1234/fixture',verification:'registry_metadata_only'}],
 editorial_updates:{limited:false,notices:[
  {direction:'updated_by',type:'retraction',doi:'10.1234/notice',source:'retraction-watch'},
  {direction:'update_to',type:'correction',doi:'10.1234/other',source:'publisher'},
 ]},llm_calls:0,ai_tokens:0,network_used:true};
const publicationText='Tiếng Việt [S1]\r\n\tBản nháp cần duyệt.\n';
const publicationReceipt={schema:'office.scientific.v1',operation:'publication',project_revision:2,
 ai_tokens:0,llm_calls:0,network_used:false,format:'markdown',filename:'manuscript-draft.md',
 content:publicationText,sha256:createHash('sha256').update(publicationText).digest('hex')};
const independentGroups=[[1,2,3,4,5],[6,7,8,9,10],[11,12,13,14,15]];
const scientificRanks={schema:'office.scientific.v1',operation:'statistics',project_revision:2,
 ai_tokens:0,llm_calls:0,network_used:false,method:'kruskal_wallis_chi_square_approx',
 h_statistic:12.5,df:2,p_value:0.0019304541362277095};
const varianceGroups=[[0,1,2],[0,2,4],[0,4,8]];
const scientificVariance={schema:'office.scientific.v1',operation:'statistics',project_revision:2,
 ai_tokens:0,llm_calls:0,network_used:false,method:'levene_median_brown_forsythe',
 f:4/3,df_between:2,df_within:6,p_value:(9/13)**3};
const scientificDescriptive={schema:'office.scientific.v1',operation:'statistics',project_revision:2,
 ai_tokens:0,llm_calls:0,network_used:false,n:3,mean:7/3,median:2,sample_sd:Math.sqrt(7/3),sample_variance:7/3,min:1,max:4};
const scientificPower={schema:'office.scientific.v1',operation:'statistics',project_revision:2,
 ai_tokens:0,llm_calls:0,network_used:false,method:'normal_z_power_one_sample_two_sided',
 planned_sample_size:25,standardized_effect:0.5,alpha:0.05,power_estimate:0.7054180011138002};
const scientificEvidence={
  schema:'office.scientific.v1',operation:'evidence',project_revision:2,ai_tokens:0,
  document:{...ncbiReceipt,pmcid:'PMC9992853',authors:['Fixture Author'],first_block:1,last_block:1,total_blocks:1,next_block:null},
  matches:[{source_id:'PMC9992853',source_sha256:ncbiReceipt.document_sha256,start:0,end:ncbiReceipt.end,text:ncbiExcerpt}]
};
const savedRecord={operation:'evidence',project_revision:1,created_at:'2026-12-15T00:00:00Z',record_id:'fixture-saved-oa',
 result:{...scientificEvidence,project_revision:1,document:{...scientificEvidence.document,title:'Bài đã lưu <em>fixture</em>'}}};
const fixtureProject={id:'77777777-7777-4777-8777-777777777777',revision:2,topic:'Dự án khoa học kiểm thử',kind:'article',status:'draft',draft:'',sources:[],scientific_records:[savedRecord]};


const server = createServer(async (req, res) => {
  try {
    const name = resolve(root, '.' + new URL(req.url, 'http://localhost').pathname);
    if (!name.startsWith(resolve(root) + sep)) throw Error('Invalid path');
    const bytes = await readFile(name);
    res.writeHead(200, { 'Content-Type':mime[extname(name)] || 'application/octet-stream' });
    res.end(bytes);
  } catch {
    res.writeHead(404);
    res.end();
  }
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const origin = 'http://127.0.0.1:' + server.address().port;
let browser;
try {
  browser = process.env.OFFICE_CHROMIUM_PATH
    ? await chromium.launch({executablePath:process.env.OFFICE_CHROMIUM_PATH,args:['--no-sandbox']})
    : await webkit.launch();
  for (const viewport of [{width:320,height:568},{width:390,height:844},{width:844,height:390},{width:1440,height:900}]) {
    const page = await browser.newPage({viewport});
    const calls = [], errors = [];
    let signedIn = false, configured = true, githubReady = true, tamperedPublication = true, searchStatusError = null, loseSaveResponse = false, refreshFailure = null, savedVersion = null;
    page.on('pageerror', error => errors.push(error.message));
    await page.route(origin + '/api/cloud?google=start', route =>
      route.fulfill({contentType:'text/html',body:'<!doctype html><title>OAuth start fixture</title>'})
    );
    await page.route(origin + '/api/github-login?start=1', route =>
      route.fulfill({contentType:'text/html',body:'<!doctype html><title>GitHub start fixture</title>'})
    );
    await page.route(origin + '/api/cloud', async route => {
      const body = route.request().postDataJSON();
      calls.push(body);
      const action = body.action;
      let response;
      if (action === 'status') response = {configured,googleLoginEnabled:configured,githubLoginEnabled:githubReady,scientificNcbiFulltextEnabled:signedIn,user:signedIn ? {id:owner,email:'fixture@example.invalid'} : null,...(signedIn?{githubRepository:{default_repository:'hungle2006/office-fixture',install_url:null}}:{})};
      else if (action === 'github_repository_read') {
        assert.equal(body.repository,'hungle2006/office-fixture');
        response={repository:body.repository,path:body.path,branch:'main',access:'public_read_only',...(body.path?{kind:'file',text:'# Fixture\n<img src=invalid>'}:{kind:'directory',items:[{name:'README.md',path:'README.md',kind:'file'}]})};
      }
      else if (action === 'list'&&savedVersion&&refreshFailure==='list') return route.fulfill({status:503,json:{error:'Fixture: list unavailable'}});
      else if (action === 'list') response = {projects:[savedVersion||fixtureProject]};
      else if (action === 'get') response = {project:savedVersion||fixtureProject};
      else if (action === 'history'&&savedVersion&&refreshFailure==='history') return route.abort('internetdisconnected');
      else if (action === 'history') response = {revisions:savedVersion?[{revision:savedVersion.revision,created_at:'2026-12-20T00:00:00Z'}]:[]};
      else if (action === 'save'&&loseSaveResponse) return route.abort('internetdisconnected');
      else if (action === 'save') {
        savedVersion={...fixtureProject,...body.project,revision:body.revision+1};
        response={project:savedVersion};
      }
      else if (action==='scientific_run'&&body.operation==='citation') response=citationReceipt;
      else if (action==='scientific_run'&&body.operation==='publication') {
        assert.equal(body.parameters.format,'markdown');
        response=tamperedPublication?{...publicationReceipt,content:publicationText+'changed'}:publicationReceipt;
      }
      else if (action === 'scientific_run') response = body.operation==='statistics'?(body.parameters.method==='descriptive'?scientificDescriptive:body.parameters.method==='normal_z_power_one_sample'?scientificPower:body.parameters.method==='levene_median'?scientificVariance:scientificRanks):scientificEvidence;
      else if (action === 'search_status') response = {enabled:true,pages:1};
      else if (action === 'search_live_status' && searchStatusError === 'offline') return route.abort('internetdisconnected');
      else if (action === 'search_live_status' && searchStatusError) return route.fulfill({status:searchStatusError,json:{error:'Fixture: phản hồi Cloud lỗi'}});
      else if (action === 'search_live_status') response = {enabled:true,storage:'none',ncbi_pmc_read:true,providers:['crossref','europepmc','wikipedia']};
      else if (action === 'search_live') response = {schema:'office.live-discovery.v1',query:body.query,storage:'none',providers:[{provider:'wikipedia',status:'ok'}],results:[{title:'Ứng viên kiểm thử',url:'https://vi.wikipedia.org/?curid=123',providers:['wikipedia'],read_target:'wiki:123'},{title:'Bài nghiên cứu giáo dục mẫu',url:'https://europepmc.org/articles/PMC9992853',providers:['europepmc'],read_target:'pmc:PMC9992853'}]};
      else if (action === 'search_live_read' && body.target === 'pmc-ncbi:PMC9992853') response = {schema:'office.live-read.v1',target:body.target,storage:'none',receipt:ncbiReceipt};
      else if (action === 'search_live_read') response = {schema:'office.live-read.v1',target:body.target,storage:'none',receipt:{title:'Nguồn trực tuyến',url:'https://vi.wikipedia.org/?curid=123',excerpt:'Đoạn đọc trực tuyến kiểm thử',verification:'retrieved_not_fact_verified'}};
      else if (action === 'search_research') response = {packet:{schema:'office.web-evidence.v1',query:body.query,sources:[{
        evidence_id:'web-test-0',title:'Nguồn kiểm thử',url:'https://example.org/' + 'long'.repeat(100),excerpt:evidence,
      }]}};
      else if (action === 'logout') { signedIn = false; response = {}; }
      else throw Error('Unexpected fixture action: ' + action);
      await route.fulfill({json:response});
    });

    await page.goto(origin + '/cloud.html');
    await page.locator('#cloud-status').filter({hasText:'Đăng nhập'}).waitFor();
    assert.equal(await page.locator('#native-search-panel').isVisible(),false);
    const login = page.getByRole('link',{name:'Tiếp tục với Google'});
    const guestGithub = page.locator('#github-login');
    const ownerOptions = page.locator('#cloud-session-sign-ins');
    async function assertProviderPair(pair) {
      const buttons=await pair.locator('a:visible').evaluateAll(links=>links.map(link=>{
        const box=link.getBoundingClientRect(), label=link.querySelector('.cloud-sign-in-label');
        const logo=link.querySelector('.cloud-sign-in-icon svg');
        return {x:box.x,y:box.y,width:box.width,height:box.height,hasIcon:!!logo?.querySelector('path'),
          iconWidth:logo?.getBoundingClientRect().width,iconHidden:logo?.getAttribute('aria-hidden'),
          labelFits:!!label&&label.getBoundingClientRect().height<=parseFloat(getComputedStyle(label).lineHeight)+1,
          sharedStyle:link.classList.contains('cloud-sign-in-button'),label:label?.textContent};
      }));
      assert.deepEqual(buttons.map(b=>b.label),['Google','GitHub']);
      const [g,h]=buttons;
      assert.ok(g.hasIcon&&h.hasIcon&&g.iconHidden==='true'&&h.iconHidden==='true'&&g.iconWidth===h.iconWidth);
      assert.ok(g.labelFits&&h.labelFits&&Math.abs(g.height-h.height)<1&&Math.abs(g.width-h.width)<1);
      assert.ok(Math.abs(g.y-h.y)<1&&g.x+g.width<=h.x&&g.sharedStyle&&h.sharedStyle,JSON.stringify(buttons));
    }
    const harness = page.locator('.cloud-entry-harness');
    const back = page.getByRole('link',{name:'Quay lại văn phòng 3D'});
    const auth = page.locator('#auth');
    assert.equal(await page.locator('.cloud-entry-story').isVisible(),viewport.width>700);
    assert.match(await auth.evaluate(el=>getComputedStyle(el).backgroundImage),/rgb\(26, 39, 64\)/);
    if (viewport.width>=1440) assert.ok((await auth.boundingBox()).width>=840,'Desktop login card collapsed');
    assert.equal(await page.locator('#google-config-note').isVisible(),false);
    assert.equal(await login.getAttribute('href'),'/api/cloud?google=start');
    assert.equal(await harness.getAttribute('href'),'./harness.html');
    assert.equal(await guestGithub.getAttribute('href'),'/api/github-login?start=1');
    assert.equal(await ownerOptions.isVisible(),false);
    await assertProviderPair(page.locator('.cloud-entry-sign-ins'));
    for (const control of [login,guestGithub,harness,back]) {
      await control.scrollIntoViewIfNeeded();
      assert.ok(await control.evaluate(el => {
        const r = el.getBoundingClientRect(), card=el.closest('#auth').getBoundingClientRect();
        return r.height>=44 && r.top>=0 && r.bottom<=innerHeight+1 && r.left>=card.left && r.right<=card.right+1;
      }),'Cloud entry control clipped or below minimum target size');
    }
    assert.ok(await auth.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'Cloud entry horizontal overflow');
    if(process.env.CLOUD_SHOTS){
      await auth.evaluate(el=>{el.closest('.cloud-shell').scrollTop=0});
      await page.screenshot({path:process.env.CLOUD_SHOTS+'/login-'+viewport.width+'.png'});
    }
    await login.focus();
    await page.keyboard.press('Tab');
    assert.ok(await guestGithub.evaluate(el=>el===document.activeElement && getComputedStyle(el).outlineStyle==='solid'));
    await page.keyboard.press('Tab');
    assert.ok(await harness.evaluate(el=>el===document.activeElement && getComputedStyle(el).outlineStyle==='solid'));
    await page.keyboard.press('Enter');
    await page.waitForURL(origin+'/harness.html');
    await page.goto(origin+'/cloud.html?auth_error=denied');
    await page.locator('#cloud-status').filter({hasText:'không được phép truy cập'}).waitFor();
    await login.click();
    await page.waitForURL(origin+'/api/cloud?google=start');
    await page.goto(origin+'/cloud.html');
    await guestGithub.click();
    await page.waitForURL(origin+'/api/github-login?start=1');
    configured = false;
    await page.goto(origin+'/cloud.html');
    await page.locator('#google-config-note').waitFor();
    assert.equal(await page.locator('#google-login').getAttribute('href'),null);
    assert.equal(await page.locator('#google-login').getAttribute('aria-disabled'),'true');
    configured = true;
    signedIn = true;
    await page.reload();
    await page.locator('#cloud-status').filter({hasText:/Đã kết nối/}).waitFor();
    assert.equal(await auth.isVisible(),false);
    const sessionGoogle = ownerOptions.getByRole('link',{name:'Tiếp tục với Google'});
    const sessionGithub = ownerOptions.getByRole('link',{name:'Tiếp tục với GitHub'});
    assert.equal(await sessionGoogle.getAttribute('href'),'/api/cloud?google=start');
    assert.equal(await sessionGithub.getAttribute('href'),'/api/github-login?start=1');
    await sessionGoogle.scrollIntoViewIfNeeded();
    await assertProviderPair(ownerOptions.locator('.cloud-sign-in-pair'));
    const [g,h] = await Promise.all([sessionGoogle.boundingBox(),sessionGithub.boundingBox()]);
    assert.ok(g&&h&&g.height>=44&&h.height>=44&&Math.abs(g.y-h.y)<2&&g.x+g.width<=h.x+1,
      'Both account actions must be reachable and side by side even at 320 px');
    assert.ok(await ownerOptions.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
    assert.equal(calls.filter(x=>x.action==='logout').length,0,'Provider options must preserve the current session when rendered');
    const githubCount=calls.length;
    await page.locator('#github-repository-panel > summary').click();
    assert.equal(await page.locator('#github-install').isVisible(),false);
    assert.equal(calls.length,githubCount,'No automatic GitHub read on opening controls');
    await page.locator('#github-repository-open').click();
    await page.getByRole('button',{name:'README.md',exact:true}).click();
    await page.locator('#github-file-view').waitFor();
    assert.equal(await page.locator('#github-file-view').textContent(),'# Fixture\n<img src=invalid>');
    assert.equal(await page.locator('#github-file-view img').count(),0,'Render repository text, never HTML');
    assert.match(await page.locator('#github-repository-status').textContent(),/kho công khai/);
    assert.deepEqual(calls.slice(githubCount).map(x=>[x.action,x.path]),[['github_repository_read',''],['github_repository_read','README.md']]);
    await page.locator('#github-repository-panel > summary').click();
    const cloudPolish=await page.evaluate(()=>{
      const css=s=>getComputedStyle(document.querySelector(s)),library=css('.cloud-library');
      return {kickers:document.querySelectorAll('.workspace-heading .eyebrow,.library-heading .eyebrow,.empty-inner .eyebrow').length,
        top:library.borderTopWidth,left:library.borderLeftWidth,create:css('#create').boxShadow,
        emptyCreate:css('#empty-create').boxShadow,emptyBackground:css('#cloud-empty').backgroundImage,
        graphify:parseFloat(css('.cloud-graphify-copy small').fontSize)};
    });
    assert.equal(cloudPolish.kickers,0);
    assert.equal(await page.locator('#cloud-empty .empty-icon').count(),0,'no decorative tile above the empty-state heading');
    await page.locator('#empty-title').filter({hasText:'Chọn một bản thảo'}).waitFor();
    assert.equal(cloudPolish.top,cloudPolish.left);
    assert.equal(cloudPolish.create,'none');assert.equal(cloudPolish.emptyCreate,'none');
    assert.doesNotMatch(cloudPolish.emptyBackground,/radial-gradient/);
    assert.ok(cloudPolish.graphify>=12);
    const summary = page.locator('#native-search-panel > summary');
    const check = page.locator('#native-search-check');
    const run = page.locator('#native-search-run');
    const search = page.getByRole('searchbox',{name:'Từ khóa công khai'});
    const layout = await page.evaluate(() => {
      const bounds = selector => document.querySelector(selector).getBoundingClientRect();
      const panel = bounds('#native-search-panel'), download = bounds('#cloud-downloads');
      return { sideBySide:download.left >= panel.right, summaryHeight:bounds('.native-search-summary').height };
    });
    assert.equal(layout.sideBySide, viewport.width >= 981);
    assert.ok(layout.summaryHeight >= 44);
    assert.equal(await check.isVisible(),false);
    await summary.focus();
    await summary.press('Enter');
    await check.waitFor();
    assert.equal(calls.filter(x=>x.action.startsWith('search_')).length,0);
    const separation = await page.evaluate(() =>
      document.querySelector('.native-search-body').getBoundingClientRect().top -
      document.querySelector('.native-search-summary').getBoundingClientRect().bottom
    );
    assert.ok(separation >= 0,'Search content overlaps the summary');
    await check.click();
    await search.waitFor();
    await search.fill(query);
    await page.locator('#native-search-consent').check();
    await run.click();
    await page.locator('#native-search-result').filter({hasText:'wiki:123'}).waitFor();
    assert.deepEqual(calls.filter(x=>x.action==='search_live'),[{action:'search_live',expected_owner:owner,consent:true,query,limit:3,providers:['crossref','europepmc','wikipedia']}]);
    await page.locator('#native-search-read-target').fill('wiki:123');
    await page.locator('#native-search-read-consent').check();
    await page.locator('#native-search-read-run').click();
    await page.locator('#native-search-result').filter({hasText:'Đoạn đọc trực tuyến kiểm thử'}).filter({hasText:'Đoạn giới thiệu Wikipedia'}).waitFor();
    assert.deepEqual(calls.filter(x=>x.action==='search_live_read'),[{action:'search_live_read',expected_owner:owner,consent:true,target:'wiki:123'}]);
    const ncbi=page.getByLabel('Chọn bài để đọc qua NCBI');
    await ncbi.selectOption({label:'Bài nghiên cứu giáo dục mẫu'});
    assert.equal(await page.locator('#native-search-read-target').inputValue(),'pmc-ncbi:PMC9992853');
    assert.equal(await page.locator('#native-search-read-consent').isChecked(),false);
    assert.equal(await page.getByRole('button',{name:'Đọc qua NCBI'}).isEnabled(),false);
    assert.equal(calls.filter(x=>x.action==='search_live_read').length,1);
    await page.locator('#native-search-read-consent').check();
    await page.getByRole('button',{name:'Đọc qua NCBI'}).click();
    await page.locator('#native-search-result').filter({hasText:ncbiExcerpt}).filter({hasText:'Giấy phép: CC BY 4.0'}).waitFor();
    assert.deepEqual(calls.filter(x=>x.action==='search_live_read').at(-1),{
      action:'search_live_read',expected_owner:owner,consent:true,target:'pmc-ncbi:PMC9992853',
    });
    await page.locator('#native-search-mode').selectOption('index');
    await check.click();
    await search.waitFor();
    assert.ok(await search.evaluate(el=>parseFloat(getComputedStyle(el).fontSize)>=16),'Avoid iOS zoom');
    await search.fill(query);
    assert.equal(await run.isEnabled(),false);
    await page.locator('#native-search-consent').check();
    await run.click();
    const result = page.locator('#native-search-result');
    await result.filter({hasText:evidence}).waitFor();
    assert.equal(await run.isEnabled(),false);
    assert.deepEqual(calls.filter(x=>x.action==='search_research'),[
      {action:'search_research',expected_owner:owner,consent:true,query,limit:3},
    ]);
    assert.ok(await page.locator('.cloud-shell').evaluate(el=>el.scrollWidth <= el.clientWidth+1),'Cloud shelf overflow');
    assert.ok(await result.evaluate(el=>el.scrollWidth <= el.clientWidth+1),'Excerpt overflow');
    if(process.env.CLOUD_SHOTS)await page.screenshot({path:process.env.CLOUD_SHOTS+'/cloud-'+viewport.width+'.png'});
    await summary.focus();
    await summary.press('Enter');
    assert.equal(await result.isVisible(),false);
    await page.getByRole('button',{name:/Dự án khoa học kiểm thử/}).click();
    await page.locator('#scientific-panel > summary').click();
    await page.locator('[data-science-tool="statistics"]').click();
    await page.locator('#scientific-method').selectOption('kruskal_wallis');
    await page.locator('#scientific-groups').fill(JSON.stringify(independentGroups));
    assert.equal(await page.locator('#scientific-public').isChecked(),false);
    await page.locator('#scientific-run').click();
    await page.locator('#scientific-status').filter({hasText:'0 token AI'}).waitFor();
    assert.deepEqual(calls.filter(x=>x.action==='scientific_run'&&x.operation==='statistics'),[{
      action:'scientific_run',id:fixtureProject.id,revision:2,operation:'statistics',retain:false,
      parameters:{method:'kruskal_wallis',groups:independentGroups}}]);
    await page.locator('#scientific-method').selectOption('descriptive');
    await page.locator('#scientific-values').fill('[1,2,4]');
    await page.locator('#scientific-run').click();
    const descriptive=page.locator('#scientific-summary').filter({hasText:'Phương sai mẫu: 2.3333333333333335'});
    await descriptive.waitFor();
    assert.match(await descriptive.innerText(),/n − 1/);
    assert.deepEqual(calls.filter(x=>x.action==='scientific_run'&&x.operation==='statistics').at(-1),{
      action:'scientific_run',id:fixtureProject.id,revision:2,operation:'statistics',retain:false,
      parameters:{method:'descriptive',include_variance:true,values:[1,2,4]}});
    await page.locator('#scientific-method').selectOption('levene_median');
    await page.locator('#scientific-groups').fill(JSON.stringify(varianceGroups));
    await page.locator('#scientific-run').click();
    await page.locator('#scientific-result').filter({hasText:'levene_median_brown_forsythe'}).waitFor({state:'attached'});
    assert.deepEqual(calls.filter(x=>x.action==='scientific_run'&&x.operation==='statistics').at(-1),{
      action:'scientific_run',id:fixtureProject.id,revision:2,operation:'statistics',retain:false,
      parameters:{method:'levene_median',groups:varianceGroups}});
    await page.locator('#scientific-method').selectOption('normal_z_power_one_sample');
    assert.equal(await page.locator('#scientific-power-fields').isVisible(),true);
    assert.equal(await page.locator('#scientific-values').isVisible(),false);
    await page.locator('#scientific-planned-n').fill('25');
    await page.locator('#scientific-planned-effect').fill('0.5');
    await page.locator('#scientific-run').click();
    await page.locator('#scientific-summary').filter({hasText:'Power dự kiến:'}).waitFor();
    assert.match(await page.locator('#scientific-summary').innerText(),/70,5418%/);
    assert.deepEqual(calls.filter(x=>x.action==='scientific_run'&&x.operation==='statistics').at(-1),{
      action:'scientific_run',id:fixtureProject.id,revision:2,operation:'statistics',retain:false,
      parameters:{method:'normal_z_power_one_sample',planned_sample_size:25,standardized_effect:0.5,alpha:0.05}});
    await page.locator('[data-science-tool="citation"]').click();
    await page.locator('#scientific-query').fill('10.1234/fixture');
    assert.equal(await page.locator('#scientific-run').isEnabled(),false);
    await page.locator('#scientific-public').check();
    await page.locator('#scientific-run').click();
    const notices=page.locator('#scientific-summary').filter({hasText:'Bài thử Crossref'});
    await notices.waitFor();
    assert.match(await notices.innerText(),/Ghi nhận trên tài liệu này: Thu hồi.*Retraction Watch/);
    assert.match(await notices.innerText(),/Thông báo về tài liệu khác: Đính chính/);
    assert.match(await notices.innerText(),/Không xác nhận tình trạng hiện tại/i);
    assert.deepEqual(calls.filter(x=>x.action==='scientific_run'&&x.operation==='citation'),[{
      action:'scientific_run',id:fixtureProject.id,revision:2,operation:'citation',retain:false,
      parameters:{doi:'10.1234/fixture',approved_public_value:'10.1234/fixture'}}]);
    await page.locator('[data-science-tool="publication"]').click();
    await page.locator('#scientific-format').selectOption('markdown');
    const dl=page.locator('#scientific-download');
    let downloads=0;page.on('download',()=>downloads++);
    await page.locator('#scientific-run').click();
    await dl.click();
    await page.locator('#cloud-status').filter({hasText:'Tệp không khớp mã kiểm tra'}).waitFor();
    assert.equal(downloads,0);
    tamperedPublication=false;
    await page.locator('#scientific-run').click();
    const [file]=await Promise.all([page.waitForEvent('download'),dl.click()]);
    assert.equal(file.suggestedFilename(),publicationReceipt.filename);
    assert.deepEqual(await readFile(await file.path()),Buffer.from(publicationText));
    assert.equal(downloads,1);
    await page.locator('[data-science-tool="evidence"]').click();
    assert.equal(await page.locator('#scientific-power-fields').isVisible(),false);
    await page.locator('#scientific-evidence-mode').selectOption('ncbi');
    const scientificQuery=page.locator('#scientific-query'),scientificRun=page.locator('#scientific-run');
    await scientificQuery.fill('PMC9992853');
    assert.equal(await scientificRun.isEnabled(),false);
    assert.match(await page.locator('#scientific-approve-label').textContent(),/pmc.ncbi.nlm.nih.gov/);
    await page.locator('#scientific-public').check();
    await scientificRun.click();
    await page.locator('#scientific-status').filter({hasText:'Đã đọc đoạn 1'}).waitFor();
    assert.deepEqual(calls.filter(x=>x.action==='scientific_run'&&x.operation==='evidence'),[{action:'scientific_run',id:fixtureProject.id,
      revision:2,operation:'evidence',retain:false,expected_owner:owner,parameters:{pmcid:'PMC9992853',
      approved_public_value:'PMC9992853',section_start:1,section_count:1,pmc_provider:'ncbi',approved_destination:'pmc.ncbi.nlm.nih.gov'}}]);
    assert.equal(await page.locator('#scientific-public').isChecked(),false);
    const receipt=page.locator('#scientific-summary'),technical=page.locator('#scientific-technical');
    await receipt.getByRole('heading',{name:scientificEvidence.document.title}).waitFor();
    assert.equal(await receipt.locator('blockquote').textContent(),ncbiExcerpt);
    assert.match(await receipt.textContent(),/PMC9992853.*CC BY 4.0.*1–1 \/ 1 đoạn.*Vị trí ký tự 0–/s);
    assert.equal(await receipt.getByRole('link',{name:/Mở bài gốc/}).getAttribute('href'),ncbiReceipt.url);
    assert.equal(await technical.evaluate(el=>el.open),false);
    assert.equal(await page.locator('#scientific-result').isVisible(),false);
    assert.ok(await receipt.evaluate(el=>el.scrollWidth<=el.clientWidth+1),'Scientific receipt overflows');
    assert.equal(await receipt.evaluate(el=>getComputedStyle(el).backgroundColor),'rgb(23, 36, 59)');
    assert.ok(await page.locator('#scientific-oa-add').evaluate(el=>el.closest('.science-output')!==null));
    if(process.env.CLOUD_SHOTS)await receipt.screenshot({path:process.env.CLOUD_SHOTS+'/scientific-'+viewport.width+'.png'});
    await technical.locator('summary').click();
    assert.deepEqual(JSON.parse(await page.locator('#scientific-result').textContent()),scientificEvidence);
    const beforeReopen=calls.length;
    await page.locator('.science-records > summary').click();
    await page.locator('#scientific-record-list').selectOption(savedRecord.record_id);
    await page.locator('#scientific-record-open').click();
    await receipt.getByRole('heading',{name:savedRecord.result.document.title}).waitFor();
    assert.match(await receipt.textContent(),/Kết quả đã lưu/);
    assert.equal(await receipt.locator('em').count(),0);
    assert.equal(await receipt.locator('blockquote').textContent(),ncbiExcerpt);
    assert.equal(await technical.evaluate(el=>el.open),false);
    assert.match(await page.locator('#scientific-status').textContent(),/phiên bản 1/);
    await technical.locator('summary').click();
    assert.deepEqual(JSON.parse(await page.locator('#scientific-result').textContent()),savedRecord);
    assert.equal(calls.length,beforeReopen,'Reopening issued a request');

    await page.locator('#scientific-oa-add').click();
    await page.locator('#scientific-status').filter({hasText:'Đã thêm 1 đoạn OA vào nguồn nháp'}).waitFor();
    assert.equal(calls.filter(x=>x.action==='save').length,0);
    assert.match(JSON.parse(await page.locator('#sources').inputValue())[0].text,/Đoạn trích NCBI kiểm thử/);
    // Mock Cloud failures only; do not retry a failed request or discard local edits.
    const unsaved='Bản nháp kiểm thử chưa lưu';
    await page.locator('#draft').fill(unsaved);
    const nativePanel=page.locator('#native-search-panel');
    if(!(await nativePanel.evaluate(el=>el.open)))await nativePanel.locator('summary').click();
    await page.locator('#native-search-mode').selectOption('live');
    const sourceJson=await page.locator('#sources').inputValue();
    const cloudCheck=page.locator('#native-search-check'),badge=page.locator('.connection-bar');
    for(const [failure,expected,copy] of [
      [403,'true',/không được phép/],
      ['offline','unknown',/Không kết nối được Cloud/],
      [503,'unknown',/Cloud chưa phản hồi ổn định/],
      [401,'unknown',/Phiên Cloud không còn được xác thực/]
    ]){
      searchStatusError=failure;
      const startCount=calls.length;
      await cloudCheck.click();
      await page.locator('#cloud-status').filter({hasText:copy}).waitFor({timeout:5000});
      assert.equal(await badge.getAttribute('data-connected'),expected);
      assert.equal(await page.locator('#workspace').isVisible(),true);
      assert.equal(await page.locator('#auth').isVisible(),false);
      assert.equal(await page.locator('#draft').inputValue(),unsaved);
      assert.equal(await page.locator('#sources').inputValue(),sourceJson);
      assert.deepEqual(calls.slice(startCount),[{action:'search_live_status'}]);
      assert.match(await page.locator('#cloud-status').textContent(),/Thay đổi chưa lưu vẫn ở trong tab này/);
    }
    searchStatusError=null;
    const recoveryCount=calls.length;
    await cloudCheck.click();
    await page.locator('#cloud-status').filter({hasText:/Đã kết nối cloud/}).waitFor({timeout:5000});
    assert.equal(await badge.getAttribute('data-connected'),'true');
    assert.equal(await page.locator('#draft').inputValue(),unsaved);
    assert.deepEqual(calls.slice(recoveryCount),[{action:'search_live_status'}]);
    loseSaveResponse=true;
    const beforeSave=calls.length;
    await page.locator('#save').click();
    await page.locator('#cloud-status').filter({hasText:/Chưa xác minh được kết quả. Kiểm tra trạng thái trước khi thực hiện lại/}).waitFor({timeout:5000});
    assert.equal(await badge.getAttribute('data-connected'),'unknown');
    assert.equal(await page.locator('#draft').inputValue(),unsaved);
    assert.deepEqual(calls.slice(beforeSave).map(x=>x.action),['save']);
    const revision=page.locator('#revision'), cloudStatus=page.locator('#cloud-status');
    assert.match(await revision.textContent(),new RegExp('Phiên bản '+fixtureProject.revision+'\\b'));
    loseSaveResponse=false;
    let nextRev=fixtureProject.revision;
    for(const [readFailure,actions,notice] of [
      [null,['save','list','history'],null],
      ['list',['save','list'],/Chưa cập nhật được danh sách/],
      [null,['save','list','history'],null],
      ['history',['save','list','history'],/Chưa cập nhật được lịch sử/],
    ]){
      refreshFailure=readFailure;
      if(readFailure)assert.equal(await page.locator('#history button').count(),1,'failure starts with visible old history');
      const text=unsaved+' · '+(++nextRev);
      await page.locator('#draft').fill(text);
      const begin=calls.length;
      await page.locator('#save').click();
      await page.waitForFunction(() => !document.getElementById('save').disabled);
      assert.match(await revision.textContent(),new RegExp('Phiên bản '+nextRev+'\\b'));
      assert.equal(await page.locator('#draft').inputValue(),text);
      const message=await cloudStatus.textContent();
      assert.match(message,new RegExp('Đã lưu phiên bản '+nextRev+'\\b'), 'acknowledged revision must be reported even if refresh fails');
      assert.doesNotMatch(message,/Chưa xác minh được kết quả/);
      if(notice)assert.match(message,notice);
      assert.equal(await page.locator('#history button').count(),notice?0:1);
      assert.equal(await badge.getAttribute('data-connected'),notice?'unknown':'true');
      assert.deepEqual(calls.slice(begin).map(x=>x.action),actions);
    }
    refreshFailure=null;
    await page.reload();
    await page.locator('#cloud-status').filter({hasText:/Đã kết nối/}).waitFor();
    githubReady = false;
    await page.reload();
    await page.locator('#cloud-status').filter({hasText:/Đã kết nối/}).waitFor();
    assert.equal(await sessionGoogle.isVisible(),true);
    assert.equal(await sessionGithub.isVisible(),false,'Server-off gate must hide the account action');
    await page.locator('#logout').click();
    await page.locator('#auth').waitFor();
    assert.equal(await ownerOptions.isVisible(),false);
    assert.equal(await guestGithub.isVisible(),false);
    assert.equal(await result.textContent(),'');
    assert.deepEqual(errors,[]);
    console.log('CLOUD_TOOLS_BROWSER PASS '+JSON.stringify(viewport));
    await page.close();
  }
} finally {
  await browser?.close();
  await new Promise(r => server.close(r));
}
