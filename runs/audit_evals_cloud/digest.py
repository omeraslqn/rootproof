"""Short view of the recorded measurements for checking the hand labels, from the raw events (not from the payload)."""
import json,glob
V=json.load(open("runs/evals_cloud/labels.json"))
def short(o,n=420):
    s=json.dumps(o,ensure_ascii=False); return s if len(s)<=n else s[:n]+"~"
def slim(b):
    if isinstance(b,list): return [slim(x) for x in b]
    if isinstance(b,dict):
        keep=("id","title","done","due_date","repeat_mode","repeat_after","bucket_id","done_bucket_id","default_bucket_id","filter","filters","filter_include_nulls","tasks","related_tasks","view_kind","message","project_id","count")
        return {k:slim(v) for k,v in b.items() if k in keep and v not in (None,"",[],{},0,False)}
    return b
for v in V:
    print("\n=======",v["run"][3:15],v["label"],v["borderline"],"|",v["explanation"])
    for l in open(f"runs/stageB/main/{v['run']}/events.jsonl"):
        e=json.loads(l)
        if e["seq"]>=v["proposal_seq"]:
            p=e["data"].get("proposal"); print("PROPOSAL seq",e["seq"],e["type"],p and p["verdict"], p and [h["statement"] for h in p["hypotheses"] if h["id"]==p["chosen_id"]]==[v["explanation"]]); break
        if e["type"]=="experiment":
            r=e["data"]["result"]; acts=[(a.get("kind"),a.get("value") or (a.get("call") and (a["call"]["method"]+" "+a["call"]["path"],short(slim(a["call"].get("body")),200)))) for a in r["actions"]]
            print(r["experiment_id"],"sym",r["symptom_present"],"ACT",acts); 
            for x in r["check_responses"] or []: print("     ->",x.get("status"),short(slim(x.get("body")),330))
            if d:=r["reads"].get("data_changes"): print("     changes",short(d,300))
