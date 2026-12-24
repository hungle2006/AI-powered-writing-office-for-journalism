const $=id=>document.getElementById(id);
function renderDate(){const now=new Date();$('dashboard-date').textContent=new Intl.DateTimeFormat('vi-VN',{day:'numeric',month:'long',year:'numeric'}).format(now);$('calendar-day').textContent=String(now.getDate()).padStart(2,'0');$('calendar-weekday').textContent=new Intl.DateTimeFormat('vi-VN',{weekday:'long'}).format(now);$('calendar-month').textContent=new Intl.DateTimeFormat('vi-VN',{month:'long',year:'numeric'}).format(now);$('calendar-week').replaceChildren();for(let i=-3;i<=3;i++){const day=new Date(now);day.setDate(now.getDate()+i);const el=document.createElement('span');const label=document.createElement('small');label.textContent=['CN','T2','T3','T4','T5','T6','T7'][day.getDay()];const num=document.createElement('b');num.textContent=day.getDate();el.append(label,num);if(i===0){el.className='is-today';el.setAttribute('aria-current','date')} $('calendar-week').append(el)}}
renderDate();document.addEventListener('visibilitychange',()=>{if(!document.hidden)renderDate()});
function showEmptyProjectAction(){const link=$('dashboard-empty-cta'),empty=$('stat-drafts').textContent==='0';if(link)link.hidden=!empty;document.querySelector('.dashboard-stats')?.toggleAttribute('data-empty',empty)}
function stats(){try{const data=JSON.parse(localStorage.getItem('ai-office-projects-v018')||'[]');const projects=Array.isArray(data)?data:[];$('stat-drafts').textContent=projects.filter(p=>p.topic?.trim()||p.draft?.trim()).length;$('stat-sources').textContent=projects.reduce((n,p)=>n+(Array.isArray(p.sources)?p.sources.filter(s=>s.title?.trim()||s.text?.trim()).length:0),0);$('stat-approved').textContent=projects.filter(p=>p.status==='approved').length}catch{for(const id of ['stat-drafts','stat-sources','stat-approved'])$(id).textContent='—'}finally{showEmptyProjectAction()}}
let statsQueued=false;function queueStats(){if(statsQueued||document.body.dataset.v24View!=='dashboard')return;statsQueued=true;requestAnimationFrame(()=>setTimeout(()=>{statsQueued=false;if(document.body.dataset.v24View==='dashboard')stats()},0))}
window.addEventListener('office-projects-saved',queueStats);window.addEventListener('storage',queueStats);
for(const id of ['office-tab','writing-tab'])$(id).addEventListener('click',()=>{if(window.scrollY!==0)window.scrollTo({top:0,behavior:'instant'})});
$('dashboard-write').onclick=()=>{$('writing-tab').click();$('topic').focus({preventScroll:true})};
$('view-replay').addEventListener('click',()=>requestAnimationFrame(()=>document.querySelector('.stage').scrollIntoView({block:'start',behavior:'instant'})));

// WebKit can send Home/End to the document rather than the focused scroll panel.
const dashboardPanel=$('office-panel');
dashboardPanel.addEventListener('keydown',event=>{
 if(event.target!==dashboardPanel||document.body.dataset.v24View!=='dashboard'||
    event.altKey||event.ctrlKey||event.metaKey||event.shiftKey)return;
 const {scrollHeight,clientHeight,scrollTop}=dashboardPanel;
 if(scrollHeight<=clientHeight)return;
 const page=Math.max(1,clientHeight-40);
 const destinations={PageUp:scrollTop-page,PageDown:scrollTop+page,Home:0,End:scrollHeight-clientHeight};
 if(!Object.hasOwn(destinations,event.key))return;
 event.preventDefault();
 dashboardPanel.scrollTo({top:destinations[event.key],behavior:'instant'});
});

