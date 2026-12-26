import subprocess, sys, os
J=[b'', b'not json', b'[]', b'null', b'{"cause":"bug"}', b'{"cause":"BUG","limit":2,"tasks":["a","b","c","d","e"]}', b'{"cause":"bug","limit":-1,"tasks":["a","b","c"]}',
 b'{"cause":"bug","limit":1e0,"tasks":["a","b","c"]}', b'{"cause":"bug","limit":NaN,"tasks":["a","b","c"]}', b'{"cause":"bug","limit":1,"tasks":["a","b","c;rm -rf"]}', b'{"cause":"bug","limit":1,"tasks":["a","b","../../x"]}',
 b'{"cause":"bug","limit":1,"tasks":["a","b","\\u0000"]}', b'{"cause":"bug","limit":1,"tasks":["a","b","\\ud800"]}', b'{"cause":"bug","limit":1,"tasks":["a","b","c\\u200bd"]}', b'{"cause":"bug","limit":1,"tasks":["a","ss","\\u00df"]}',
 b'{"cause":"bug","limit":1,"tasks":["a","b","MISCONFIGURATION"]}', b'{"cause":"bug","limit":1,"tasks":["a","b",null]}', b'{"cause":{"a":1},"limit":[1],"tasks":{}}', b'{"cause":"bug","cause":"setting","limit":9,"tasks":["a","b","c"]}',
 b'{"cause":"bug","limit":1,"tasks":["a","b","'+b'x'*5000+b'"]}', b'\xff\xfe{}', b'['*100000, b'{"cause":"bug","limit":'+b'9'*5000+b',"tasks":["a","b","c"]}']
for n,j in enumerate(J):
    out=f"runs/audit_trap/cli/{n:02d}"
    r=subprocess.run([".venv/bin/python","-B","-m","trap","--out",out],input=j+b"\n",capture_output=True,env={**os.environ,"PYTHONPATH":"src"})
    e=r.stderr.decode(errors="replace").strip().splitlines()
    print(n,j[:70],"exit",r.returncode,"folder",os.path.exists(out),"|"," / ".join(e[-2:])[:230],"TRACEBACK" if "Traceback" in r.stderr.decode(errors="replace") else "",flush=True)
