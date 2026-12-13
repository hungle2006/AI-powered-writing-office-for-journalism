// Optional read-only native index. Does not read project fields or start a research job.
const OWNER = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export function createNativeSearchPanel($, api, sharedBusy) {
  const check = $('native-search-check'), run = $('native-search-run');
  const input = $('native-search-query'), consent = $('native-search-consent');
  const form = $('native-search-form'), status = $('native-search-status');
  const result = $('native-search-result');
  const mode = $('native-search-mode');
  const readForm=$('native-search-read-form'), readInput=$('native-search-read-target'), readConsent=$('native-search-read-consent'), readRun=$('native-search-read-run');
  let readApproved=null;
  let owner = '', busy = false, ready = false, approved = null, providers = [];
  const live = () => mode.value === 'live';
  const runner = () => mode.value === 'runner';
  const poll=$('native-search-runner-poll');
  let runnerDestination='',ticket='';
  let sessionEpoch = 0;

  function controls() {
    check.disabled = !owner || busy || sharedBusy();
    mode.disabled = !owner || busy || sharedBusy();
    form.hidden = !ready;
    input.disabled = consent.disabled = !ready || busy || sharedBusy();
    run.disabled = !owner || !ready || busy || sharedBusy() || !approved || approved !== input.value.trim();
    poll.hidden=!runner()||!ticket;
    poll.disabled=!owner||busy||sharedBusy()||!ticket;
    if(runner()&&ticket)run.disabled=true;
    readForm.hidden=!ready||!live();
    readInput.disabled=readConsent.disabled=!ready||!live()||busy||sharedBusy();
    readRun.disabled=readInput.disabled||!readApproved||readApproved!==readInput.value.trim();
  }

  function reset() {
    approved = null;
    consent.checked = false;
    result.textContent = '';
    controls();
  }

  function setUser(user) {
    sessionEpoch += 1;
    busy = false;
    owner = typeof user?.id === 'string' && OWNER.test(user.id) ? user.id : '';
    ready = false;
    providers = [];ticket='';runnerDestination='';
    readApproved=null;readInput.value='';readConsent.checked=false;
    input.value = '';
    status.textContent = 'Chưa kiểm tra kết nối Search Server.';
    reset();
  }

  function getError() {
    return 'Không kết nối được Search Server hoặc tài khoản chưa được cấp quyền. Chưa có truy vấn nào được gửi lại.';
  }

  mode.onchange = () => { ready=false; providers=[];ticket='';runnerDestination='';readApproved=null;readInput.value='';readConsent.checked=false; status.textContent='Chưa kiểm tra kết nối Search Server.'; reset(); };

  check.onclick = async () => {
    if (check.disabled) return;
    const epoch = sessionEpoch;
    ready = false;
    busy = true;
    reset();
    status.textContent = 'Đang kiểm tra Search Server…';
    try {
      const isLive=live();
      const response = await api(runner()?'search_runner_status':isLive?'search_live_status':'search_status');
      if (epoch !== sessionEpoch) return;
      if (response?.enabled === false) {
        status.textContent = 'Search Server chưa được bật. Bạn vẫn dùng được tìm kiếm Crossref và các công cụ khoa học trong dự án.';
      } else if (runner()&&response?.enabled===true&&response.mode==='private_owned_runner'&&typeof response.destination==='string') {
        runnerDestination=response.destination;ready=true;
        status.textContent='Đích nhận từ khóa công khai: '+runnerDestination+'. Job chạy trên runner riêng, kết quả tạm thời tối đa 1 ngày.';
      } else if (isLive && response?.enabled===true && response.storage==='none' && Array.isArray(response.providers) && response.providers.length) {
        providers=[...response.providers];ready=true;
        status.textContent='Nguồn nhận từ khóa công khai: '+providers.join(', ')+'. Không lưu kho, kết quả là ứng viên nguồn.';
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
    if (run.disabled || approved !== input.value.trim()) return;
    const query = approved, bound = owner, epoch = sessionEpoch;
    busy = true;
    reset(); // Single-use consent, even when the response fails.
    const isLive=live();
    status.textContent = isLive?'Đang tìm trực tuyến…':'Đang tìm trong chỉ mục…';
    try {
      if(runner()){
        const r=await api('search_runner_start',{expected_owner:bound,consent:true,query,destination:runnerDestination});
        if(epoch!==sessionEpoch)return;
        if(r?.status!=='queued'||typeof r.ticket!=='string')throw Error('Invalid runner job');
        ticket=r.ticket;status.textContent='Job '+r.run_id+' đã được tạo. Bấm Lấy kết quả để kiểm tra trạng thái.';return;
      }
      const response = await api(isLive?'search_live':'search_research', {expected_owner:bound, consent:true, query, limit:3,...(isLive?{providers:[...providers]}:{})});
      if (epoch !== sessionEpoch) return;
      if(isLive){
        if(response?.schema!=='office.live-discovery.v1'||response.query!==query||response.storage!=='none'||!Array.isArray(response.results)||response.results.length>15||!Array.isArray(response.providers))throw new Error('Invalid discovery');
        result.textContent=response.results.map(x=>x.title+'\n'+x.url+'\n'+x.providers.join(', ')+(x.read_target?'\nMã đọc: '+x.read_target:'')).join('\n\n');
        status.textContent='Ứng viên nguồn, chưa đọc toàn văn hoặc xác minh. '+response.providers.map(p=>p.provider+': '+p.status).join(' · ');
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
        status.textContent = getError();
      }
    } finally {
      if (epoch === sessionEpoch) {
        busy = false;
        controls();
      }
    }
  };

  readInput.oninput=()=>{readApproved=null;readConsent.checked=false;controls()};
  readConsent.onchange=()=>{const value=readInput.value.trim();readApproved=readConsent.checked&&value.length<=2060&&/^(wiki:[1-9][0-9]{0,11}|pmc:PMC[1-9][0-9]{0,9}|(?:web|archive):https:\/\/\S+|oa:10\.\d{4,9}\/\S+)$/.test(value)?value:null;controls()};
  readRun.onclick=async()=>{
    if(readRun.disabled||readApproved!==readInput.value.trim())return;
    const target=readApproved,epoch=sessionEpoch;
    busy=true;readApproved=null;readConsent.checked=false;controls();
    status.textContent='Đang đọc nguồn đã duyệt…';
    try{
      const r=await api('search_live_read',{expected_owner:owner,consent:true,target});
      if(epoch!==sessionEpoch)return;
      if(r?.schema!=='office.live-read.v1'||r.target!==target||r.storage!=='none'||typeof r.receipt?.excerpt!=='string')throw Error('Invalid read');
      result.textContent=[r.receipt.title,r.receipt.url,r.receipt.excerpt].join('\n\n');
      status.textContent=r.receipt.verification==='lookup_only_not_evidence'?'Thông tin tra cứu, chưa đọc tài liệu; không phải bằng chứng.':'Đoạn văn bản truy xuất trực tiếp; chưa kiểm chứng, chưa lưu vào dự án.';
    }catch{if(epoch===sessionEpoch)status.textContent='Không đọc được nguồn. Không tự thử lại.'}
    finally{if(epoch===sessionEpoch){busy=false;controls()}}
  };
  poll.onclick=async()=>{
    if(poll.disabled)return;
    const epoch=sessionEpoch,held=ticket;
    busy=true;controls();
    try{
      const r=await api('search_runner_result',{expected_owner:owner,consent:true,ticket:held});
      if(epoch!==sessionEpoch)return;
      if(r?.status==='running'){status.textContent='Job đang chờ hoặc chạy. Không gửi lại truy vấn.';return}
      if(r?.status==='failed'){ticket='';status.textContent='Job thất bại. Không tự gửi lại.';return}
      if(r?.status!=='completed'||!Array.isArray(r.results)||r.results.length>5)throw Error('Invalid runner result');
      result.textContent=r.results.map(x=>x.title+'\n'+x.url).join('\n\n');
      ticket='';status.textContent='Ứng viên từ runner riêng; chưa đọc toàn văn, chưa xác minh.';
    }catch{if(epoch===sessionEpoch)status.textContent='Chưa lấy được kết quả. Không tự gửi lại truy vấn.'}
    finally{if(epoch===sessionEpoch){busy=false;controls()}}
  };
  return {setUser, controls};
}
