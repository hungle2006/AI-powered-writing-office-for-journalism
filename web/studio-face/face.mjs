// Facial expression overlay: independent from body animation and identity morphs.
export const FACE_UNITS=['FaceBlinkL','FaceBlinkR','FaceBrowL','FaceBrowR','FaceSmile','FacePress','FaceGazeL','FaceGazeR','FaceGazeUp','FaceGazeDown'];
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),smooth=x=>{x=clamp(x);return x*x*(3-2*x)};
export function facialSample(t,phase,role,active){
 const local=t+phase,period=4.3+phase%2.7,elapsed=((local%period)+period)%period;
 // Fast closure, brief hold, slower reopening; agents are phase-staggered.
 const blink=elapsed<.075?smooth(elapsed/.075):elapsed<.105?1:elapsed<.235?1-smooth((elapsed-.105)/.13):0;
 const focus=role==='seated_work',w=active?1:.6;
 const gaze=Math.sin(local*.47+.4),small=Math.sin(local*.82+1.2);
 return {FaceBlinkL:blink,FaceBlinkR:blink,FaceBrowL:w*(focus?.13:.16+.12*Math.max(0,small)),FaceBrowR:w*(focus?.11:.14+.10*Math.max(0,small)),FaceSmile:focus?.04:.10+.14*w*Math.max(0,Math.sin(local*.64)),FacePress:focus?.13:.045,FaceGazeL:.38*Math.max(0,gaze),FaceGazeR:.38*Math.max(0,-gaze),FaceGazeDown:focus?.56:.16*Math.max(0,small),FaceGazeUp:focus?0:.18*Math.max(0,-small)};
}
export function bindFace(root){
 const bindings=[];const names=new Set();root.traverse(o=>{if(!o.morphTargetDictionary||!o.morphTargetInfluences)return;for(const n of FACE_UNITS){const i=o.morphTargetDictionary[n];if(Number.isInteger(i)){bindings.push({o,i,n});names.add(n)}}});
 return {count:names.size,apply(values){for(const {o,i,n} of bindings)o.morphTargetInfluences[i]=clamp(values[n]||0)}};
}
