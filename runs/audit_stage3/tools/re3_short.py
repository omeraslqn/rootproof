"""Longest model-chosen word that still reaches the reply: a project prefix on another project."""
src=open("/Users/user/devpost/runs/audit_stage3/tools/re3_reply.py").read().split('with SeededLab(W["case-nfgi"])')[0]; exec(src)
with SeededLab(W["case-wkdu"]) as lab:
    case=build_case(lab); ref=lab.refs
    with lab.fresh_copy() as c:
        pr=c.request("GET",f"/projects/{ref['project']}").body; inbox=c.request("GET","/projects/1").body; rows=[t["id"] for t in c.request("GET",case.open_page[0].path).body]; tid=max(rows,key=rows.count)
    go(lab,case,"spare: prefix of Inbox set to a word",TW,[A("POST","/projects/1",{**inbox,"identifier":"NOTYOURBUG"}),A("POST",f"/projects/{pr['id']}",{**pr,"identifier":"WRF"}),A("POST",f"/tasks/{tid}/position",{"project_view_id":ref["table"],"position":1000.0})])
