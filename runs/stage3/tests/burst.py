from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from vikunja_env import start
import json, urllib.request, urllib.error
for v in ("2.3.0","2.4.0"):
    with start(v) as app:
        app.register("sample","Sample-pass-1")
        c=Counter()
        with ThreadPoolExecutor(8) as p:
            for r in p.map(lambda i: app.request("PUT","/projects",{"title":f"p{i}"}).status, range(1500)): c[r]+=1
        w=Counter()
        def login(i):
            q=urllib.request.Request(f"http://127.0.0.1:{app.port}/api/v1/login",json.dumps({"username":"sample","password":"wrong-pass-9"}).encode(),{"Content-Type":"application/json"})
            try: return urllib.request.urlopen(q).status
            except urllib.error.HTTPError as e: return e.code
        for i in range(40): w[login(i)]+=1
        print(v,"writes",dict(c),"wrong logins",dict(w))
