// Verify the exact saved manuscript bytes before offering a draft file.
export async function verifiedPublicationBytes(receipt){
 if(typeof receipt?.sha256!=='string'||!/^[a-f0-9]{64}$/.test(receipt.sha256))throw Error('Biên nhận tệp thiếu mã kiểm tra.');
 const text=typeof receipt.content==='string', binary=typeof receipt.content_base64==='string';
 if(text===binary)throw Error('Không đọc được dữ liệu tệp.');
 let bytes;
 try{
  if(binary){
   const decoded=atob(receipt.content_base64);
   bytes=new Uint8Array(decoded.length);
   for(let i=0;i<decoded.length;i++)bytes[i]=decoded.charCodeAt(i);
  }else bytes=new TextEncoder().encode(receipt.content);
 }catch{throw Error('Không đọc được dữ liệu tệp.');}
 if(!bytes.length)throw Error('Không đọc được dữ liệu tệp.');
 const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
 if(actual!==receipt.sha256)throw Error('Tệp không khớp mã kiểm tra. Hãy mở lại kết quả.');
 return bytes;
}
