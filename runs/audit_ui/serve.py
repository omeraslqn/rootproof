import sys,signal,subprocess
from pathlib import Path
import ui.server as S
home=Path(sys.argv[1]); port=int(sys.argv[2]); ledger=Path(sys.argv[3]) if len(sys.argv)>3 else S.LEDGER
if len(sys.argv)>4:
    real=subprocess.Popen
    class P(real):
        def __init__(s,a,*r,**k):
            if isinstance(a,list) and 'ui.worker' in a: a=[str(Path(sys.argv[4]).parent/'pyoff'),sys.argv[4],*a[3:]]
            super().__init__(a,*r,**k)
    S.subprocess.Popen=P
app=S.App(home,ledger=ledger); srv=S.make_server(app,port)
signal.signal(signal.SIGTERM,signal.default_int_handler)
try: srv.serve_forever()
except KeyboardInterrupt: pass
finally: app.close(); srv.server_close()
