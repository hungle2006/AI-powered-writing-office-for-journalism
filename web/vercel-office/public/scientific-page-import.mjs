// Pure page-selection and source validation. No network or automatic saving.
export function importPdfPages(rows,result,selection){
 if(!Array.isArray(rows)||rows.length>12)throw Error('Danh sách nguồn không hợp lệ');
 if(!result||!Array.isArray(result.pages)||!result.pages.length||
    typeof result.source_sha256!=='string'||!/^[a-f0-9]{64}$/.test(result.source_sha256))throw Error('Kết quả PDF không hợp lệ');
 if(typeof selection!=='string'||!/^\s*\d{1,3}(?:\s*,\s*\d{1,3})*\s*$/.test(selection)||selection.length>100)throw Error('Nhập các số trang, cách nhau bằng dấu phẩy');
 const wanted=[...new Set(selection.split(',').map(Number))];
 if(wanted.some(n=>n<1||n>100))throw Error('Số trang phải từ 1 đến 100');
 const selected=wanted.map(n=>{
  const page=result.pages.find(p=>p?.page===n);
  if(!page||typeof page.text!=='string'||!page.text.trim()||page.text.length>10000)throw Error('Trang '+n+' không có văn bản phù hợp hoặc vượt 10.000 ký tự');
  const title=(result.extraction_method==='ocr'?'OCR chưa đối chiếu · PDF ':'PDF ')+result.source_sha256+' · trang '+n;
  return {title,url:'',text:page.text};
 });
 const fresh=selected.filter(s=>!rows.some(r=>r?.title===s.title&&r?.text===s.text));
 if(rows.length+fresh.length>12)throw Error('Dự án chỉ chứa tối đa 12 nguồn; hãy chọn ít trang hơn');
 if(!fresh.length)throw Error('Các trang đã chọn đã có trong nguồn');
 const next=[...rows,...fresh];
 if(new TextEncoder().encode(JSON.stringify(next)).length>220000)throw Error('Tổng dung lượng nguồn vượt giới hạn 220 KB');
 return {rows:next,added:fresh.length,duplicates:selected.length-fresh.length};
}
export function availablePdfPages(result){
 if(!Array.isArray(result?.pages))return [];
 return [...new Set(result.pages.filter(p=>Number.isInteger(p?.page)&&p.page>=1&&p.page<=100&&typeof p.text==='string'&&p.text.trim()&&p.text.length<=10000).map(p=>p.page))];
}
export function defaultPdfPages(result,existingCount){
 if(!Number.isInteger(existingCount)||existingCount<0||existingCount>=12)return '';
 return availablePdfPages(result).slice(0,12-existingCount).join(',');
}
