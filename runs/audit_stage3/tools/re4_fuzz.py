"""Round 4: schema vs validator, both ways. Independent judge written here (no code from src/toolbox/parsing)."""
import sys, json, random, copy, collections, re
R="/Users/user/devpost"; sys.path.insert(0,R+"/src")
from toolbox import tool_definitions
from toolbox.parsing import read_arguments
S={d["function"]["name"]:d["function"]["parameters"] for d in tool_definitions()}
kw=collections.Counter()
def walk(s):
    for k,v in s.items():
        kw[k]+=1
        if k=="properties": [walk(x) for x in v.values()]
        elif k=="items": walk(v)
        elif k=="anyOf": [walk(x) for x in v]
for s in S.values(): walk(s)
print("keywords",dict(kw)); print("additionalProperties stated to the model:",'additionalProperties' in json.dumps(S))
TY={"string":lambda v:isinstance(v,str),"integer":lambda v:type(v) is int,"boolean":lambda v:type(v) is bool,"array":lambda v:isinstance(v,list),"object":lambda v:isinstance(v,dict)}
def ok(s,v,strict):
    if "anyOf" in s: return any(ok(x,v,strict) for x in s["anyOf"])
    if "type" in s and not TY[s["type"]](v): return False
    if "enum" in s and v not in s["enum"]: return False
    if s.get("type")=="array": return len(v)>=s.get("minItems",0) and all(ok(s["items"],x,strict) for x in v)
    if s.get("type")=="object" and "properties" in s:
        if any(r not in v for r in s["required"]): return False
        if strict and set(v)-set(s["properties"]): return False
        return all(ok(s["properties"][k],x,strict) for k,x in v.items() if k in s["properties"])
    return True
rnd=random.Random(41)
P=["/tasks","tasks/1","/projects/1/views/2?filter=a%20b","/a b","/a#b","//x","/../x","","/é"]
C=["status","body","body.a.0.*.b","body.","headers.x","status.x","summary.a","body..a"]
def gen(s,name=""):
    if "anyOf" in s: return gen(rnd.choice(s["anyOf"]))
    if "enum" in s: return rnd.choice(s["enum"])
    t=s.get("type")
    if t is None: return rnd.choice(["x",1,None,True,1.5,[1],{"a":1}])
    if t=="string":
        d=s.get("description","")
        if "percent-encoded" in d: return rnd.choice(P[:3]) if rnd.random()<.93 else rnd.choice(P)
        if "dot-separated" in d: return rnd.choice(C[:3]) if rnd.random()<.93 else rnd.choice(C)
        return rnd.choice(["h1","h2","text",""])
    if t=="integer": return rnd.choice([0,0,0,0,1,-1,2])
    if t=="boolean": return rnd.random()<.5
    if t=="array": return [gen(s["items"]) for _ in range(rnd.randint(s.get("minItems",0),2))]
    if "properties" not in s: return rnd.choice([{},{"title":"x","n":None}])
    return {k:gen(x) for k,x in s["properties"].items() if k in s["required"] or rnd.random()<.5}
def nodes(v,p=()):
    yield p
    if isinstance(v,dict):
        for k in v: yield from nodes(v[k],p+(k,))
    elif isinstance(v,list):
        for i,x in enumerate(v): yield from nodes(x,p+(i,))
def mutate(v):
    v=copy.deepcopy(v); ps=list(nodes(v)); p=rnd.choice(ps); 
    if not p: 
        v["extra"]=1; return v
    o=v
    for k in p[:-1]: o=o[k]
    k=p[-1]; m=rnd.randrange(5)
    if m==0: del o[k]
    elif m==1: o[k]=rnd.choice([None,True,0,"GET","VERSION","RESTART",[],{},1.0,"NOT_PROVEN"])
    elif m==2 and isinstance(o,dict): o["extra"]=1
    elif m==3 and isinstance(o[k],list): o[k]=[]
    elif m==4 and isinstance(o[k],dict): o[k]["kind"]="RESTART"
    else: o[k]=rnd.choice(["PUT",3,False,{"a":1}])
    return v
def run(n,v):
    try: read_arguments(n,v); return True,""
    except ValueError as e: return False,str(e)
    except Exception as e: return "CRASH",f"{type(e).__name__}: {e}"
def cls(m): 
    return re.sub(r"received .*?, allowed","received _, allowed",re.sub(r"\[\d+\]","[i]",m.split("; ")[0]))[-95:]
tot=collections.Counter(); A=collections.Counter(); B=collections.Counter(); ex={}
for i in range(60000):
    n=rnd.choice(list(S)); v=gen(S[n]); 
    if i%2: v=mutate(v)
    js=ok(S[n],v,False); st=ok(S[n],v,True); a,m=run(n,v); tot[(js,st,a)]+=1
    if a=="CRASH": A["CRASH "+m[:80]]+=1; ex.setdefault(m[:80],(n,v))
    elif st and not a: A[cls(m)]+=1
    elif a and not st:
        w="null for optional" if ok(S[n],json.loads(json.dumps(v),object_hook=lambda d:{k:x for k,x in d.items() if x is not None}),True) else "OTHER"
        B[w]+=1; ex.setdefault(w,(n,v))
print("(schema ok, ok incl. unknown fields refused, accepted)",dict(tot))
print("schema-valid but refused:"); [print("  ",c,k) for k,c in A.most_common(25)]
print("accepted but not schema-valid:",dict(B)); [print("  ",k,json.dumps(v)[:300]) for k,v in ex.items()]
