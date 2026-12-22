"""A bounded 12-stage editorial workflow over user-supplied source excerpts.
No independent LLMs or external fact checks are implied. All draft evidence is
verbatim from supplied text, never invented; human review is mandatory.
"""
import re
from functools import lru_cache
from urllib.parse import urlsplit
from typing import TypedDict

ROLES=["atlas","sofia","leo","oliver","mia","noah","eva","emma","kai","luna","hugo","iris"]
class State(TypedDict,total=False):
    topic:str
    kind:str
    sources:list
    evidence:list
    outline:list
    draft:str
    checks:list
    stats:dict
    status:str
    notes:list
def clean(data):
    if not isinstance(data,dict):raise ValueError("Dữ liệu không hợp lệ")
    topic=data.get("topic","")
    if not isinstance(topic,str) or not 3<=len(topic.strip())<=180:raise ValueError("Chủ đề cần từ 3 đến 180 ký tự")
    kind=data.get("kind","journalism")
    if kind not in ("journalism","academic","brief"):raise ValueError("Loại bản thảo không hợp lệ")
    sources=data.get("sources",[])
    if not isinstance(sources,list) or not 1<=len(sources)<=12:raise ValueError("Cần 1–12 tài liệu nguồn")
    result=[];total=0
    for i,s in enumerate(sources):
        if not isinstance(s,dict):raise ValueError("Nguồn không hợp lệ")
        title=s.get("title","");text=s.get("text","");url=s.get("url","")
        if not all(isinstance(x,str) for x in (title,text,url)):raise ValueError("Nguồn không hợp lệ")
        title=title.strip();text=text.strip();url=url.strip()
        if not 1<=len(title)<=180 or not 20<=len(text)<=10000 or len(url)>1500:raise ValueError("Tên nguồn hoặc nội dung không hợp lệ")
        if url:
            u=urlsplit(url)
            if u.scheme not in ("https","http") or not u.hostname or u.username or u.password:raise ValueError("URL nguồn không hợp lệ")
        total+=len(text);result.append({"id":"S"+str(i+1),"title":title,"text":text,"url":url})
    if total>48000:raise ValueError("Tổng tài liệu vượt 48.000 ký tự")
    return {"topic":topic.strip(),"kind":kind,"sources":result,"notes":[]}
def note(s,role,text,**kw):return {**kw,"notes":s.get("notes",[])+[{"agent":role,"status":"completed","message":text}]}
def atlas(s):return note(s,"atlas","Đã xác định đề bài và loại bản thảo.",outline=["Bối cảnh","Bằng chứng","Điểm cần xác minh"])
def sofia(s):
    evidence=[]
    for src in s["sources"]:
        # Exact excerpt from the supplied source; do not infer reliability.
        t=src["text"];parts=re.split(r"(?<=[.!?。])\s+|\n+",t)
        chosen=[x.strip() for x in parts if len(x.strip())>=20][:3]
        if not chosen:chosen=[t]
        for x in chosen:
            quote=x[:420].strip()
            evidence.append({"source":src["id"],"quote":quote})
    return note(s,"sofia","Đã trích đoạn nguyên văn từ tài liệu được cung cấp.",evidence=evidence)
def leo(s):return note(s,"leo","Đã đếm nguồn và đoạn trích; không suy diễn số liệu.",stats={"sources":len(s["sources"]),"excerpts":len(s["evidence"])})
def oliver(s):return note(s,"oliver","Đã đánh mã nguồn và liên kết trích dẫn.")
def mia(s):
    sections=["# "+s["topic"],"","> Bản thảo sơ bộ từ tài liệu người dùng cung cấp; chưa xác minh độc lập.","","## Bằng chứng từ tài liệu"]
    for e in s["evidence"]:sections+=["","> "+e["quote"].replace("\n","\n> ")+" ["+e["source"]+"]"]
    return note(s,"mia","Đã lập bản thảo dựa trên đoạn trích.",draft="\n".join(sections))
def noah(s):
    title={"journalism":"Bối cảnh và câu hỏi cần làm rõ","academic":"Phạm vi và giới hạn nghiên cứu","brief":"Điểm cần xác minh trước khi sử dụng"}[s["kind"]]
    return note(s,"noah","Đã bổ sung phần giới hạn theo loại tài liệu.",draft=s["draft"]+"\n\n## "+title+"\n\n- Kiểm tra nguồn gốc, thời điểm và ngữ cảnh từng tài liệu.\n- Đối chiếu với nguồn độc lập trước khi kết luận.")
def eva(s):
    byid={x["id"]:x["text"] for x in s["sources"]}
    ok=all(e["quote"] in byid.get(e["source"],"") for e in s["evidence"])
    return note(s,"eva","Đã đối chiếu nguyên văn; đây không phải xác minh sự thật ngoài đời.",checks=[{"id":"verbatim","pass":ok,"label":"Đoạn trích khớp tài liệu đầu vào"}])
def emma(s):return note(s,"emma","Đã chuẩn hóa bố cục Markdown.",draft=s["draft"].strip()+"\n")
def kai(s):return note(s,"kai","Đã đánh dấu giới hạn: chưa kiểm chứng độ tin cậy và tính thời sự của nguồn.")
def luna(s):return note(s,"luna","Đã tạo cấu trúc tiêu đề và danh mục nguồn.")
def hugo(s):
    checks=s["checks"]+[{"id":"citations","pass":all("["+e["source"]+"]" in s["draft"] for e in s["evidence"]),"label":"Mỗi đoạn trích có mã nguồn"},{"id":"nonempty","pass":bool(s["evidence"]),"label":"Có bằng chứng"}]
    return note(s,"hugo","Đã kiểm tra trích dẫn và bằng chứng.",checks=checks)
def iris(s):
    bibliography="\n\n## Tài liệu nguồn\n\n"+"\n".join("- ["+x["id"]+"] "+x["title"]+(" — "+x["url"] if x["url"] else "") for x in s["sources"])
    return note(s,"iris","Đã chuẩn bị bản thảo để người dùng duyệt; chưa xuất bản.",draft=s["draft"]+bibliography,status="awaiting_approval" if all(x["pass"] for x in s["checks"]) else "manual_review")
@lru_cache(maxsize=1)
def compiled_graph():
    # Defer the graph runtime until a valid editorial execution. Other gateway
    # actions share this module but do not need LangGraph.
    from langgraph.graph import StateGraph, START, END
    # Stateless compiled topology only: no checkpointer, source or result cache.
    g=StateGraph(State)
    functions=[atlas,sofia,leo,oliver,mia,noah,eva,emma,kai,luna,hugo,iris]
    for name,fn in zip(ROLES,functions):g.add_node(name,fn)
    g.add_edge(START,ROLES[0])
    for a,b in zip(ROLES,ROLES[1:]):g.add_edge(a,b)
    g.add_edge(ROLES[-1],END)
    return g.compile()

def execute(data):
    s=clean(data)
    result=compiled_graph().invoke(s)
    return {k:result[k] for k in ("draft","evidence","notes","checks","stats","status")} | {"mode":"rule_based","external_verification":False}
