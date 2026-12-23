const repositoryPattern=/^[A-Za-z0-9][A-Za-z0-9-]{0,38}\/[A-Za-z0-9_.-]{1,100}$/;
const installPattern=/^https:\/\/github\.com\/apps\/[a-z0-9][a-z0-9-]{0,62}\/installations\/new$/;

export function mountGitHubRepository($, api) {
 const form=$('github-repository-form'), field=$('github-repository-name'), output=$('github-repository-result');
 const status=$('github-repository-status'), link=$('github-repository-link'), install=$('github-install');
 const list=$('github-path-list'), file=$('github-file-view'), up=$('github-path-up'), open=$('github-repository-open');
 let generation=0, loading=false, repository='', path='', entryConfig=null, globalBusy=false;
 function clear(){
  output.hidden=true;link.removeAttribute('href');up.hidden=true;list.replaceChildren();file.hidden=true;file.textContent='';
 }
 function controls(busy=globalBusy){
  globalBusy=busy;
  const locked=!entryConfig||loading||globalBusy;
  field.disabled=open.disabled=up.disabled=locked;
  for(const b of list.querySelectorAll('button'))b.disabled=locked;
 }
 function reset(config){
  entryConfig=config;generation++;loading=false;repository=path='';clear();status.textContent='';
  field.value=repositoryPattern.test(config?.default_repository||'')?config.default_repository:'';
  const url=config?.install_url||'';
  install.hidden=!installPattern.test(url);
  if(install.hidden)install.removeAttribute('href');else install.href=url;
  controls();
  $('github-repository-panel').open=false;
 }
 async function read(name,nextPath=''){
  if(loading||globalBusy||!entryConfig)return;
  const request=++generation;
  loading=true;clear();controls();
  status.textContent='Đang đọc kho GitHub…';
  try{
   const result=await api('github_repository_read',{repository:name,path:nextPath});
   if(request!==generation)return;
   if(result.githubError)throw Error(result.githubError);
   if(!repositoryPattern.test(result.repository||'')||result.repository.toLowerCase()!==name.toLowerCase()||result.path!==nextPath)throw Error('Phản hồi GitHub không khớp kho đã chọn.');
   repository=result.repository;path=result.path;
   link.href='https://github.com/'+repository;
   up.hidden=!path;
   if(result.kind==='directory'&&Array.isArray(result.items)){
    for(const entry of result.items){
     if(typeof entry.name!=='string'||typeof entry.path!=='string')continue;
     const li=document.createElement('li'),button=document.createElement('button');
     button.type='button';button.disabled=true;button.textContent=(entry.kind==='dir'?'Thư mục: ':'')+entry.name;
     button.onclick=()=>read(repository,entry.path);
     li.append(button);list.append(li);
    }
   }else if(result.kind==='file'&&typeof result.text==='string'){
    file.hidden=false;file.textContent=result.text;
   }else{throw Error('Phản hồi GitHub không đúng định dạng.')}
   output.hidden=false;
   status.textContent=(result.access==='github_app_read_only'?'Đã xác minh GitHub App chỉ đọc: ':'Đang đọc kho công khai: ')+repository+' · '+result.branch+(result.truncated?' · Danh sách rút gọn.':'');
  }catch(error){if(request===generation){clear();status.textContent=error.message;}}
  finally{if(request===generation){loading=false;controls();}}
 }
 form.addEventListener('submit',event=>{event.preventDefault();const name=field.value.trim();if(repositoryPattern.test(name))read(name);else status.textContent='Nhập kho theo dạng tài-khoản/tên-kho.';});
 up.onclick=()=>read(repository,path.includes('/')?path.slice(0,path.lastIndexOf('/')):'');
 window.addEventListener('pagehide',()=>reset(entryConfig));
 reset(null);
 return {reset,controls};
}
