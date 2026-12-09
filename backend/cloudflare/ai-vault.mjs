// Only the verified service + Google session can reach this module.
// Separate AES-256-GCM key, random IV, owner/role/revision authenticated data.
const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'];
import {enabledProviders,testProviders,validProviderModel,taskModelAllowed} from './ai-provider-policy.mjs';
const enc=new TextEncoder(),dec=new TextDecoder('utf-8',{fatal:true});
const hex=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,'0')).join('');
const unhex=s=>Uint8Array.from(s.match(/../g)||[],x=>parseInt(x,16));
const fail=(status,message)=>{throw Object.assign(new Error(message),{status})};
const aad=(owner,role,revision)=>enc.encode(JSON.stringify(['office.ai-vault.v1',owner,role,revision]));
const publicSlot=s=>s?{provider:s.provider,model:s.model,connection:s.connection,has_key:true,approved_until:s.approved_until}:null;
const allowedSlot=(s,slot,role,revision,env,now,project)=>s?{
 ...project(s),
 ...(s.provider==='Cohere'?{task_allowed:taskModelAllowed(s.provider,s.model,env,now,{role,revision,slot})}:{}),
}:null;
const publicRow=(role,revision,c,env,now)=>({role,revision,primary:allowedSlot(c.primary,'primary',role,revision,env,now,publicSlot),fallback:allowedSlot(c.fallback,'fallback',role,revision,env,now,publicSlot),auto:c.auto});
const empty=()=>({primary:null,fallback:null,auto:false});
async function keyFor(env){
 const raw=env.OFFICE_AI_VAULT_KEY_V1;
 if(typeof raw!=='string'||!/^[a-f0-9]{64}$/.test(raw)||raw===env.OFFICE_HMAC_KEY_V1)fail(503,'Kho API chưa được cấu hình');
 return crypto.subtle.importKey('raw',unhex(raw),'AES-GCM',false,['encrypt','decrypt']);
}
async function open(row,key,owner){
 if(!row)return empty();
 try{
  if(!/^[a-f0-9]{24}$/.test(row.iv)||!/^[a-f0-9]+$/.test(row.ciphertext)||row.ciphertext.length%2||row.ciphertext.length>20000)throw Error();
  const plain=await crypto.subtle.decrypt({name:'AES-GCM',iv:unhex(row.iv),additionalData:aad(owner,row.role,row.revision)},key,unhex(row.ciphertext));
  return JSON.parse(dec.decode(plain));
 }catch{fail(503,'Không đọc được kho API; không ghi đè hoặc tự tạo lại khóa')}
}
// Reuse only the same owner's existing credential in the same role and slot.
// Cloudflare routes encode the account in the model; changing account must
// never forward an existing account's token to the new account route.
function canReuseKey(input,previous){
 if(!previous||previous.provider!==input.provider||!validProviderModel(previous.provider,previous.model))return false;
 return input.provider!=='Cloudflare Workers AI'||previous.model.split('/')[0]===input.model.split('/')[0];
}
function slot(input,previous,role,name,now,env){
 if(input===null)return null;
 if(!input||typeof input!=='object'||Array.isArray(input)||!validProviderModel(input.provider,input.model))fail(400,'Provider hoặc model không hợp lệ');
 if(!testProviders(env).includes(input.provider))fail(409,'Nhà cung cấp chưa được bật trên Cloud');
 if(typeof input.api_key!=='string'||input.api_key.length>2048||!/^[\x21-\x7e]*$/.test(input.api_key))fail(400,'API key không hợp lệ');
 const value=input.api_key||(canReuseKey(input,previous)?previous.api_key:'');
 if(typeof value!=='string'||value.length<8||value.length>2048||!/^[\x21-\x7e]+$/.test(value))fail(400,'Nhập API key mới khi chưa lưu khóa, đổi nhà cung cấp hoặc đổi Account ID Cloudflare');
 return {provider:input.provider,model:input.model,connection:'vault-'+role+'-'+name,api_key:value,approved_until:now+30*86400};
}
export async function vaultAction(db,env,owner,d,now){
 const key=await keyFor(env),q=(s,...a)=>db.prepare(s).bind(...a);
 if(d.action==='ai_vault_list'){
  const rows=(await q('SELECT role,revision,iv,ciphertext FROM ai_role_vault WHERE owner_id=? ORDER BY role',owner).all()).results;
  const result=[];for(const row of rows)result.push(publicRow(row.role,row.revision,await open(row,key,owner),env,now));
  return {roles:result,providers:enabledProviders(env),testProviders:testProviders(env)};
 }
 if(!roles.includes(d.role))fail(400,'Nhân sự không hợp lệ');
 const row=await q('SELECT role,revision,iv,ciphertext FROM ai_role_vault WHERE owner_id=? AND role=?',owner,d.role).first();
 const revision=row?.revision||0,old=await open(row,key,owner);
 if(d.action==='ai_vault_credentials')return {revision,primary:allowedSlot(old.primary,"primary",d.role,revision,env,now,x=>x),fallback:allowedSlot(old.fallback,"fallback",d.role,revision,env,now,x=>x),auto:old.auto,providers:enabledProviders(env),testProviders:testProviders(env)};
 if(d.action!=='ai_vault_save')fail(400,'Thao tác kho API không hợp lệ');
 if(!Number.isSafeInteger(d.revision)||d.revision!==revision||revision>=1000000)fail(409,'Cấu hình đã thay đổi; tải lại trước khi lưu');
 if(typeof d.auto!=='boolean'||d.free_confirmed!==true)fail(400,'Xác nhận Free Only là bắt buộc');
 const primary=slot(d.primary,old.primary,d.role,'primary',now,env),fallback=slot(d.fallback,old.fallback,d.role,'fallback',now,env);
 if(!primary&&fallback)fail(400,'Cần kết nối chính trước khi thêm dự phòng');
 if(primary&&fallback&&primary.provider===fallback.provider&&primary.model===fallback.model&&primary.api_key===fallback.api_key)fail(400,'Kết nối dự phòng phải khác kết nối chính');
 const cfg={primary,fallback,auto:!!fallback&&d.auto},next=revision+1,iv=crypto.getRandomValues(new Uint8Array(12));
 const sealed=hex(await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:aad(owner,d.role,next)},key,enc.encode(JSON.stringify(cfg))));
 const saved=revision===0?await q('INSERT INTO ai_role_vault(owner_id,role,revision,iv,ciphertext,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(owner_id,role) DO NOTHING RETURNING revision',owner,d.role,next,hex(iv),sealed,now).first():await q('UPDATE ai_role_vault SET revision=?,iv=?,ciphertext=?,updated_at=? WHERE owner_id=? AND role=? AND revision=? RETURNING revision',next,hex(iv),sealed,now,owner,d.role,revision).first();
 if(saved?.revision!==next)fail(409,'Cấu hình đã thay đổi; tải lại trước khi lưu');
 return {saved:publicRow(d.role,next,cfg,env,now)};
}
