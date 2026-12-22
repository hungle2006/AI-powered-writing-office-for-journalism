// Public discovery and explicit private-runner dispatch; never reads project fields.
const OWNER = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

const RUNNER_CHECKPOINT = 'office.runner.checkpoint.v1';
const TICKET_TTL = 1800;
const CLOCK_SKEW = 60;
const RENDER_PROVIDER = 'searxng_render';
const runnerStatus={
  queued:'Job đang xếp hàng.',preparing:'Job đang chuẩn bị.',running:'Job đang chạy.',
  failed:'Job thất bại.',cancelled:'Job đã bị hủy.',expired:'Job đã hết hạn.',
  unknown:'Chưa xác định được trạng thái job.'
};
const providerNames={
  crossref:'Crossref',europepmc:'Europe PMC',wikipedia:'Wikipedia',openalex:'OpenAlex',
  doaj:'DOAJ',marginalia:'Marginalia',searxng:'SearXNG',searxng_render:'arXiv qua Render Free'
};
const providerName=id=>Object.hasOwn(providerNames,id)?providerNames[id]:id;
const validProviderList=ids=>Array.isArray(ids)&&ids.length>0&&ids.length<=12&&
  ids.every(id=>typeof id==='string'&&/^[a-z][a-z0-9_-]{0,29}$/.test(id))&&new Set(ids).size===ids.length;
const timeoutPhases={
  dns:'phân giải tên miền',tcp_connect:'mở kết nối',tls_handshake:'bắt tay TLS',
  request_write:'gửi yêu cầu',response_headers:'chờ phản hồi',response_body:'đọc phản hồi'
};
const providerFailures={
  dns_unavailable:'không phân giải được tên miền',dns_denied:'địa chỉ không được phép',
  network_unavailable:'không kết nối được',tls_failed:'không thiết lập được kết nối bảo mật',
  invalid_response:'phản hồi không hợp lệ',http_429:'đang giới hạn truy cập',
  http_401:'yêu cầu xác thực',http_403:'từ chối truy cập',http_503:'tạm thời không khả dụng',http_502:'nguồn arXiv chưa phản hồi hợp lệ',render_not_ready:'máy Free chưa sẵn sàng, chưa gửi truy vấn; có thể thử lại sau'
};
function liveDiscoveryStatus(providers,receipts,resultCount){
  let available=0;
  const lines=providers.map(id=>{
    const matches=receipts.filter(row=>row?.provider===id);
    const receipt=matches.length===1?matches[0]:null;
    const prefix=providerName(id)+': ';
    if(receipt?.status==='ok'){
      available++;
      return prefix+(receipt.count===0?'đã phản hồi, không có ứng viên':'đã phản hồi');
    }
    if(receipt?.status==='network_timeout'){
      const phase=typeof receipt.timeout_phase==='string'&&Object.hasOwn(timeoutPhases,receipt.timeout_phase)
        ?' ('+timeoutPhases[receipt.timeout_phase]+')':'';
      return prefix+'hết thời gian chờ'+phase;
    }
    return prefix+(typeof receipt?.status==='string'&&Object.hasOwn(providerFailures,receipt.status)
      ?providerFailures[receipt.status]:'chưa xác định kết quả');
  });
  const summary=resultCount?'Ứng viên nguồn, chưa đọc toàn văn hoặc xác minh.'
    :available?'Không có ứng viên từ các nguồn đã phản hồi.'
    :'Chưa có nguồn nào phản hồi thành công; không thể kết luận là không có tài liệu.';
  return summary+' '+lines.join(' · ');
}
const defaultStorage={
  getItem:key=>globalThis.sessionStorage.getItem(key),
  setItem:(key,value)=>globalThis.sessionStorage.setItem(key,value),
  removeItem:key=>globalThis.sessionStorage.removeItem(key)
};

