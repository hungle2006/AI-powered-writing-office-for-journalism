"""Cloud POST request boundary; no transport or account side effects."""
import json,re

class Problem(Exception):
 def __init__(self,status,message):self.status=status;self.message=message

def strict_json(raw):
 def pairs(items):
  result={}
  for k,v in items:
   if k in result:raise ValueError("Duplicate JSON key")
   result[k]=v
  return result
 def constant(_):raise ValueError("Nonfinite JSON")
 data=json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=constant)
 # Reject escaped lone surrogates before any side effect or upstream request.
 json.dumps(data,ensure_ascii=False,allow_nan=False).encode("utf-8")
 if not isinstance(data,dict) or not isinstance(data.get("action"),str) or not 1<=len(data["action"])<=64:raise ValueError("Invalid action")
 return data

def read_json_post(request,token):
 if request.headers.get_content_type()!="application/json":raise Problem(415,"Cần JSON")
 lengths=request.headers.get_all("Content-Length",[])
 if len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,9}",lengths[0]) or request.headers.get("Transfer-Encoding"):raise Problem(400,"Độ dài yêu cầu không hợp lệ")
 n=int(lengths[0])
 if not 0<n<=2_700_000 or (n>500_000 and not token(request)):raise Problem(413,"Dữ liệu quá lớn")
 body=request.rfile.read(n)
 if len(body)!=n:raise Problem(400,"Yêu cầu chưa đầy đủ")
 d=strict_json(body)
 if n>500_000:
  args=d.get("parameters")
  if (d.get("action")!="scientific_run" or d.get("operation")!="evidence"
      or not isinstance(args,dict) or args.get("pdf_ocr") is not True or not isinstance(args.get("pdf_base64"),str)):
   raise Problem(413,"Dữ liệu quá lớn")
 return d
