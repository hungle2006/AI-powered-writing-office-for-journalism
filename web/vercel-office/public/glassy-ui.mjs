const $=id=>document.getElementById(id);
const now=new Date();
$('dashboard-date').textContent=new Intl.DateTimeFormat('vi-VN',{day:'numeric',month:'long',year:'numeric'}).format(now);
$('calendar-day').textContent=String(now.getDate()).padStart(2,'0');
$('calendar-weekday').textContent=new Intl.DateTimeFormat('vi-VN',{weekday:'long'}).format(now);
$('calendar-month').textContent=new Intl.DateTimeFormat('vi-VN',{month:'long',year:'numeric'}).format(now);
$('calendar-week').replaceChildren();
for(let i=-3;i<=3;i++){const day=new Date(now);day.setDate(now.getDate()+i);const el=document.createElement('span');const label=document.createElement('small');label.textContent=['CN','T2','T3','T4','T5','T6','T7'][day.getDay()];const num=document.createElement('b');num.textContent=day.getDate();el.append(label,num);if(i===0){el.className='is-today';el.setAttribute('aria-current','date')} $('calendar-week').append(el)}
$('dashboard-write').onclick=()=>{$('writing-tab').click();$('topic').focus()};
$('dashboard-explore').onclick=()=>document.querySelector('.stage').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'instant':'smooth',block:'start'});
function stats(){try{const data=JSON.parse(localStorage.getItem('ai-office-projects-v018')||'[]');const projects=Array.isArray(data)?data:[];$('stat-drafts').textContent=projects.filter(p=>p.topic?.trim()||p.draft?.trim()).length;$('stat-sources').textContent=projects.reduce((n,p)=>n+(Array.isArray(p.sources)?p.sources.filter(s=>s.title?.trim()||s.text?.trim()).length:0),0);$('stat-approved').textContent=projects.filter(p=>p.status==='approved').length}catch{for(const id of ['stat-drafts','stat-sources','stat-approved'])$(id).textContent='—'}}
stats();new MutationObserver(stats).observe($('project-list'),{childList:true});new MutationObserver(stats).observe($('review-status'),{childList:true});window.addEventListener('storage',stats);
for(const id of ['office-tab','writing-tab'])$(id).addEventListener('click',()=>window.scrollTo({top:0,behavior:'instant'}));
$('dashboard-write').onclick=()=>{$('writing-tab').click();$('topic').focus({preventScroll:true})};
$('view-replay').addEventListener('click',()=>requestAnimationFrame(()=>document.querySelector('.stage').scrollIntoView({block:'start',behavior:'instant'})));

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
  $('dashboard-write').addEventListener('click',()=>{selectPane('prepare');if(mobile.matches)$('topic').focus({preventScroll:true})});
  $('new-project').addEventListener('click',()=>{if(mobile.matches){selectPane('prepare');$('topic').focus({preventScroll:true})}});
  $('writing-tab').addEventListener('click',()=>{if(mobile.matches&&!compactShell.dataset.compactPane)selectPane('prepare')});
  $('project-list').addEventListener('click',e=>{if(mobile.matches&&e.target.closest('.project-entry')){selectPane('prepare');$('topic').focus({preventScroll:true})}});
}
$('viewport').tabIndex=-1;
$('dashboard-explore').onclick=()=>{$('viewport').focus({preventScroll:true})};

// V24 dashboard: dedicated top navigation, no changes to existing engine tab handlers.
const v24nav=document.querySelector('.workspace-nav');
if(v24nav){
 const overview=document.createElement('button');overview.id='dashboard-tab';overview.type='button';overview.textContent='Tổng quan';overview.setAttribute('aria-pressed','false');overview.setAttribute('aria-controls','office-panel');v24nav.prepend(overview);
 const office=$('office-tab'),writing=$('writing-tab');
 function regular(){delete document.body.dataset.v24View;overview.setAttribute('aria-pressed','false');requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')))}
 office.addEventListener('click',regular);writing.addEventListener('click',regular);
 function dashboard(){office.click();document.body.dataset.v24View='dashboard';office.setAttribute('aria-pressed','false');writing.setAttribute('aria-pressed','false');overview.setAttribute('aria-pressed','true');stats()}
 overview.addEventListener('click',dashboard);
 $('dashboard-explore').onclick=()=>{office.click();requestAnimationFrame(()=>$('viewport').focus({preventScroll:true}))};
 // Existing office remains the default; the full dashboard is a separate explicit view.
}

// Mobile context panel: genuine scene metadata and a shortcut to the existing team drawer.
const mobileStage=document.querySelector('#office-panel>.stage');
if(mobileStage&&!mobileStage.querySelector('.mobile-scene-info')){
 const info=document.createElement('div');
 info.className='mobile-scene-info';
 info.innerHTML='<span class="mobile-scene-label">KHÔNG GIAN LÀM VIỆC</span><div class="mobile-scene-row"><div class="mobile-scene-stats"><span><strong>12</strong>Thành viên</span><span><strong>6</strong>Khu vực</span></div><button type="button" id="mobile-team-open" aria-controls="team-drawer">Xem đội ngũ</button></div><p class="mobile-gesture-hint">Kéo để xoay · Chụm hai ngón tay để thu phóng</p>';
 mobileStage.append(info);
 $('mobile-team-open').addEventListener('click',()=>{if($('team-toggle').getAttribute('aria-expanded')!=='true')$('team-toggle').click()});
}

// V28.0 entry point, separate from renderer tabs.
if(v24nav){const b=document.createElement('button');b.type='button';b.id='agent-tab';b.textContent='Agent';b.onclick=()=>location.href='./agent.html';v24nav.append(b)}

// Presentation-only refinements. Existing workflow and 3D controls stay mounted.
const polishText=(selector,text)=>{const el=document.querySelector(selector);if(el)el.textContent=text;};
polishText('.campus-label h2','Không gian biên tập');
polishText('.campus-label p','12 nhân sự · 6 khu vực');
polishText('.dashboard-heading h2','Hôm nay, bạn muốn viết gì?');
polishText('.dashboard-heading>div>p:not(.eyebrow)','');
polishText('.welcome-card>div>p','Phát triển ý tưởng cùng đội ngũ biên tập của bạn.');
polishText('#scene-hint','Kéo để xoay · Cuộn để thu phóng');
const requestedView=location.hash.slice(1);
if(requestedView==='dashboard')document.getElementById('dashboard-tab')?.click();
if(requestedView==='writing')document.getElementById('writing-tab')?.click();
window.addEventListener('hashchange',()=>{
 if(location.hash==='#dashboard')document.getElementById('dashboard-tab')?.click();
 if(location.hash==='#writing')document.getElementById('writing-tab')?.click();
});

// One scroll owner for preparation fields; keep the run action visible.
const preparePane=document.querySelector('.prepare-pane');
if(preparePane&&!preparePane.querySelector('.prepare-fields')){
 const fields=document.createElement('div');fields.className='prepare-fields';
 const action=preparePane.querySelector('.prepare-action');
 for(const child of [...preparePane.children]){
  if(child===action||child.id==='editor-status')continue;
  fields.append(child);
 }
 preparePane.prepend(fields);
 const note=fields.querySelector('.source-note');
 if(note){note.title=note.textContent;note.textContent='URL chỉ dùng để ghi nguồn.';}
 document.getElementById('new-project')?.addEventListener('click',()=>{fields.scrollTop=0;});
 document.querySelector('.compact-editor-nav')?.addEventListener('click',()=>{fields.scrollTop=0;});
}