// Match existing gateway receipts to the approved route; metadata is never a read excerpt.
function readSourceLabel(target, receipt) {
  const colon=target.indexOf(':'),kind=target.slice(0,colon),ident=target.slice(colon+1);
  const {method,verification,url}=receipt;
  if (kind==='arxiv-browser' && method==='cloudflare_browser_run_metadata' && url==='https://arxiv.org/abs/'+ident &&
      verification==='lookup_only_not_evidence') return 'Thông tin bài arXiv đọc qua Cloudflare Browser Run';
  if (kind==='archive' && method==='common_crawl_index' && url===ident &&
      verification==='lookup_only_not_evidence') return 'Chỉ mục bản lưu Common Crawl';
  if (kind==='oa' && method==='unpaywall' &&
      typeof url==='string' && url.startsWith('https://doi.org/') &&
      decodeURIComponent(url.slice('https://doi.org/'.length))===ident.toLowerCase() &&
      verification==='lookup_only_not_evidence') return 'Thông tin Open Access từ Unpaywall';
  if (kind==='warc' && method==='common_crawl_warc' && verification==='archived_excerpt_not_fact_verified') {
    const [collection,capture,...parts]=ident.split(':');
    if (receipt.archive?.collection===collection && receipt.archive?.capture_utc===capture && url===parts.join(':'))
      return 'Bản lưu Common Crawl · Mốc chụp UTC: '+capture;
  }
  if (verification==='retrieved_not_fact_verified') {
    if (kind==='web' && method==='public_static_http' && url===ident) return 'Nội dung tĩnh từ website';
    if (kind==='wiki' && method===undefined && url==='https://vi.wikipedia.org/?curid='+ident) return 'Đoạn giới thiệu Wikipedia';
    if (kind==='pmc-ncbi' && method==='ncbi_pmc_oai_getrecord' && url==='https://pmc.ncbi.nlm.nih.gov/articles/'+ident+'/') return 'Đoạn trích toàn văn qua NCBI PubMed Central';
    if (kind==='pmc' && method===undefined && url==='https://europepmc.org/articles/'+ident) return 'Đoạn trích toàn văn qua Europe PMC';
  }
  return null;
}

async function ncbiProvenance(target, receipt) {
  const pmcid=target.slice('pmc-ncbi:'.length);
  const api='https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?verb=GetRecord&identifier=oai%3Apubmedcentral.nih.gov%3A'+pmcid.slice(3)+'&metadataPrefix=pmc';
  const {excerpt,offset,end,license_url,retrieval_url,excerpt_sha256}=receipt;
  const sha=/^[a-f0-9]{64}$/;
  const license=typeof license_url==='string'&&/^https:\/\/creativecommons\.org\/(?:licenses\/by\/(2\.0|2\.5|3\.0|4\.0)|publicdomain\/zero\/1\.0)\/$/.exec(license_url);
  if(!license||retrieval_url!==api||offset!==0||!Number.isSafeInteger(end)||end<1||end>1200||
     excerpt.length>2400||Array.from(excerpt).length!==end||
     ['excerpt_sha256','document_sha256','raw_sha256'].some(key=>typeof receipt[key]!=='string'||!sha.test(receipt[key]))) return null;
  // The browser can check the excerpt bytes, not the scientific claim or the remote XML.
  const digest=await globalThis.crypto.subtle.digest('SHA-256',new TextEncoder().encode(excerpt));
  const hex=Array.from(new Uint8Array(digest),byte=>byte.toString(16).padStart(2,'0')).join('');
  if(hex!==excerpt_sha256)return null;
  return ['Mã bài: '+pmcid+' · Giấy phép: '+(license[1]?'CC BY '+license[1]:'CC0 1.0'),
    'Vị trí đoạn trích: '+end+' ký tự đầu của văn bản chuẩn hóa',
    'SHA-256 đoạn trích: '+excerpt_sha256].join('\n');
}

