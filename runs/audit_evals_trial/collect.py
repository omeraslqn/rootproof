import json,glob
rows=[]
for arm in ("k3b","k4"):
    for f in sorted(glob.glob(f"runs/stageB/main/{arm}_*/events.jsonl")):
        n=0
        for l in open(f):
            e=json.loads(l)
            if e["type"]=="proposal":
                d=e["data"]; p=d.get("proposal") or {}
                text=d.get("unverified_draft_reply") or (d["malformed"].get("draft_reply") if isinstance(d.get("malformed"),dict) else "") or ""
                rows.append({"run":f.split("/")[3],"n":n,"number":d.get("number"),"malformed":"malformed" in d,"text":text}); n+=1
