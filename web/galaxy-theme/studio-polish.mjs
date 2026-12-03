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
