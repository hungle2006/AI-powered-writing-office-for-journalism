/** Rebuild authoring in memory and report drift; never replace pinned public files. */
import {build,version as esbuildVersion} from 'esbuild';
import {createHash} from 'node:crypto';
import {readFile,realpath,mkdir,writeFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {dirname,relative,resolve,sep} from 'node:path';
import {fileURLToPath} from 'node:url';
import {candidateOptions} from './3d_build_options.mjs';

const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const args=process.argv.slice(2);
let output=null,strict=false;
for(let i=0;i<args.length;i++){
 if(args[i]==='--strict')strict=true;
 else if(args[i]==='--output'&&args[i+1])output=resolve(args[++i]);
 else throw Error('Usage: node scripts/audit_3d_build.mjs [--strict] [--output report.json]');
}
const manifestPath='web/vercel-office/public/agents.json';
const pinnedPath='web/vercel-office/public/app.mjs';
const [pinned,manifest,lock,packageBytes]=await Promise.all(
 [pinnedPath,manifestPath,'package-lock.json','package.json'].map(path=>readFile(resolve(root,path))));
if(JSON.parse(packageBytes).devDependencies.esbuild!==esbuildVersion)
 throw Error('Install the exact esbuild version from package-lock.json before auditing');
const agents=JSON.parse(manifest).agents;
const canonical=['atlas','sofia','leo','oliver','mia','noah','eva','emma','kai','luna','hugo','iris'];
if(agents.length!==12||new Set(agents.map(a=>a.id)).size!==12||canonical.some(id=>!agents.some(a=>a.id===id)))
 throw Error('Canonical twelve-agent manifest is incomplete');
const options=candidateOptions(root);
const first=await build(options),second=await build(options);
const candidate=first.outputFiles[0].contents;
if(sha(candidate)!==sha(second.outputFiles[0].contents))throw Error('Authoring build is not byte reproducible');
const inputs=[];
for(const path of Object.keys(first.metafile.inputs).sort()){
 const bytes=await readFile(resolve(root,path));
 if(!path.startsWith('node_modules/')){
  execFileSync('git',['ls-files','--error-unmatch','--',path],{cwd:root,stdio:'pipe'});
 }
 inputs.push({path,bytes:bytes.length,sha256:sha(bytes)});
}
const source=(await readFile(resolve(root,'web/studio-natural/app.mjs'))).toString();
const cameraSource=(await readFile(resolve(root,'web/studio-natural/room-camera.mjs'))).toString();
const runtime=pinned.toString();
const externalRuntimePath='web/vercel-office/public/runtime-performance.mjs';
const features=[
 {name:'bounds camera helpers',authoring:/function roomCameraFrame\(/.test(cameraSource)&&/function fitOfficeCamera\(/.test(cameraSource),pinned:/function roomCameraFrame\(/.test(runtime)&&/function fitOfficeCamera\(/.test(runtime)},
 {name:'transparent scene background',authoring:/scene\.background\s*=\s*null/.test(source),pinned:/En\.background=null/.test(runtime)},
 {name:'transparent renderer',authoring:/alpha\s*:\s*true/.test(source),pinned:/alpha:!0,powerPreference/.test(runtime)},
 {name:'CSS day/night stage state',authoring:/dataset\.night\s*=/.test(source),pinned:/\.dataset\.night=String/.test(runtime)},
 {name:'runtime scheduler kept external',authoring:first.metafile.outputs['app.mjs'].imports.some(i=>i.external&&i.path.includes('runtime-performance.mjs')),pinned:/from ['"]\.\/runtime-performance\.mjs\?v=2['"]/.test(runtime)},
];
// These are textual drift indicators, not an equivalence checker or render test.
const report={schema:'office.3d-source-audit.v1',
 commit:execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim(),
 scope:'Authoring build reproducibility and source drift only; no rendering, camera or visual-equivalence acceptance',
 toolchain:{node:process.version,esbuild:esbuildVersion,packageSha256:sha(packageBytes),lockSha256:sha(lock)},
 build:{entry:options.entryPoints[0],bundle:true,format:options.format,target:options.target,minify:true,write:false,
        twoBuildsIdentical:true,bytes:candidate.length,sha256:sha(candidate)},
 pinned:{path:pinnedPath,bytes:pinned.length,sha256:sha(pinned)},
 byteParity:sha(candidate)===sha(pinned),
 externalRuntimeModules:[{specifier:'./runtime-performance.mjs?v=2',path:externalRuntimePath,
  sha256:sha(await readFile(resolve(root,externalRuntimePath)))}],
 textualDriftIndicators:features,
 agents:{path:manifestPath,sha256:sha(manifest),identities:agents.map(a=>({id:a.id,node:a.node,asset:a.asset,animation:a.animation}))},
 inputs,
 releaseGate:'Do not replace public/app.mjs until source differences are reconciled and the candidate passes camera, day/night, twelve identities, rig and navigation rendering acceptance',
};
for(const [path,expected] of [[pinnedPath,pinned],[manifestPath,manifest]]){
 if(sha(await readFile(resolve(root,path)))!==sha(expected))throw Error('Pinned runtime or agent manifest changed during audit');
}
const json=JSON.stringify(report,null,2)+'\n';
if(output){
 if(!output.endsWith('.json'))throw Error('Audit output must be a new JSON report');
 const publicRoot=resolve(root,'web/vercel-office/public');
 if(output===publicRoot||output.startsWith(publicRoot+sep))throw Error('Audit output cannot target public assets');
 const parent=dirname(output);await mkdir(parent,{recursive:true});
 const destination=resolve(await realpath(parent),output.slice(parent.length+1));
 if(destination===publicRoot||destination.startsWith(publicRoot+sep))throw Error('Audit output cannot target public assets');
 await writeFile(destination,json,{flag:'wx'});
 process.stdout.write(`3D audit: reproducible=${report.build.twoBuildsIdentical}; byteParity=${report.byteParity}; report=${relative(root,destination)}\n`);
}else process.stdout.write(json);
if(strict&&!report.byteParity)process.exitCode=1;
