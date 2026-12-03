// Local responsive navigation only; no file content or network access.
const root=document.body;
const tabs=[...document.querySelectorAll('[data-desk-tab]')];
const panels=[...document.querySelectorAll('[data-desk-panel]')];
const narrow=matchMedia('(max-width:1023px)');
let selected='files';
function render(focus=false){
 for(const tab of tabs){const active=tab.dataset.deskTab===selected;tab.setAttribute('aria-selected',String(active));tab.tabIndex=active?0:-1;if(active&&focus)tab.focus();}
 for(const panel of panels)panel.hidden=narrow.matches&&panel.dataset.deskPanel!==selected;
}
function choose(key,focus=false){if(tabs.some(t=>t.dataset.deskTab===key)){selected=key;render(focus);}}
for(const tab of tabs){tab.addEventListener('click',()=>choose(tab.dataset.deskTab));tab.addEventListener('keydown',e=>{let i=tabs.indexOf(tab);if(e.key==='ArrowRight')i=(i+1)%tabs.length;else if(e.key==='ArrowLeft')i=(i+tabs.length-1)%tabs.length;else if(e.key==='Home')i=0;else if(e.key==='End')i=tabs.length-1;else return;e.preventDefault();choose(tabs[i].dataset.deskTab,true);});}
narrow.addEventListener('change',()=>render());
const status=document.getElementById('status');
const processed=document.getElementById('processed');
new MutationObserver(()=>{if(narrow.matches&&status.textContent.startsWith('Hoàn thành ')&&Number(processed.textContent)>0)choose('results');}).observe(status,{childList:true,characterData:true,subtree:true});
root.dataset.deskReady='true';render();
