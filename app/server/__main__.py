"""    python -m app.server               # from the repository root
    python -m app.server --port 9000 --open
"""

import argparse
import threading
import webbrowser

import uvicorn

from .main import create_app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8800)
    ap.add_argument("--open", action="store_true", help="open the page in the browser")
    ap.add_argument("--host", default="127.0.0.1", help="address to listen on")
    ap.add_argument("--public", nargs="+", metavar="HOSTNAME",
                    help="serve visitors on these host names (behind a proxy): they can't delete games, "
                         "pause or reset analyses, and change settings only within bounds")
    args = ap.parse_args()
    url = f"http://127.0.0.1:{args.port}"
    if args.open:
        threading.Timer(2.0, webbrowser.open, [url]).start()
    print(f"Catan review desk on {url}", flush=True)
    # An open page keeps a live connection, so don't wait long for it on Ctrl+C.
    hosts = args.public and [*args.public, "127.0.0.1", "localhost"]
    uvicorn.run(create_app(hosts, public=bool(args.public)), host=args.host, port=args.port, log_level="warning", timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