export function createNativeSearchPanel($, api, sharedBusy, storage=defaultStorage, now=()=>Math.floor(Date.now()/1000)) {
  const check = $('native-search-check'), run = $('native-search-run');
  const input = $('native-search-query'), consent = $('native-search-consent');
  const renderOption=$('native-search-render-option'), renderConsent=$('native-search-render-consent');
  const form = $('native-search-form'), status = $('native-search-status');
  const result = $('native-search-result');
  const mode = $('native-search-mode');
  const readForm=$('native-search-read-form'), readInput=$('native-search-read-target'), readConsent=$('native-search-read-consent'), readRun=$('native-search-read-run');
  const warcNote=$('native-search-warc-note'),ncbiNote=$('native-search-ncbi-note');
  const ncbiPicker=$('native-search-ncbi-picker'),ncbiChoice=$('native-search-ncbi-choice');
  const readConsentText=$('native-search-read-consent-text');
  const ncbiCode=/^pmc-ncbi:PMC[1-9][0-9]{0,9}$/;
  const browserCode=/^arxiv-browser:[0-9]{4}\.[0-9]{4,5}$/;
  let ncbiTargets=new Set();
  let readApproved=null,archiveReady=false,ncbiReady=false,browserReady=false;
  let owner = '', busy = false, ready = false, approved = null, providers = [];
  const live = () => mode.value === 'live';
  const runner = () => mode.value === 'runner';
  const poll=$('native-search-runner-poll'),recover=$('native-search-runner-recover');
  const cancelForm=$('native-search-runner-cancel-form');
  const cancelConsent=$('native-search-runner-cancel-consent'),cancel=$('native-search-runner-cancel');
  let runnerDestination='',checkpoint=null,checkpointConfigured=false;
  const unexpired=()=>checkpoint!==null&&checkpoint.expires>now();
  function remember(value){
    try {
      if(value)storage.setItem(RUNNER_CHECKPOINT,JSON.stringify(value));
      else storage.removeItem(RUNNER_CHECKPOINT);
      checkpoint=value;
      return true;
    } catch {return false}
  }
  function restore(){
    if(!owner)return null;
    try {
      const raw=storage.getItem(RUNNER_CHECKPOINT);
      if(!raw||raw.length>2100)return null;
      const entry=JSON.parse(raw), t=now();
      if(entry?.owner!==owner)return null;
      if(Number.isSafeInteger(entry.expires)&&entry.expires<=t){storage.removeItem(RUNNER_CHECKPOINT);return null}
      if(!Number.isSafeInteger(entry.expires)||entry.expires>t+TICKET_TTL+CLOCK_SKEW||
        typeof entry.ticket!=='string'||entry.ticket.length>1800||
        !/^[A-Za-z0-9_.-]*$/.test(entry.ticket))return null;
      return entry;
    } catch {return null}
  }
  function runnerHint(){
    if(!unexpired())return 'Chưa kiểm tra kết nối Search Server.';
    if(checkpoint.cancelSent===true)return 'Đã ghi nhận thao tác hủy. Bấm Lấy kết quả để kiểm tra trạng thái; không tự gửi lại.';
    return checkpoint.ticket ? 'Đã khôi phục mã job. Bấm Lấy kết quả để kiểm tra trạng thái.'
      : 'Chưa xác định lần gửi trước. Không tự gửi lại; đối chiếu trạng thái trên GitHub.';
  }
  let sessionEpoch = 0;

  function controls() {
    check.disabled = !owner || busy || sharedBusy();
    mode.disabled = !owner || busy || sharedBusy();
    form.hidden = !ready;
    if(renderOption&&renderConsent){
      renderOption.hidden=!ready||!live()||!providers.includes(RENDER_PROVIDER);
      renderConsent.disabled=renderOption.hidden||busy||sharedBusy();
    }
    input.disabled = consent.disabled = !ready || busy || sharedBusy();
    run.disabled = !owner || !ready || busy || sharedBusy() || !approved || approved !== input.value.trim();
    if(checkpoint&&!unexpired()) {
      remember(null);checkpoint=null;
      if(runner())status.textContent='Mã theo dõi đã hết hạn. Kiểm tra GitHub trước khi gửi công việc mới.';
    }
    const hasTicket=runner()&&!!checkpoint?.ticket;
    recover.hidden=!runner()||!ready||!checkpointConfigured||hasTicket;
    recover.disabled=recover.hidden||!owner||busy||sharedBusy();
    poll.hidden=!hasTicket;
    poll.disabled=!owner||busy||sharedBusy()||!hasTicket;
    const canCancel=hasTicket&&checkpoint.cancelSent!==true;
    cancelForm.hidden=!canCancel;
    cancelConsent.disabled=!owner||busy||sharedBusy()||!canCancel;
    cancel.disabled=cancelConsent.disabled||!cancelConsent.checked;
    if(runner()&&checkpoint)run.disabled=true;
    readForm.hidden=!ready||!live();
    warcNote.hidden=!archiveReady||readForm.hidden;
    ncbiNote.hidden=!ncbiReady||readForm.hidden;
    readInput.disabled=readConsent.disabled=!ready||!live()||busy||sharedBusy();
    ncbiPicker.hidden=ncbiNote.hidden||!ncbiTargets.size;
    ncbiChoice.disabled=ncbiPicker.hidden||readInput.disabled;
    const readingNcbi=ncbiReady&&ncbiCode.test(readInput.value.trim());
    const readingBrowser=browserReady&&browserCode.test(readInput.value.trim());
    readInput.placeholder=browserReady?'arxiv-browser:1706.03762': '';
    readConsentText.textContent=readingNcbi
      ?'Tôi đồng ý gửi đúng mã PMC này đến NCBI PubMed Central (pmc.ncbi.nlm.nih.gov).'
      :readingBrowser?'Tôi đồng ý gửi đúng mã bài công khai này đến Cloudflare Browser Run và arxiv.org; chỉ đọc metadata.':'Tôi đồng ý đọc đúng nguồn công khai này.';
    readRun.textContent=readingNcbi?'Đọc qua NCBI':readingBrowser?'Đọc metadata qua Browser Run':'Đọc nguồn trực tuyến';
    readRun.disabled=readInput.disabled||!readApproved||readApproved!==readInput.value.trim();
  }

  function reset() {
    approved = null;
    consent.checked = false;
    if(renderConsent)renderConsent.checked=false;
    result.textContent = '';
    if(ncbiTargets.has(readInput.value.trim()))readInput.value='';
    readApproved=null;readConsent.checked=false;
    ncbiTargets.clear();
    ncbiChoice.replaceChildren();
    controls();
  }

  function setUser(user) {
    sessionEpoch += 1;
    busy = false;
    owner = typeof user?.id === 'string' && OWNER.test(user.id) ? user.id : '';
    ready = false;
    providers = [];checkpoint=restore();runnerDestination='';checkpointConfigured=false;
    if(checkpoint)mode.value='runner';
    archiveReady=false;ncbiReady=false;browserReady=false;readApproved=null;readInput.value='';readConsent.checked=false;
    input.value = '';
    cancelConsent.checked=false;
    status.textContent = runner()?runnerHint():'Chưa kiểm tra kết nối Search Server.';
    reset();
  }

  function getError() {
    return 'Không kết nối được Search Server hoặc tài khoản chưa được cấp quyền. Chưa có truy vấn nào được gửi lại.';
  }

  mode.onchange = () => { archiveReady=false;ncbiReady=false;browserReady=false;cancelConsent.checked=false;ready=false; providers=[];runnerDestination='';checkpointConfigured=false;readApproved=null;readInput.value='';readConsent.checked=false; status.textContent=runner()?runnerHint():'Chưa kiểm tra kết nối Search Server.'; reset(); };

  check.onclick = async () => {
    if (check.disabled) return;
    const epoch = sessionEpoch;
    ready = false;checkpointConfigured=false;archiveReady=false;ncbiReady=false;browserReady=false;readApproved=null;readConsent.checked=false;
    busy = true;
    reset();
    status.textContent = 'Đang kiểm tra Search Server…';
    try {
      const isLive=live();
      const response = await api(runner()?'search_runner_status':isLive?'search_live_status':'search_status');
      if (epoch !== sessionEpoch) return;
      if (response?.enabled === false) {
        status.textContent = runner()?'Runner riêng chưa được bật.':isLive?'Tìm nguồn trực tuyến chưa được bật.':'Search Server chưa được bật.';
      } else if (runner()&&response?.enabled===true&&response.mode==='private_owned_runner'&&typeof response.destination==='string') {
        runnerDestination=response.destination;ready=true;
        checkpointConfigured=response.checkpoint_configured===true;
        status.textContent=unexpired()?runnerHint():'Đã xác minh workflow riêng, chưa xác minh máy đang online. Đích nhận từ khóa công khai: '+runnerDestination+'.';
      } else if (isLive && response?.enabled===true && response.storage==='none' && validProviderList(response.providers)) {
        providers=[...response.providers];ready=true;archiveReady=response.archive_read===true;ncbiReady=response.ncbi_pmc_read===true;browserReady=response.arxiv_browser_read===true;
        status.textContent='Nguồn được cấu hình: '+providers.filter(id=>id!==RENDER_PROVIDER).map(providerName).join(', ')+(providers.includes(RENDER_PROVIDER)?'. arXiv qua Render Free là tùy chọn':'')+'. Chưa kiểm tra phản hồi. Chỉ gửi từ khóa công khai và không lưu kho.';
      } else if (!isLive && response?.enabled === true && Number.isSafeInteger(response.pages) && response.pages >= 0) {
        ready = true;
        status.textContent = response.pages
          ? 'Đã kết nối chỉ mục công khai. Chỉ tìm trong các trang đã lập chỉ mục.'
          : 'Search Server đã kết nối nhưng chỉ mục chưa có trang.';
      } else {
        status.textContent = getError();
      }
    } catch {
      if (epoch === sessionEpoch) status.textContent = getError();
    } finally {
      if (epoch === sessionEpoch) {
        busy = false;
        controls();
      }
    }
  };

  input.oninput = reset;
  consent.onchange = () => {
    const query = input.value.trim();
    approved = consent.checked && query.length <= 180 && !/[\u0000-\u001f\u007f]/.test(query) ? query : null;
    controls();
  };

  run.onclick = async () => {
    if (run.disabled || approved !== input.value.trim() || (runner()&&unexpired())) return;
    const query = approved, bound = owner, epoch = sessionEpoch;
    const includeRender=live()&&providers.includes(RENDER_PROVIDER)&&renderConsent?.checked===true;
    const selectedProviders=providers.filter(id=>id!==RENDER_PROVIDER||includeRender);
    busy = true;
    reset(); // Single-use consent, even when the response fails.
    const isLive=live(), isRunner=runner();
    status.textContent = isLive?'Đang tìm trực tuyến…':'Đang tìm trong chỉ mục…';
    try {
      if(isRunner){
        if(!remember({owner:bound,ticket:'',expires:now()+TICKET_TTL})){
          status.textContent='Không lưu được mã theo dõi trong tab này. Chưa gửi công việc.';
          return;
        }
        status.textContent='Đang gửi yêu cầu tới runner riêng…';
        const r=await api('search_runner_start',{expected_owner:bound,consent:true,query,destination:runnerDestination});
        if(epoch!==sessionEpoch)return;
        if(r?.status!=='queued'||typeof r.ticket!=='string'||!/^[A-Za-z0-9_.-]{1,1800}$/.test(r.ticket)||
          !Number.isSafeInteger(r.expires_at)||r.expires_at<=now()||r.expires_at>now()+TICKET_TTL+CLOCK_SKEW)throw Error('Invalid runner job');
        const entry={owner:bound,ticket:r.ticket,expires:r.expires_at};
        if(!remember(entry)){
          checkpoint=entry;
          status.textContent='Đã nhận mã job nhưng không thể lưu để tải lại. Bấm Lấy kết quả trong tab hiện tại.';
        }else status.textContent='Job '+r.run_id+' đã được tạo. Bấm Lấy kết quả để kiểm tra trạng thái.';
        return;
      }
      const response = await api(isLive?'search_live':'search_research', {expected_owner:bound, consent:true, query, limit:3,...(isLive?{providers:selectedProviders}:{}),...(includeRender?{render_consent:true}:{})});
      if (epoch !== sessionEpoch) return;
      if(isLive){
        if(response?.schema!=='office.live-discovery.v1'||response.query!==query||response.storage!=='none'||!Array.isArray(response.results)||response.results.length>15||!Array.isArray(response.providers))throw new Error('Invalid discovery');
        const choices=new Map();
        result.textContent=response.results.map(row=>{
          const conflict=row.read_target_status==='conflicting_read_targets';
          const pmc=!conflict&&/^pmc:(PMC[1-9][0-9]{0,9})$/.exec(row.read_target);
          if(pmc&&ncbiReady)choices.set('pmc-ncbi:'+pmc[1],row.title);
          const hint=conflict?'\nMã đọc không thống nhất. Kiểm tra bài gốc trước khi chọn toàn văn.'
            :pmc?(ncbiReady?'\nChọn bài này ở mục đọc qua NCBI.':'')
            :row.read_target?'\nMã đọc: '+row.read_target:'';
          return row.title+'\n'+row.url+'\n'+row.providers.map(providerName).join(', ')+hint;
        }).join('\n\n');
        ncbiTargets=new Set(choices.keys());
        if(choices.size){
          const option=(value,label)=>{
            const el=ncbiChoice.ownerDocument.createElement('option');
            el.value=value;el.textContent=label;return el;
          };
          ncbiChoice.replaceChildren(option('','Chọn tên bài'),...[...choices].map(([v,t])=>option(v,t)));
        }
        status.textContent=liveDiscoveryStatus(selectedProviders,response.providers,response.results.length);
        return;
      }
      const packet = response?.packet;
      if (!packet || packet.schema !== 'office.web-evidence.v1' || packet.query !== query
          || !Array.isArray(packet.sources) || packet.sources.length > 3) {
        throw new Error('Result does not match the reviewed query');
      }
      result.textContent = packet.sources.map(source => (
        `[${source.evidence_id}] ${source.title}\n${source.url}\n${source.excerpt}`
      )).join('\n\n');
      status.textContent = packet.sources.length
        ? 'Đoạn trích từ chỉ mục. Chưa xác minh nội dung, chưa lưu vào dự án và không gọi AI.'
        : 'Chỉ mục hiện không có đoạn nguồn phù hợp. Không tự tìm nguồn khác.';
    } catch {
      if (epoch === sessionEpoch) {
        ready = false;
        status.textContent = isRunner&&unexpired()?runnerHint():getError();
      }
    } finally {
      if (epoch === sessionEpoch) {
        busy = false;
        controls();
      }
    }
  };

  function revokeRead(){readApproved=null;readConsent.checked=false;controls()}
  readInput.oninput=()=>{ncbiChoice.value='';revokeRead()};
  ncbiChoice.onchange=()=>{
    if(ncbiChoice.disabled||!ncbiTargets.has(ncbiChoice.value))return;
    readInput.value=ncbiChoice.value;
    revokeRead();
  };
  readConsent.onchange=()=>{
    const value=readInput.value.trim();
    const normal=/^(wiki:[1-9][0-9]{0,11}|(?:web|archive):https:\/\/\S+|oa:10\.\d{4,9}\/\S+)$/.test(value);
    const archive=archiveReady&&/^warc:CC-MAIN-20[0-9]{2}-[0-9]{2}:[0-9]{14}:https:\/\/[^?*#\s]+$/.test(value);
    const ncbi=ncbiReady&&ncbiCode.test(value);
    const browser=browserReady&&browserCode.test(value);
    readApproved=readConsent.checked&&value.length<=2060&&(normal||archive||ncbi||browser)?value:null;
    controls();
  };
  readRun.onclick=async()=>{
    if(readRun.disabled||readApproved!==readInput.value.trim())return;
    const target=readApproved,epoch=sessionEpoch;
    busy=true;readApproved=null;readConsent.checked=false;controls();
    result.textContent=''; // Do not leave an older excerpt beneath a new failure or pending read.
    status.textContent='Đang đọc nguồn đã duyệt…';
    try{
      const r=await api('search_live_read',{expected_owner:owner,consent:true,target});
      if(epoch!==sessionEpoch)return;
      if(r?.schema!=='office.live-read.v1'||r.target!==target||r.storage!=='none'||typeof r.receipt?.excerpt!=='string')throw Error('Invalid read');
      const label=readSourceLabel(target,r.receipt);
      if(!label)throw Error('Receipt does not match the approved route');
      const blocks=[label,r.receipt.title,r.receipt.url];
      const meta=r.receipt.method==='public_static_http'?r.receipt.publication_metadata:null;
      if(meta?.verification==='page_declared_not_verified'){
        const lines=[];
        if(Array.isArray(meta.authors)&&meta.authors.length&&meta.authors.length<=8
            &&meta.authors.every(author=>typeof author==='string'&&author.length<=160)){
          lines.push('Tác giả: '+meta.authors.join(' · '));
        }
        if(meta.published_date_conflict===true)lines.push('Ngày xuất bản: thông tin không nhất quán.');
        else if(typeof meta.published_date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(meta.published_date)){
          lines.push('Ngày xuất bản: '+meta.published_date);
        }
        if(lines.length)blocks.push(['Thông tin do trang khai báo, chưa xác minh',...lines].join('\n'));
      }
      if(ncbiCode.test(target)){
        const provenance=await ncbiProvenance(target,r.receipt);
        if(epoch!==sessionEpoch)return;
        if(!provenance){
          status.textContent='NCBI trả đoạn trích không khớp thông tin nguồn. Không tự thử lại.';
          return;
        }
        blocks.push(provenance);
      }
      result.textContent=[...blocks,r.receipt.excerpt].join('\n\n');
      status.textContent=r.receipt.verification==='archived_excerpt_not_fact_verified'
        ?'Đoạn trích từ bản lưu; chưa xác minh nội dung và chưa lưu vào dự án.'
        :r.receipt.verification==='lookup_only_not_evidence'?'Thông tin tra cứu, chưa đọc tài liệu; không phải bằng chứng.':'Đoạn văn bản truy xuất trực tiếp; chưa kiểm chứng, chưa lưu vào dự án.';
    }catch{if(epoch===sessionEpoch)status.textContent='Không đọc được nguồn. Không tự thử lại.'}
    finally{if(epoch===sessionEpoch){busy=false;controls()}}
  };
  cancelConsent.onchange=controls;
  cancel.onclick=async()=>{
    if(cancel.disabled||!cancelConsent.checked||!runner()||!checkpoint?.ticket||!unexpired()||checkpoint.cancelSent===true)return;
    const epoch=sessionEpoch,held=checkpoint.ticket;
    cancelConsent.checked=false;
    if(!remember({...checkpoint,cancelSent:true})){
      status.textContent='Không lưu được yêu cầu hủy. Chưa gửi đến GitHub.';controls();return;
    }
    busy=true;controls();
    const unknown='Chưa xác định GitHub đã nhận yêu cầu hủy. Bấm Lấy kết quả để kiểm tra; không tự gửi lại.';
    try{
      const r=await api('search_runner_cancel',{expected_owner:owner,consent:true,ticket:held});
      if(epoch!==sessionEpoch)return;
      if(r?.status==='cancel_requested'){
        status.textContent='GitHub đã nhận yêu cầu hủy; chưa xác nhận job đã dừng. Bấm Lấy kết quả để kiểm tra.';
      }else if(r?.status==='cancelled'){
        remember(null);status.textContent=runnerStatus.cancelled;
      }else if(r?.status==='already_finished'){
        status.textContent='Job đã kết thúc trước khi hủy. Bấm Lấy kết quả để xem trạng thái cuối.';
      }else status.textContent=unknown;
    }catch{if(epoch===sessionEpoch)status.textContent=unknown}
    finally{if(epoch===sessionEpoch){busy=false;controls()}}
  };
  recover.onclick=async()=>{
    if(recover.disabled||!owner||!runner()||!ready||!checkpointConfigured||checkpoint?.ticket)return;
    const epoch=sessionEpoch,bound=owner;
    busy=true;
    reset(); // A recovery lookup never carries or preserves search approval.
    status.textContent='Đang đọc checkpoint của tài khoản…';
    try{
      const r=await api('search_runner_recover',{expected_owner:bound,consent:true});
      if(epoch!==sessionEpoch)return;
      if(r?.status==='no_active_checkpoint'){
        status.textContent='Không có checkpoint đang hoạt động.'+(unexpired()?' Dấu theo dõi trong tab vẫn được giữ; không tự gửi lại.':'');
        return;
      }
      if(!Number.isSafeInteger(r?.expires_at)||r.expires_at<=now()||r.expires_at>now()+TICKET_TTL+CLOCK_SKEW)
        throw Error('Invalid checkpoint expiry');
      const known=r.status==='run_known'&&Number.isSafeInteger(r.run_id)&&r.run_id>0&&
        typeof r.ticket==='string'&&/^[A-Za-z0-9_.-]{1,1800}$/.test(r.ticket);
      if(!known&&(r.status!=='unknown'||Object.hasOwn(r,'ticket')||Object.hasOwn(r,'run_id')))
        throw Error('Invalid checkpoint identity');
      const entry={owner:bound,ticket:known?r.ticket:'',
        expires:known?r.expires_at:Math.max(r.expires_at,checkpoint?.expires??0)};
      const persisted=remember(entry);
      if(!persisted)checkpoint=entry;
      status.textContent=runnerHint()+(persisted?'':' Không lưu được mã theo dõi sau khi tải lại.');
    }catch{if(epoch===sessionEpoch)status.textContent='Chưa đọc được checkpoint. Không tự gửi lại.'}
    finally{if(epoch===sessionEpoch){busy=false;controls()}}
  };
  poll.onclick=async()=>{
    if(poll.disabled||!runner()||!checkpoint?.ticket||!unexpired()){controls();return}
    const epoch=sessionEpoch,held=checkpoint.ticket;
    busy=true;controls();
    try{
      const r=await api('search_runner_result',{expected_owner:owner,consent:true,ticket:held});
      if(epoch!==sessionEpoch)return;
      if(Object.hasOwn(runnerStatus,r?.status)){
        if(['failed','cancelled','expired'].includes(r.status))remember(null);
        status.textContent=runnerStatus[r.status]+' Không tự gửi lại.';
        return;
      }
      if(r?.status!=='completed'||!Array.isArray(r.results)||r.results.length>5)throw Error('Invalid runner result');
      result.textContent=r.results.map(x=>x.title+'\n'+x.url).join('\n\n');
      remember(null);status.textContent='Ứng viên từ runner riêng; chưa đọc toàn văn, chưa xác minh.';
    }catch{if(epoch===sessionEpoch)status.textContent='Chưa lấy được kết quả. Không tự gửi lại truy vấn.'}
    finally{if(epoch===sessionEpoch){busy=false;controls()}}
  };
  return {setUser, controls};
}
