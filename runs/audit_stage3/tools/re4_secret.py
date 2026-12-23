"""Round 4: does the error text bypass the output filter (masking of secrets, addresses, private paths)?"""
import sys, json, tempfile, re
sys.argv=["x"]
from pathlib import Path
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
import cap2
from core import *; from toolbox import *
from runner.__main__ import all_worlds
W=all_worlds(); T=Path(tempfile.mkdtemp())
def mask(s): return re.sub(r"(tk_|eyJ)[\w.\-]+",r"\1<MASKED BY AUDITOR>",s or "")
with SeededLab(W["case-qvte"]) as lab:
    case=build_case(lab); t=ArmToolbox(lab=lab,case=case,gate=None,budget=Budget(10,2),events=RunRecord(T/"e.jsonl"),raw=RunRecord(T/"r.jsonl"))
    def go(label,steps,path):
        r=t.call("check_symptom",{"check":{"description":"d","steps":steps,"present_when":[{"step":0,"path":path,"op":"eq","value":1}]}}); print("*",label,"|",r["charged"],"|",mask(r["error"]))
    g=lambda p:{"method":"GET","path":p}
    print("read_state /info frontend_url:",t.read_state("/info").body.get("frontend_url"))
    go("/info frontend_url",[g("/info")],"body.frontend_url.x")
    go("new API token",[{"method":"PUT","path":"/tokens","body":{"title":"a","permissions":{"tasks":["read_all"]},"expires_at":"2099-01-01T00:00:00Z"}}],"body.token.x")
    go("renewed login token",[{"method":"POST","path":"/user/token","body":{}}],"body.token.x")
    go("version field",[g("/info")],"body.version.x")
    print("private paths",sorted(map(str,[]))or "n/a")
