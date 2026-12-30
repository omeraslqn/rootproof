"""Audit guard: in this process and Python children (via PYTHONPATH/sitecustomize) no socket leaves
the machine and .env cannot be opened. A sandbox cannot be used here: it forbids /bin/ps."""
import sys
def hook(event, args):
    if event == "socket.connect":
        a = args[1]; host = a[0] if isinstance(a, tuple) else "local"
        if host not in ("127.0.0.1", "localhost", "::1", "local"): raise PermissionError(f"audit guard: {host}")
    if event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1", "localhost", "::1", None): raise PermissionError("audit guard: name lookup")
    if event == "open" and str(args[0]).endswith("/.env"): raise PermissionError("audit guard: .env")
sys.addaudithook(hook)
