const $=id=>document.getElementById(id);
const repo='hungle2006/AI-powered-writing-office-for-journalism';
let busy=false;
function renderSmoke(run){
 const label=$('desktop-smoke-status');
 if(!Number.isSafeInteger(run)||run<=0){
  label.textContent='Chưa có kết quả kiểm thử cài, mở và gỡ cho bản này.';
  return;
 }
 const link=document.createElement('a');
 link.href='https://github.com/'+repo+'/actions/runs/'+run;
 link.target='_blank';link.rel='noopener noreferrer';
 link.textContent='Xem kiểm thử';
 label.replaceChildren('Đã thử cài, mở và gỡ trên máy Windows CI có WebView2. ',link);
}
function status(message,state='ready'){$('downloads-status').textContent=message;$('downloads-status').dataset.state=state;}
async function api(){const response=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'downloads_list'})});let result;try{result=await response.json()}catch{throw Error('Máy chủ chưa trả dữ liệu hợp lệ.')}if(!response.ok){const e=Error(result.error||'Chưa xác minh được bộ cài.');e.status=response.status;throw e}return result}
function installer(item){try{const u=new URL(item.download_url);return item.source==='release'&&item.status==='available'&&item.platform==='windows-x64'&&typeof item.name==='string'&&/^installer-\d+-AI-Writing-Office-Desktop_[0-9.]+_x64-setup\.exe$/.test(item.name)&&u.protocol==='https:'&&u.host==='github.com'&&!u.username&&!u.password&&!u.search&&!u.hash&&u.pathname.startsWith('/'+repo+'/releases/download/')&&decodeURIComponent(u.pathname.split('/').pop())===item.name&&/^sha256:[a-f0-9]{64}$/.test(item.digest)&&Number.isSafeInteger(item.size_bytes)&&item.size_bytes>100000?u.href:null}catch{return null}}
function clear(){$('desktop-download').replaceChildren();$('desktop-integrity').hidden=true;$('desktop-checksum').textContent='';$('desktop-copy-checksum').disabled=true;$('desktop-copy-status').textContent='';$('desktop-release-meta').hidden=true;$('desktop-version').textContent='';$('desktop-size').textContent='';$('downloads-updated').textContent='';$('desktop-smoke-status').replaceChildren()}
function render(data){if(data.schema!=='office.downloads.v2'||!Array.isArray(data.items)||data.items.length!==1)throw Error('Danh mục không khớp bản Desktop hiện hành.');const item=data.items[0],url=installer(item);if(!url)throw Error('Bộ cài Desktop không hợp lệ.');const a=document.createElement('a');a.className='primary-link';a.href=url;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Tải Desktop cho Windows ↓';$('desktop-download').append(a);$('desktop-version').textContent='v'+item.version;$('desktop-size').textContent=(item.size_bytes/1048576).toLocaleString('vi-VN',{minimumFractionDigits:1,maximumFractionDigits:1})+' MB';$('desktop-release-meta').hidden=false;$('desktop-checksum').textContent=item.digest;$('desktop-copy-checksum').disabled=false;$('desktop-integrity').hidden=false;$('downloads-updated').textContent='Bản cài được chọn · Commit '+item.commit.slice(0,8)+' · Workflow '+item.run_id;renderSmoke(item.windows_ci_smoke_run_id);}
async function load(){if(busy)return;busy=true;clear();$('downloads-refresh').disabled=true;$('downloads-content').hidden=true;$('downloads-auth').hidden=true;status('Đang xác minh bộ cài Desktop…','pending');try{const data=await api();render(data);$('downloads-content').hidden=false;status('Bộ cài Windows hiện hành đã được xác minh.')}catch(e){clear();if(e.status===401){$('downloads-auth').hidden=false;status('Đăng nhập Cloud để tiếp tục.')}else status(e.message,'error')}finally{busy=false;$('downloads-refresh').disabled=false}}
// Copy only the digest already validated by installer(). No network or extra permission request.
$('desktop-copy-checksum').onclick=async()=>{
 const code=$('desktop-checksum'),digest=code.textContent;
 if(!/^sha256:[a-f0-9]{64}$/.test(digest))return;
 try{await navigator.clipboard.writeText(digest);}
 catch{
  if(code.textContent!==digest)return;
  const selection=window.getSelection();
  if(!selection){$('desktop-copy-status').textContent='Hãy chọn và sao chép mã SHA-256.';return;}
  const range=document.createRange();range.selectNodeContents(code);
  selection.removeAllRanges();selection.addRange(range);
  let copied=false;
  try{copied=document.execCommand('copy');}catch{}
  if(!copied){$('desktop-copy-status').textContent='Mã đã được chọn. Dùng lệnh Sao chép hoặc Ctrl+C.';return;}
  selection.removeAllRanges();
 }
 if(code.textContent===digest)$('desktop-copy-status').textContent='Đã sao chép mã SHA-256.';
};
$('downloads-refresh').onclick=load;load();
