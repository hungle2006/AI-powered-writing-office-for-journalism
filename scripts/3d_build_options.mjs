/** Shared candidate/audit policy. The deployed scheduler remains a separate module. */
export const runtimeModule='./runtime-performance.mjs?v=2';
export function candidateOptions(root){
 return {absWorkingDir:root,entryPoints:['web/studio-natural/app.mjs'],bundle:true,
  format:'esm',target:'es2022',minify:true,write:false,metafile:true,outfile:'app.mjs',logLevel:'silent',
  plugins:[{name:'shared-runtime-scheduler',setup(build){
   build.onResolve({filter:/runtime-performance\.mjs$/},()=>({path:runtimeModule,external:true}));
   build.onResolve({filter:/office-harness-motion\.mjs$/},()=>({path:'./office-harness-motion.mjs?v=1',external:true}));
  }}]};
}
