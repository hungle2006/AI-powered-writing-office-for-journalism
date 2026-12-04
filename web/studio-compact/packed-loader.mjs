import {decodeZstdInWorker,waitForNavIdle} from '../vercel-office/public/runtime-performance.mjs';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {decompress as unzstd} from 'fzstd';
import {gunzipSync} from 'fflate';
const packed=url=>/\.(gz|zst)(?:\?|$)/i.test(url);
async function bytes(url){
 const response=await fetch(url);if(!response.ok)throw Error('Asset '+response.status+' '+url);
 const src=new Uint8Array(await response.arrayBuffer());
 if(/\.zst(?:\?|$)/i.test(url)){
  if(src[0]!==0x28||src[1]!==0xb5||src[2]!==0x2f||src[3]!==0xfd)throw Error('Invalid Zstandard asset '+url);
  return await decodeZstdInWorker(src,unzstd)
 }
 if(/\.gz(?:\?|$)/i.test(url)){
  if(src[0]!==0x1f||src[1]!==0x8b)throw Error('Invalid gzip asset '+url);
  if(typeof DecompressionStream==='function'){
   try{return new Uint8Array(await new Response(new Blob([src]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())}catch{}
  }
  return gunzipSync(src);
 }
 return src;
}
export async function loadOfficeAsset(path,onProgress){
 const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
 const url=new URL(path,location.href).href;
 if(!packed(url)&&!url.endsWith('.gltf'))return loader.loadAsync(url,onProgress);
 const raw=await bytes(url);await waitForNavIdle();const doc=JSON.parse(new TextDecoder().decode(raw)),base=new URL('.',url).href;
 const urls=[];
 try{
  await Promise.all(doc.buffers.map(async b=>{
   if(!b.uri||!packed(b.uri))return;
   const data=await bytes(new URL(b.uri,base).href);
   if(data.byteLength!==b.byteLength)throw Error('Decoded buffer length mismatch '+b.uri);
   const obj=URL.createObjectURL(new Blob([data],{type:'application/octet-stream'}));urls.push(obj);b.uri=obj;
  }));
  await waitForNavIdle();return await loader.parseAsync(JSON.stringify(doc),base);
 }finally{for(const u of urls)URL.revokeObjectURL(u)}
}
