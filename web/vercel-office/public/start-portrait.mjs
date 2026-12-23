// Reference-frame particle portrait. The raster is only a color/mask lookup:
// it is never drawn as a visible image. Every pose is addressed by a stable seed.
import {PORTRAIT_FRAMES,PORTRAIT_ROWS,PORTRAIT_TILE,PORTRAIT_DURATION,portraitRows} from './lumen-portrait-meta.mjs';
export {PORTRAIT_FRAMES,PORTRAIT_ROWS,PORTRAIT_TILE,PORTRAIT_DURATION,portraitRows};
export const PORTRAIT_NEUTRAL=.46;
const clamp=(x,min=0,max=1)=>Math.min(max,Math.max(min,x));
export function scrubPortrait(time,previousX,currentX,width){
 if(width<1024||!Number.isFinite(previousX)||!Number.isFinite(currentX))return time;
 return clamp(time+(currentX-previousX)/width*.8);
}
// Visor/head anchors in atlas UV units, from the fitted projected lens.
const FACE_RIG=[[0.47526, 0.25781, 0.17402], [0.48177, 0.25521, 0.17016], [0.48828, 0.2526, 0.16887], [0.49479, 0.25, 0.165], [0.51042, 0.2474, 0.16242], [0.52734, 0.2474, 0.15598], [0.54036, 0.2474, 0.14824], [0.53906, 0.2474, 0.14953], [0.53646, 0.2474, 0.14953], [0.54557, 0.24479, 0.15855], [0.55729, 0.24219, 0.165], [0.5638, 0.24219, 0.16887], [0.56641, 0.23958, 0.16887], [0.56771, 0.23958, 0.17016], [0.56901, 0.23958, 0.17145], [0.57031, 0.23958, 0.17273]];
export function portraitRig(time){
 const f=clamp(time)*(PORTRAIT_FRAMES-1),a=Math.floor(f),b=Math.min(a+1,PORTRAIT_FRAMES-1),t=f-a;
 return FACE_RIG[a].map((x,i)=>x+(FACE_RIG[b][i]-x)*t);
}
// An absolute viewport target: the same mouse location always gives the same pose.
export function portraitLookAt(x,y,width,height,eyeX,eyeY){
 if(width<1024||height<=0)return {time:PORTRAIT_NEUTRAL,yaw:-.22,pitch:0};
 const ax=clamp(eyeX,width*.38,width*.82),ay=clamp(eyeY,height*.18,height*.60);
 const nx=x<ax?(x-ax)/ax:(x-ax)/(width-ax);
 const ny=y<ay?(y-ay)/ay:(y-ay)/(height-ay);
 const yaw=clamp(nx,-1,1),pitch=clamp(ny,-1,1);
 return {time:clamp(PORTRAIT_NEUTRAL+yaw*(yaw<0?PORTRAIT_NEUTRAL:1-PORTRAIT_NEUTRAL)),yaw:yaw*.64,pitch:pitch*.36};
}
// Shared CPU/GPU projected pitch: rotate the front of the head around the
// fitted eye-line, with a continuous falloff into the neck and fixed shoulders.
export function portraitPitch(uv,pitch,rig){
 const [cx,cy,r]=rig, q=clamp((uv[0]-cx)/r,-1,1);
 const z=.135*Math.sqrt(Math.max(0,1-q*q));
 const k=clamp((.59-uv[1])/.19),weight=k*k*(3-2*k);
 const v=uv[1]-cy;
 return [cx+(uv[0]-cx)*(1+Math.sin(pitch)*v*.55*weight),uv[1]+weight*(v*(Math.cos(pitch)-1)+z*Math.sin(pitch))];
}
let portraitPromise;
export function loadPortrait(){
 if(!portraitPromise)portraitPromise=new Promise((resolve,reject)=>{
  const image=new Image();image.onload=()=>resolve({image,rows:portraitRows()});image.onerror=()=>{portraitPromise=null;reject(new Error('Portrait atlas unavailable'))};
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
