import argparse
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from .api import DIST, app

cli = argparse.ArgumentParser()
cli.add_argument("--port", type=int, default=7865)
cli.add_argument("--no-browser", action="store_true")
args = cli.parse_args()
url = f"http://127.0.0.1:{args.port}/"
if not (DIST / "index.html").is_file():
    cli.error("Соберите интерфейс Studio по инструкции docs/studio_manual.md")


def show():
    for _ in range(120):
        try:
            with urllib.request.urlopen(url + "api/health", timeout=0.5) as res:
                if b"toon-factory-studio" in res.read(100):
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(0.25)


app.state.server = uvicorn.Server(
    uvicorn.Config(
        app, host="127.0.0.1", port=args.port, proxy_headers=False, timeout_graceful_shutdown=3
    )
)
if not args.no_browser:
    threading.Thread(target=show, daemon=True).start()
app.state.server.run()
