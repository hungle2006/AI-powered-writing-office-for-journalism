/** Start the heavy WebGL module only when the office is requested. */
import {officeVisible,waitForNavIdle} from './runtime-performance.mjs?v=2';
const $=id=>document.getElementById(id);
let pending=null,loaded=false,replayRequested=false,scheduled=false;
const panel=$('office-panel');
async function start(){
 await waitForNavIdle();
 scheduled=false;
 if(!officeVisible(panel,document.body)||pending||loaded)return;
 pending=import('./app.mjs?v=office-dock-minimal-1').then(()=>{
  loaded=true;
  if(replayRequested){replayRequested=false;$('replay-start').click()}
 }).catch(error=>{
  pending=null;
  const text=$('loading-text');text.textContent='Không mở được không gian 3D. Bạn vẫn có thể dùng Bàn biên tập.';
  $('status').dataset.state='error';$('retry').hidden=false;$('retry').onclick=()=>location.reload();
  console.error('Office module failed',error);
 });
}
function schedule(){
 if(scheduled||loaded||pending||!officeVisible(panel,document.body))return;
 scheduled=true;
 // Let the new view paint before starting the expensive WebGL import.
 requestAnimationFrame(()=>setTimeout(start,0));
}
const observer=new MutationObserver(schedule);observer.observe(panel,{attributes:true,attributeFilter:['hidden']});observer.observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});
window.addEventListener('office-view',schedule);document.addEventListener('visibilitychange',schedule);
$('view-replay').addEventListener('click',()=>{if(!loaded){replayRequested=true;schedule()}});
schedule();
