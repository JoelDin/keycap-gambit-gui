"""Open the web build in a headless Chrome and check the game really runs in it.

    python tools/web_smoke.py [build-web/keycapgambit/build/web]

Serves the folder on localhost, loads the page (and a few scenes through #scene=...), and fails if the
game does not start, crashes, or never reports a frame rate. Needs: pip install playwright
(and `python -m playwright install chromium`, or KG_CHROME=/path/to/chrome).
"""

from __future__ import annotations

import asyncio
import functools
import http.server
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENES = ["", "run_scoring", "run_shop", "run_pause", "workshop", "lesson_drill", "free_result"]


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def serve(folder: str) -> int:
    handler = functools.partial(_Quiet, directory=folder)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd.server_address[1]


async def check(browser, url: str, scene: str) -> str | None:
    page = await browser.new_page(viewport={"width": 1280, "height": 760})
    logs: list = []
    page.on("console", lambda m: logs.append(m.text))
    page.on("pageerror", lambda e: logs.append(f"PAGEERROR {e}"))
    await page.goto(url + (f"#scene={scene}" if scene else ""))
    try:
        for _ in range(90):                               # up to ~3 minutes on a slow CI machine
            await asyncio.sleep(2)
            if any("[kg] running" in t or "CRASH" in t for t in logs):
                break
            await page.mouse.click(640, 380)              # the page's "click to play" (audio gesture)
        else:
            return "never started"
        for _ in range(10):                               # then a few seconds of real frames
            await asyncio.sleep(1)
            if any(" fps " in t for t in logs) or any("CRASH" in t for t in logs):
                break
        crash = [t for t in logs if "CRASH" in t]
        if crash:
            return crash[0][:2000]
        fps = [t for t in logs if " fps " in t]
        if not fps:
            return "no frames"
        print(f"  ok {scene or 'start':14s} {fps[-1].split('s ', 1)[-1][:60]}")
        return None
    finally:
        await page.close()


async def main(folder: str) -> int:
    from playwright.async_api import async_playwright
    url = f"http://127.0.0.1:{serve(folder)}/"
    async with async_playwright() as p:
        kw = {"executable_path": os.environ["KG_CHROME"]} if os.environ.get("KG_CHROME") else {}
        browser = await p.chromium.launch(headless=True, args=["--autoplay-policy=no-user-gesture-required"], **kw)
        failed = []
        for scene in SCENES:
            err = await check(browser, url, scene)
            if err:
                failed.append(scene or "start")
                print(f"  FAIL {scene or 'start'}: {err}")
        await browser.close()
    print("WEB SMOKE OK" if not failed else f"WEB SMOKE FAILED: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    default = os.path.join(ROOT, "build-web", "keycapgambit", "build", "web")
    sys.exit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else default)))
