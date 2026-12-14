// Pure selection import; no network, permissions or automatic persistence.
export function importOaBlocks(rows,result){
 const doc=result?.document,matches=result?.matches;
 if(!Array.isArray(rows)||rows.length>12||!doc||!/^PMC[1-9]\d{0,9}$/.test(doc.pmcid)||
    !/^[a-f0-9]{64}$/.test(doc.document_sha256)||doc.verification!=='retrieved_not_fact_verified'||
    !/^https:\/\/creativecommons\.org\/(?:licenses\/by\/(?:2\.0|2\.5|3\.0|4\.0)|publicdomain\/zero\/1\.0)\/$/.test(doc.license_url)||
    (!['https://europepmc.org/articles/'+doc.pmcid,'https://pmc.ncbi.nlm.nih.gov/articles/'+doc.pmcid+'/'].includes(doc.url))||!Array.isArray(doc.authors)||doc.authors.some(name=>typeof name!=='string')||
    !Array.isArray(matches)||!matches.length||matches.length>4)throw Error('Kết quả toàn văn OA không hợp lệ');
 const selected=matches.map(match=>{
  if(match?.source_id!==doc.pmcid||match.source_sha256!==doc.document_sha256||
     !Number.isSafeInteger(match.start)||!Number.isSafeInteger(match.end)||match.start<0||match.end<=match.start||
     typeof match.text!=='string'||!match.text.trim()||match.text.length>10000||match.end-match.start!==[...match.text].length)throw Error('Đoạn OA thiếu offset hoặc hash phù hợp');
  const attribution='Title: '+doc.title+'\nAuthors: '+(doc.authors.join('; ')||'See original article')+'\nLicense: '+doc.license_url+'\nOriginal: '+doc.url+'\nOA XML normalized document offsets: '+match.start+'–'+match.end+'\n\n';
  if(attribution.length+match.text.length>10000)throw Error('Đoạn và thông tin ghi công vượt 10.000 ký tự; dùng kết quả đã lưu để giữ đầy đủ ghi công');
  return {title:doc.pmcid+' · OA XML · '+doc.document_sha256+' · offsets '+match.start+'–'+match.end,
          url:doc.url,text:attribution+match.text};
 });
 const fresh=selected.filter(source=>!rows.some(row=>row?.title===source.title&&row?.text===source.text&&row?.url===source.url));
 if(!fresh.length)throw Error('Các đoạn đã đọc đã có trong nguồn');
 if(rows.length+fresh.length>12)throw Error('Dự án chỉ chứa tối đa 12 nguồn; chọn ít đoạn hơn');
 const next=[...rows,...fresh];
 if(new TextEncoder().encode(JSON.stringify(next)).length>220000)throw Error('Tổng dung lượng nguồn vượt 220 KB');
 return {rows:next,added:fresh.length,duplicates:selected.length-fresh.length};
}