// Responsive editor panes: mobile/tablet section navigation without changing the original workflow.
const compactShell=document.querySelector('.editor-shell');
if(compactShell){
  const sections=[['projects','Dự án'],['prepare','Chuẩn bị'],['draft','Bản thảo']];
  const nav=document.createElement('nav');
  nav.className='compact-editor-nav';nav.setAttribute('aria-label','Các phần của bàn biên tập');
  const mobile=matchMedia('(max-width: 1050px)');
  const panes={projects:$('project-sidebar'),prepare:compactShell.querySelector('.prepare-pane'),draft:compactShell.querySelector('.draft-pane')};
  for(const [name] of sections)if(!panes[name].id)panes[name].id='compact-'+name;
  function selectPane(name){
    compactShell.dataset.compactPane=name;
    if(mobile.matches){panes[name].scrollTop=0;panes[name].scrollLeft=0;}
    for(const b of nav.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.pane===name));
  }
  for(const [name,label] of sections){
    const b=document.createElement('button');b.type='button';b.textContent=label;b.dataset.pane=name;
    b.setAttribute('aria-controls',panes[name].id);b.addEventListener('click',()=>selectPane(name));nav.append(b);
  }
  compactShell.prepend(nav);selectPane('prepare');
  const draftMenu=panes.draft.querySelector('.draft-menu');
  mobile.addEventListener('change',event=>{
    if(!event.matches||$('writing-panel').hidden||!draftMenu.open||compactShell.dataset.compactPane==='draft')return;
    const focus=document.activeElement;
    // Crossing into compact layout must not hide an open menu in use.
    if(focus!==document.body&&!draftMenu.contains(focus))return;
    selectPane('draft');
    if(document.activeElement===document.body)draftMenu.querySelector('summary').focus();
  });
  $('dashboard-write').addEventListener('click',()=>{selectPane('prepare');if(mobile.matches)$('topic').focus({preventScroll:true})});
  for(const link of document.querySelectorAll('[data-desk-target]'))link.addEventListener('click',event=>{
    if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const target=$(link.dataset.deskTarget);
    if(!target)return;
    event.preventDefault();
    $('writing-tab').click();
    selectPane(target.id==='draft-read'?'draft':'prepare');
    requestAnimationFrame(()=>{
      // Follow the native control's state; a full source list disables adding another.
      const focus=target.disabled?$('topic'):target;
      focus.focus({preventScroll:true});
      focus.scrollIntoView({block:'nearest',behavior:'instant'});
    });
  });
  $('new-project').addEventListener('click',()=>{if(mobile.matches){selectPane('prepare');$('topic').focus({preventScroll:true})}});
  $('writing-tab').addEventListener('click',()=>{if(mobile.matches&&!compactShell.dataset.compactPane)selectPane('prepare')});
  $('project-list').addEventListener('click',e=>{if(mobile.matches&&e.target.closest('.project-entry')){selectPane('prepare');$('topic').focus({preventScroll:true})}});
}
$('viewport').tabIndex=-1;
$('dashboard-explore').onclick=()=>{$('viewport').focus({preventScroll:true})};

// V24 dashboard: dedicated top navigation, no changes to existing engine tab handlers.
const v24nav=document.querySelector('.workspace-nav');
if(v24nav){
 const overview=document.createElement('button');overview.id='dashboard-tab';overview.type='button';overview.textContent='Tổng quan';overview.setAttribute('aria-pressed',String(document.body.dataset.v24View==='dashboard'));overview.setAttribute('aria-controls','office-panel');v24nav.prepend(overview);
 const office=$('office-tab');
 function dashboard(){window.dispatchEvent(new Event('office-select-dashboard'));if(window.scrollY!==0)window.scrollTo({top:0,behavior:'instant'});queueStats()}
 overview.addEventListener('click',dashboard);
 $('dashboard-explore').onclick=()=>{office.click();requestAnimationFrame(()=>$('viewport').focus({preventScroll:true}))};
 // Dashboard is the lightweight default; WebGL starts only by explicit selection.
}

// Mobile context panel: genuine scene metadata and a shortcut to the existing team drawer.
const mobileStage=document.querySelector('#office-panel>.stage');
if(mobileStage&&!mobileStage.querySelector('.mobile-scene-info')){
 const info=document.createElement('div');
 info.className='mobile-scene-info';
 info.innerHTML='<div class="mobile-scene-row"><div class="mobile-scene-stats"><span><strong>12</strong>Thành viên</span><span><strong>6</strong>Khu vực</span></div></div><p class="mobile-gesture-hint">Kéo để xoay · Chụm hai ngón tay để thu phóng</p>';
 mobileStage.append(info);
}

// V28.0 entry point, separate from renderer tabs.
if(v24nav){const b=document.createElement('button');b.type='button';b.id='agent-tab';b.textContent='Agent';b.onclick=()=>location.href='./agent.html';v24nav.insertBefore(b,$('hybrid-tab'))}

// Presentation-only refinements. Existing workflow and 3D controls stay mounted.
const polishText=(selector,text)=>{const el=document.querySelector(selector);if(el)el.textContent=text;};
polishText('.campus-label h2','Không gian biên tập');
polishText('.campus-label p','12 nhân sự · 6 khu vực');
polishText('.dashboard-heading h2','Hôm nay, bạn muốn viết gì?');
polishText('.dashboard-heading>div>p:not(.eyebrow)','');
polishText('.welcome-card>div>p','Phát triển ý tưởng cùng đội ngũ biên tập của bạn.');
polishText('#scene-hint','Kéo để xoay · Cuộn để thu phóng');
let restoringView=false;
function selectRequestedView(){
 const view=location.hash.slice(1);
 const tab=view==='office'?'office-tab':view==='writing'?'writing-tab':view==='dashboard'||!view?'dashboard-tab':null;
 if(!tab)return;
 // Direct links and browser history already own their entry; rendering must not add another.
 restoringView=true;
 try{$(tab)?.click()}finally{restoringView=false}
}
window.addEventListener('office-view-changed',({detail:view})=>{
 if(!restoringView&&location.hash!=='#'+view)history.pushState(history.state,'','#'+view);
});
selectRequestedView();
window.addEventListener('hashchange',selectRequestedView);

// Keep the first-paint preparation field wrapper and reset any supported scroll owner.
const preparePane=document.querySelector('.prepare-pane');
const prepareFields=preparePane?.querySelector('.prepare-fields');
if(prepareFields){
  const reset=()=>{preparePane.scrollTop=0;prepareFields.scrollTop=0};
  $('new-project')?.addEventListener('click',reset);
  document.querySelector('.compact-editor-nav')?.addEventListener('click',reset);
}
