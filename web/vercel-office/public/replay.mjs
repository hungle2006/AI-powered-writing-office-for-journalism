// Replay recorded, successful workflow steps; never report simulated
// progress as a live LLM or execute work a second time.
export const ROLES=Object.freeze(['atlas','sofia','leo','oliver','mia','noah','eva','emma','kai','luna','hugo','iris']);
export function validateNotes(notes){
 if(!Array.isArray(notes)||notes.length!==ROLES.length)return null;
 if(!notes.every((n,i)=>n?.agent===ROLES[i]&&n.status==='completed'&&typeof n.message==='string'))return null;
 return notes.map(n=>({agent:n.agent,status:n.status,message:n.message}));
}
export class Replay {
 constructor(seconds=3){if(!Number.isFinite(seconds)||seconds<=0)throw Error('Invalid step duration');this.seconds=seconds;this.notes=[];this.reset();}
 setNotes(notes){this.notes=validateNotes(notes)||[];this.reset();return this.notes.length>0;}
 reset(){this.elapsed=0;this.running=false;this.started=false;}
 start(){if(!this.notes.length)return false;this.elapsed=0;this.started=true;this.running=true;return true;}
 pause(){this.running=false;}
 resume(){if(this.started&&this.elapsed<this.total)this.running=true;}
 get total(){return this.notes.length*this.seconds;}
 tick(dt){if(this.running&&Number.isFinite(dt)&&dt>0){this.elapsed=Math.min(this.total,this.elapsed+dt);if(this.elapsed===this.total)this.running=false;}return this.snapshot();}
 snapshot(){const index=this.started?Math.min(this.notes.length,Math.floor(this.elapsed/this.seconds)):0;return {started:this.started,running:this.running,done:this.started&&index===this.notes.length,index,total:this.notes.length,active:this.started?this.notes[index]?.agent:null,note:this.started?this.notes[index]?.message:null,progress:this.total?this.elapsed/this.total:0,completed:this.started?this.notes.slice(0,index).map(x=>x.agent):[]};}
}
export function dampRate(current,target,dt){return target+(current-target)*Math.exp(-Math.max(0,dt)*7);}
