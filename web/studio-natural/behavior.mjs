// Deterministic, role-specific secondary action scheduler. No invented AI status.
// Actions describe visual behavior only; the underlying contact-tested work clip
// is preserved. Only head/neck rotations are layered; arms, feet, root stay baked.
const PI=Math.PI;
const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
export const ease=x=>{x=clamp(x);return x*x*(3-2*x)};
const pulse=x=>Math.sin(PI*clamp(x))**2;
export const SCHEDULES=Object.freeze({
 atlas:['explain','listen','acknowledge','scan','explain','rest'],
 sofia:['focus','read','think','read','scan','rest'],
 leo:['focus','scan','think','focus','acknowledge','rest'],
 oliver:['read','focus','think','read','acknowledge','rest'],
 mia:['focus','think','read','focus','scan','rest'],
 noah:['read','focus','think','focus','read','rest'],
 eva:['read','scan','think','focus','acknowledge','rest'],
 emma:['listen','think','acknowledge','explain','listen','rest'],
 kai:['listen','scan','think','explain','acknowledge','rest'],
 luna:['focus','scan','think','focus','read','rest'],
 hugo:['scan','focus','think','read','acknowledge','rest'],
 iris:['listen','explain','scan','acknowledge','listen','rest']
});
const DUR={focus:7.4,read:5.3,think:3.8,scan:3.6,rest:3.2,listen:5.4,explain:5.8,acknowledge:2.4};
const LABELS={focus:'Tập trung',read:'Quan sát tài liệu',think:'Suy nghĩ',scan:'Quan sát',rest:'Thư giãn',listen:'Lắng nghe',explain:'Trao đổi',acknowledge:'Gật đầu'};
export function seed(id){return [...id].reduce((a,c)=>(a*31+c.charCodeAt(0))>>>0,2166136261)>>>0}
export function sampleBehavior(id,t,standing,active=false){
 const seq=SCHEDULES[id]||SCHEDULES.mia,n=seed(id),speed=.92+(n%19)/100;
 const durations=seq.map((s,i)=>DUR[s]*(.91+((n>>>((i%4)*5))%17)/100));
 const total=durations.reduce((a,b)=>a+b,0);
 let elapsed=((t*speed+(n%230)/10)%total+total)%total,index=0;
 while(index<seq.length-1&&elapsed>=durations[index])elapsed-=durations[index++];
 const state=seq[index],u=elapsed/durations[index],a=pulse(u);
 const sign=(n%2?1:-1),breathe=Math.sin((t+(n%90)/17)*2*PI/4.4);
 let yaw=0,pitch=0,roll=0,pace=1;
 // All deviations are relative to the existing evaluated pose, with a
 // zero-valued envelope at action boundaries. Contact IK is not overwritten.
 switch(state){
 case 'focus':pitch=-2.2*a; yaw=.9*sign*a*Math.sin(2*PI*u);pace=.95;break;
 case 'read':pitch=-4*a; yaw=2.4*sign*a*Math.sin(2*PI*u);pace=.7;break;
 case 'think':pitch=2*a;roll=2.8*sign*a;yaw=3.5*sign*a;pace=.2;break;
 case 'scan':yaw=6*sign*a*Math.sin(2*PI*u-.4);pitch=.9*a;pace=.45;break;
 case 'listen':yaw=4*sign*a;roll=2.4*sign*a;pitch=-1.3*a;pace=.23;break;
 case 'explain':yaw=3.8*sign*a*Math.sin(2*PI*u);pitch=1.8*a*Math.sin(2*PI*u);pace=1;break;
 case 'acknowledge':pitch=-5*a*(.6+.4*Math.cos(4*PI*u));pace=.3;break;
 case 'rest':pitch=.8*a;roll=.9*sign*a;pace=.10;break;
 }
 if(!standing){yaw*=.75;roll*=.65}
 // Breathing expressed as a tiny head movement; no fake chest deformation.
 pitch+=.35*breathe;roll+=.12*breathe;
 const ramp=ease(Math.min(u,1-u)*5);
 return {state,label:LABELS[state],yaw,pitch,roll,pace:1+(pace-1)*ramp,active,phase:u};
}
// Independent blink timing and expression values for assets that actually have
// validated Face* morphs. No visibility toggles or material hacks.
export const FACE_UNITS=['FaceBlinkL','FaceBlinkR','FaceBrowL','FaceBrowR','FaceSmile','FacePress','FaceGazeL','FaceGazeR','FaceGazeUp','FaceGazeDown'];
export function faceValues(id,t,behavior){
 const n=seed(id),period=3.7+(n%29)/10,x=((t+(n%191)/37)%period+period)%period;
 const blink=x<.075?ease(x/.075):x<.11?1:x<.25?1-ease((x-.11)/.14):0;
 const a=pulse(behavior.phase),talk=behavior.state==='explain'||behavior.state==='acknowledge',focused=['read','focus','think'].includes(behavior.state);
 const g=Math.sin(t*.53+n%17)*.22;
 return {FaceBlinkL:blink,FaceBlinkR:blink,FaceBrowL:focused?.12*a:talk?.20*a:0,FaceBrowR:focused?.10*a:talk?.17*a:0,FaceSmile:talk?.27*a:.025,FacePress:focused?.12*a:0,FaceGazeL:Math.max(0,g),FaceGazeR:Math.max(0,-g),FaceGazeUp:behavior.state==='think'?.18*a:0,FaceGazeDown:focused?.42*a:0};
}
export function bindFace(root){
 const bindings=[],names=new Set();root.traverse(o=>{if(!o.morphTargetDictionary||!o.morphTargetInfluences)return;for(const n of FACE_UNITS){const i=o.morphTargetDictionary[n];if(Number.isInteger(i)){bindings.push({o,i,n});names.add(n)}}});
 return {count:names.size,apply(v){for(const {o,i,n} of bindings)o.morphTargetInfluences[i]=clamp(v[n]||0)}};
}
