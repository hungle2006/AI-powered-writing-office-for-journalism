/** Prepare an unaccepted candidate outside public; serving it in QA never repins assets. */
import {build} from 'esbuild';
import {createHash} from 'node:crypto';
import {mkdir,writeFile,readFile,realpath,rename,rm} from 'node:fs/promises';
import {dirname,resolve,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {candidateOptions} from './3d_build_options.mjs';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const pinned=resolve(root,'web/vercel-office/public/app.mjs');
const before=await readFile(pinned);
const result=await build(candidateOptions(root));
const candidate=result.outputFiles[0].contents;
const directory=resolve(root,'build/authoring');await mkdir(directory,{recursive:true});
const actualDirectory=await realpath(directory),publicDirectory=await realpath(resolve(root,'web/vercel-office/public'));
if(actualDirectory===publicDirectory||actualDirectory.startsWith(publicDirectory+sep))throw Error('Candidate output cannot resolve to public assets');
async function replaceCandidate(name,bytes){
 const target=resolve(actualDirectory,name),temporary=target+`.tmp-${process.pid}`;
 await writeFile(temporary,bytes,{flag:'wx'});
 // Renaming replaces a stale output link rather than following it into public.
 try{await rename(temporary,target)}finally{await rm(temporary,{force:true})}
}
await replaceCandidate('app.mjs',candidate);
await replaceCandidate('metafile.json',JSON.stringify(result.metafile,null,2)+'\n');
if(!before.equals(await readFile(pinned)))throw Error('Pinned renderer changed during candidate build');
console.log(JSON.stringify({candidate:'build/authoring/app.mjs',bytes:candidate.length,
 sha256:createHash('sha256').update(candidate).digest('hex'),
 pinnedUnchanged:true,acceptedForRelease:false}));
