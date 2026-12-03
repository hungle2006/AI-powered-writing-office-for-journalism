#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use serde_json::{json,Value};
use std::time::Duration;
use tauri::State;
use tokio::sync::Mutex;
const ORIGIN:&str="https://ai-writing-office.vercel.app";
#[derive(Default)]
struct Session(Mutex<Option<String>>);
fn valid_code(s:&str)->bool{s.len()==43&&s.bytes().all(|b|b.is_ascii_alphanumeric()||b==b'_'||b==b'-')}
fn allowed(action:&str)->bool{matches!(action,"pair"|"heartbeat"|"disconnect")}
async fn post(body:Value)->Result<Value,String>{
 let client=reqwest::Client::builder().redirect(reqwest::redirect::Policy::none()).timeout(Duration::from_secs(15)).build().map_err(|_|"Không tạo được kết nối".to_string())?;
 let mut r=client.post(format!("{ORIGIN}/api/cloud")).header("Origin",ORIGIN).json(&body).send().await.map_err(|_|"Cloud không phản hồi; không tự gửi lại yêu cầu ghép nối".to_string())?;
 if !r.status().is_success(){return Err(format!("Cloud chưa chấp nhận kết nối (HTTP {}). Kiểm tra triển khai hoặc quyền thiết bị.",r.status().as_u16()))}
 let mut buf=Vec::new();
 while let Some(chunk)=r.chunk().await.map_err(|_|"Phản hồi gián đoạn".to_string())?{
  if buf.len()+chunk.len()>16384{return Err("Phản hồi vượt giới hạn".into())}
  buf.extend_from_slice(&chunk);
 }
 serde_json::from_slice(&buf).map_err(|_|"Phản hồi không hợp lệ".into())
}
#[tauri::command]
async fn device_request(action:String,pair_code:Option<String>,state:State<'_,Session>)->Result<Value,String>{
 if !allowed(&action){return Err("Thao tác không được phép".into())}
 let mut session=state.0.lock().await;
 if action=="pair"{
  if session.is_some(){return Err("Hãy ngắt kết nối trước khi ghép nối lại".into())}
  let code=pair_code.filter(|v|valid_code(v)).ok_or("Mã ghép nối không hợp lệ")?;
  let r=post(json!({"action":"device_redeem","pair_code":code})).await?;
  let token=r.get("device_token").and_then(Value::as_str).filter(|s|valid_code(s)).ok_or("Server chưa trả token hợp lệ")?;
  let id=r.get("device").and_then(|v|v.get("id")).and_then(Value::as_str).ok_or("Không nhận được định danh thiết bị")?;
  *session=Some(token.to_string());return Ok(json!({"paired":true,"id":id}))
 }
 let token=session.as_ref().ok_or("Thiết bị chưa ghép nối")?.clone();
 if action=="disconnect"{
  let result=post(json!({"action":"device_disconnect","device_token":token})).await;
  *session=None;
  return result.map(|_|json!({"paired":false})).map_err(|_|"Đã xóa phiên trong ứng dụng; hãy thu hồi thiết bị trên Cloud nếu mất kết nối".into())
 }
 let r=post(json!({"action":"device_heartbeat","device_token":token,"activity":"idle"})).await?;
 let seen=r.get("device").and_then(|v|v.get("last_seen")).and_then(Value::as_i64).ok_or("Heartbeat chưa được xác nhận")?;
 Ok(json!({"paired":true,"last_seen":seen}))
}
fn main(){
 tauri::Builder::default().manage(Session::default()).invoke_handler(tauri::generate_handler![device_request]).run(tauri::generate_context!()).expect("Unable to start AI Writing Office Desktop");
}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn code_format(){assert!(valid_code(&"a".repeat(43)));assert!(!valid_code("short"));assert!(!valid_code(&"/".repeat(43)));}
 #[test]fn command_scope(){assert!(allowed("pair"));assert!(allowed("heartbeat"));assert!(allowed("disconnect"));assert!(!allowed("read_file"));assert!(!allowed("execute"));assert!(!allowed("upload"));}
}
