/** Bounded write batching: flush pending edits on blur, navigation or actions. */
export function createDraftPersistence(write,{delay=180,schedule=setTimeout,cancel=clearTimeout}={}){
 let timer=null;
 const flush=()=>{if(timer!==null){cancel(timer);timer=null;write();return true}return false};
 return {mark(){if(timer===null)timer=schedule(()=>{timer=null;write()},delay)},flush,save(){if(!flush())write()},get pending(){return timer!==null}};
}
