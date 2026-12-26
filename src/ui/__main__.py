"""Start the page. From the repository root:

    PYTHONPATH=src .venv/bin/python -m ui            http://127.0.0.1:8765
    PYTHONPATH=src .venv/bin/python -m ui --port N
"""

import argparse
import signal

from .server import App, make_server


def main() -> None:
    parser = argparse.ArgumentParser(prog="ui")
    parser.add_argument("--port", type=int, default=8765)
    port = parser.parse_args().port
    app = App()
    try:
        server = make_server(app, port)
    except OSError as error:
        parser.exit(1, f"Port {port} cannot be used ({error.strerror}); choose another one with --port N.\n")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    print(f"RootProof is at http://127.0.0.1:{server.server_address[1]} (Ctrl-C stops it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopping")
    finally:
        app.close()
        server.server_close()


if __name__ == "__main__":
    main()
