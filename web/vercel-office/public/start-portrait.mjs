// Reference-frame particle portrait. The raster is only a color/mask lookup:
// it is never drawn as a visible image. Every pose is addressed by a stable seed.
import {PORTRAIT_FRAMES,PORTRAIT_ROWS,PORTRAIT_TILE,PORTRAIT_DURATION,portraitRows} from './lumen-portrait-meta.mjs';
export {PORTRAIT_FRAMES,PORTRAIT_ROWS,PORTRAIT_TILE,PORTRAIT_DURATION,portraitRows};
export const PORTRAIT_NEUTRAL=.40;
const clamp=(x,min=0,max=1)=>Math.min(max,Math.max(min,x));
export function scrubPortrait(time,previousX,currentX,width){
 if(width<1024||!Number.isFinite(previousX)||!Number.isFinite(currentX))return time;
 return clamp(time+(currentX-previousX)/width*.8);
}
let portraitPromise;
export function loadPortrait(){
 if(!portraitPromise)portraitPromise=new Promise((resolve,reject)=>{
  const image=new Image();image.onload=()=>resolve({image,rows:portraitRows()});image.onerror=()=>reject(new Error('Portrait atlas unavailable'));
  image.src=new URL('./lumen-portrait.webp',import.meta.url).href;
 });
 return portraitPromise;
}
// Same row-area quantile mapping for the accessible low-power CPU renderer.
export function portraitSample(rows,pose,u,v){
 const q=clamp(v)*PORTRAIT_ROWS-.5,i=Math.max(0,Math.min(PORTRAIT_ROWS-1,Math.floor(q))),j=Math.min(i+1,PORTRAIT_ROWS-1),t=clamp(q-i);
 const a=(pose*PORTRAIT_ROWS+i)*4,b=(pose*PORTRAIT_ROWS+j)*4;
 const lerp=(k)=>rows[a+k]+(rows[b+k]-rows[a+k])*t;
 const l=lerp(0),r=lerp(1);return [l+(r-l)*clamp(u),lerp(2)];
}
export function portraitColor(r,g,b){
 // Preserve contrast instead of making dark chrome uniformly blue.
 const hi=Math.max(r,g,b),gain=.92+.55*(1-hi);
 return [clamp((r+.025)*gain),clamp((g+.035)*gain),clamp((b+.10)*gain)];
}
