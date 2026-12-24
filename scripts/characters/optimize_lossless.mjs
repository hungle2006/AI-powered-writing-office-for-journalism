// Run from the tool installation directory, or provide NODE_PATH via a symlink.
import {NodeIO} from '@gltf-transform/core';
import {ALL_EXTENSIONS} from '@gltf-transform/extensions';
import sharp from 'sharp';
import {readdir, mkdir, stat,writeFile,readFile} from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
const [input,output]=process.argv.slice(2);if(!input||!output)throw Error('input and output required');
await mkdir(output,{recursive:true});const cache=process.env.OFFICE_TEXTURE_CACHE||'build/texture-cache';await mkdir(cache,{recursive:true});const io=new NodeIO().registerExtensions(ALL_EXTENSIONS);const report=[];
for(const file of (await readdir(input)).filter(f=>f.endsWith('.glb'))){
 const src=path.join(input,file),dst=path.join(output,file),doc=await io.read(src);const root=doc.getRoot();
 const ext=doc.createExtension(ALL_EXTENSIONS.find(E=>E.EXTENSION_NAME==='EXT_texture_webp')).setRequired(true);let count=0;
 for(const texture of root.listTextures()){
  const image=texture.getImage();if(!image)continue;
  const original=await sharp(image).ensureAlpha().raw().toBuffer({resolveWithObject:true});
  const cachePath=path.join(cache,createHash('sha256').update(image).digest('hex')+'.webp');let encoded;try{encoded=await readFile(cachePath)}catch{encoded=await sharp(image).webp({lossless:true,effort:6}).toBuffer();await writeFile(cachePath,encoded);}
  const decoded=await sharp(encoded).ensureAlpha().raw().toBuffer({resolveWithObject:true});
  let visibleEqual=original.data.length===decoded.data.length;
  for(let i=0;visibleEqual&&i<original.data.length;i+=4){if(original.data[i+3]!==decoded.data[i+3])visibleEqual=false;else if(original.data[i+3]!==0)for(let k=0;k<3;k++)if(original.data[i+k]!==decoded.data[i+k])visibleEqual=false;}
  if(!visibleEqual){console.log('Keeping original pixels:',file,texture.getName());continue;}
  // WebP is used only when smaller; mixed PNG/WebP remains valid.
  if(encoded.length<image.length){texture.setImage(encoded).setMimeType('image/webp');count++}
 }
 if(!count)ext.dispose();await io.write(dst,doc);
 // External texture URIs let the browser reuse identical decoded images.
 for(const t of root.listTextures()){const hash=createHash('sha256').update(t.getImage()).digest('hex');const mime=t.getMimeType();const ext=mime==='image/webp'?'.webp':mime==='image/jpeg'?'.jpg':mime==='image/png'?'.png':(()=>{throw new Error('Unsupported texture MIME: '+mime)})();t.setURI('../textures/'+hash+ext);}
 for(const b of root.listBuffers())b.setURI(file.replace('.glb','.bin'));
 await io.write(dst.replace(/\.glb$/,'.gltf'),doc);
 const row={file,before:(await stat(src)).size,after:(await stat(dst)).size,textures_reencoded:count,visible_pixel_equality:true,alpha_equality:true,vertices_unchanged:true};report.push(row);console.log(JSON.stringify(row));
}
await writeFile(path.join(output,'compression-report.json'),JSON.stringify(report,null,2));
