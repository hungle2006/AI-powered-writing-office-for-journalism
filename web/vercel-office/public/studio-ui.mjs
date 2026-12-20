// UI-only layer, original modules retained.
const $=id=>document.getElementById(id);
const team=$('team-drawer'),teamToggle=$('team-toggle');
function showTeam(show,focus=false){team.hidden=!show;teamToggle.setAttribute('aria-expanded',String(show));teamToggle.setAttribute('aria-label',show?'Đóng đội ngũ':'Mở đội ngũ');teamToggle.title=show?'Đóng đội ngũ':'Mở đội ngũ';if(focus)(show?$('team-close'):teamToggle).focus()}
teamToggle.addEventListener('click',()=>showTeam(team.hidden,true));$('team-close').addEventListener('click',()=>showTeam(false,true));
$('view-replay').addEventListener('click',()=>showTeam(true));$('writing-tab').addEventListener('click',()=>{showTeam(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){const open=[...document.querySelectorAll('.about-menu[open],.draft-menu[open]')].at(-1);if(open){open.open=false;open.querySelector('summary').focus()}else if(!team.hidden&&!$('office-panel').hidden)showTeam(false,true)}});
document.addEventListener('click',e=>{for(const menu of document.querySelectorAll('.about-menu[open],.draft-menu[open]'))if(!menu.contains(e.target))menu.open=false});
const hint=$('scene-hint'),hideHint=()=>hint.classList.add('is-hidden');setTimeout(hideHint,4000);$('viewport').addEventListener('pointerdown',hideHint,{once:true});$('viewport').addEventListener('wheel',hideHint,{once:true,passive:true});
const indicator=$('project-indicator');function updateIndicator(){const v=indicator.textContent;if(v==='Đã lưu trên trình duyệt')indicator.textContent='Lưu cục bộ';indicator.dataset.error=String(v.startsWith('Không lưu'))}
new MutationObserver(updateIndicator).observe(indicator,{childList:true,characterData:true,subtree:true});updateIndicator();
const projectList=$('project-list');$('projects-toggle').addEventListener('click',()=>{projectList.hidden=!projectList.hidden;$('projects-toggle').setAttribute('aria-expanded',String(!projectList.hidden));$('projects-toggle').textContent=projectList.hidden?'+':'−';$('projects-toggle').setAttribute('aria-label',projectList.hidden?'Mở danh sách dự án':'Thu gọn danh sách dự án')});
const kind=$('kind'),cards=$('kind-cards');cards.hidden=false;kind.hidden=true;
function syncKind(){for(const b of cards.querySelectorAll('button')){b.setAttribute('aria-pressed',String(b.dataset.kind===kind.value));b.disabled=kind.disabled}}
for(const b of cards.querySelectorAll('button'))b.addEventListener('click',()=>{kind.value=b.dataset.kind;kind.dispatchEvent(new Event('input',{bubbles:true}));syncKind()});
kind.addEventListener('input',syncKind);new MutationObserver(syncKind).observe(kind,{attributes:true,attributeFilter:['disabled']});
const draft=$('draft'),preview=$('draft-preview'),wrap=$('draft-edit-wrap');let editing=false,lastDraft=null;
// Safe DOM text nodes; no HTML interpretation, no automatic URL requests.
function inline(el,s){const re=/(\*\*[^*\n]+\*\*|\x60[^\x60]+\x60|\*[^*\n]+\*)/g;let pos=0;for(const m of s.matchAll(re)){el.append(document.createTextNode(s.slice(pos,m.index)));const x=document.createElement(m[0].startsWith('**')?'strong':m[0].charCodeAt(0)===96?'code':'em');x.textContent=m[0].startsWith('**')?m[0].slice(2,-2):m[0].slice(1,-1);el.append(x);pos=m.index+m[0].length}el.append(document.createTextNode(s.slice(pos)))}
function renderMarkdown(value){if(value===lastDraft)return;lastDraft=value;preview.replaceChildren();if(!value.trim()){const e=document.createElement('div');e.className='empty-draft';const title=document.createElement('strong'),hint=document.createElement('p');title.textContent='Chưa có bản thảo';hint.textContent='Thêm tài liệu rồi chạy quy trình biên tập, hoặc viết trực tiếp bằng Markdown.';e.append(title,hint);preview.append(e);return}
 let list=null,code=null,quote=null;for(const line of value.split(/\r?\n/)){if(/^ *\x60{3}/.test(line)){if(code){code=null}else{const pre=document.createElement('pre');code=document.createElement('code');pre.append(code);preview.append(pre)}list=null;quote=null;continue}if(code){code.append(document.createTextNode(line+'\n'));continue}if(!line.trim()){list=null;quote=null;continue}
 const item=line.match(/^\s*([-+*]|\d+[.)])\s+(.+)$/);if(item){quote=null;const tag=/^\d/.test(item[1])?'ol':'ul';if(!list||list.tagName.toLowerCase()!==tag){list=document.createElement(tag);preview.append(list)}const li=document.createElement('li');inline(li,item[2]);list.append(li);continue}list=null;
 if(line.startsWith('>')){if(!quote){quote=document.createElement('blockquote');preview.append(quote)}const p=document.createElement('p');inline(p,line.replace(/^>\s?/,''));quote.append(p);continue}quote=null;
 const m=line.match(/^(#{1,6})\s+(.+)$/);const e=document.createElement(m?'h'+Math.min(m[1].length,3):'p');inline(e,m?m[2]:line);preview.append(e)
 }}
function showEditor(edit){editing=edit;wrap.hidden=!edit;preview.hidden=edit;$('draft-read').setAttribute('aria-pressed',String(!edit));$('draft-edit').setAttribute('aria-pressed',String(edit));if(!edit&&!$('writing-panel').hidden)renderMarkdown(draft.value)}
$('draft-read').addEventListener('click',()=>showEditor(false));$('draft-edit').addEventListener('click',()=>{showEditor(true);draft.focus()});
function sync(){syncKind();if(!editing&&!$('writing-panel').hidden)renderMarkdown(draft.value)}
let syncQueued=false;function queueSync(){if(syncQueued)return;syncQueued=true;requestAnimationFrame(()=>{syncQueued=false;sync()})}
draft.addEventListener('input',queueSync);for(const id of ['editor-title','editor-status','review-status','editor-events','project-list'])new MutationObserver(queueSync).observe($(id),{childList:true,characterData:true,subtree:true});
$('new-project').addEventListener('click',()=>{showEditor(false);sync()});
$('delete-project').addEventListener('click',()=>{
 const menu=document.querySelector('.draft-menu'), trigger=menu.querySelector('summary'), wasOpen=menu.open;
 menu.open=false;showEditor(false);sync();
 // The native confirmation returned focus to its action, which just became hidden.
 if(wasOpen)trigger.focus();
});
$('project-list').addEventListener('click',()=>{showEditor(false);sync()});$('writing-tab').addEventListener('click',()=>requestAnimationFrame(()=>setTimeout(()=>{if(!$('writing-panel').hidden)sync()},0)));
sync();showEditor(false);
