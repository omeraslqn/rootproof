import sys,time; from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"src"))
from llm.secrets import add_secrets, redact
add_secrets("AIzaFAKE-audit_Gem0001","fiFAKE0002","fiSECRET0003")
import json
vals={"normal JSON 1 MB":json.dumps([{"title":"Task","n":i} for i in range(33000)])}
for n in (2000,8000,32000): vals[f"{n} backslashes"]="\\"*n
s='a"b'
for _ in range(10): s=json.dumps(s)
vals["quote nested 10x in JSON"]=s
for k,v in vals.items(): t=time.time(); redact(v); print(k,len(v),"chars",round(time.time()-t,3),"s")
