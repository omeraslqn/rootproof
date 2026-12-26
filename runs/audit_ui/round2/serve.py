import sys,signal
from pathlib import Path
import ui.server as S
app=S.App(Path(sys.argv[1])/'browser'); srv=S.make_server(app,8765); signal.signal(signal.SIGTERM,signal.default_int_handler)
try: srv.serve_forever()
except KeyboardInterrupt: pass
finally: app.close(); srv.server_close()
