"""
Complete Visual Capture Suite via Chrome DevTools Protocol
Captures authentic screenshots of:
1. Light Mode Single Dataset Explorer
2. Dark Mode Single Dataset Explorer
3. Light Mode Compare Datasets Workspace
4. Dark Mode Compare Datasets Workspace
5. Mobile / Narrow-screen Layout
"""

import os
import sys
import time
import json
import base64
import tempfile
import subprocess
import urllib.request
import asyncio
import websockets

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9888
SCREENSHOTS_DIR = os.path.abspath("screenshots")
ARTIFACT_DIR = r"C:\Users\Zilola Jo'rayeva\.gemini\antigravity\brain\74d2407c-fbcf-420b-b2ed-90e08f15f3dd\screenshots"
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)


async def main():
    temp_dir = tempfile.mkdtemp()
    proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        f"--remote-debugging-port={PORT}",
        f"--user-data-dir={temp_dir}",
        "--disable-gpu",
        "--remote-allow-origins=*",
        "--window-size=1280,900",
        "http://localhost:8501"
    ])
    try:
        await asyncio.sleep(3)
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list") as r:
            targets = json.loads(r.read().decode())
        page_targets = [t for t in targets if t.get("type") == "page"]
        ws_url = page_targets[0]["webSocketDebuggerUrl"]
        print(f"Connected to page target: {ws_url}")

        async with websockets.connect(ws_url, max_size=50 * 1024 * 1024) as ws:
            req_id = 0

            async def send(method, params=None):
                nonlocal req_id
                req_id += 1
                curr = req_id
                payload = {"id": curr, "method": method}
                if params:
                    payload["params"] = params
                await ws.send(json.dumps(payload))
                while True:
                    msg = json.loads(await ws.recv())
                    if msg.get("id") == curr:
                        return msg.get("result", {})

            # 1. Wait for Light Mode hydration
            print("Rendering Light Mode...")
            await asyncio.sleep(5)
            r1 = await send("Page.captureScreenshot", {"format": "png"})
            save("01_light_mode_overview.png", base64.b64decode(r1["data"]))

            # 2. Toggle to Dark Mode
            print("Switching to Dark Mode...")
            await send("Runtime.evaluate", {
                "expression": """
                (() => {
                    const labels = Array.from(document.querySelectorAll('label'));
                    const dark = labels.find(l => l.textContent.trim() === 'Dark');
                    if (dark) dark.click();
                })()
                """
            })
            await asyncio.sleep(2.5)
            r2 = await send("Page.captureScreenshot", {"format": "png"})
            save("02_dark_mode_overview.png", base64.b64decode(r2["data"]))

            # 3. Toggle to Compare Datasets (in Dark Mode)
            print("Switching to Compare Datasets (Dark Mode)...")
            await send("Runtime.evaluate", {
                "expression": """
                (() => {
                    const labels = Array.from(document.querySelectorAll('label'));
                    const cmp = labels.find(l => l.textContent.includes('Compare Datasets'));
                    if (cmp) cmp.click();
                })()
                """
            })
            await asyncio.sleep(2.5)
            r3 = await send("Page.captureScreenshot", {"format": "png"})
            save("04_compare_datasets_dark.png", base64.b64decode(r3["data"]))

            # 4. Toggle to Light Mode in Compare Datasets
            print("Switching to Light Mode in Compare Datasets...")
            await send("Runtime.evaluate", {
                "expression": """
                (() => {
                    const labels = Array.from(document.querySelectorAll('label'));
                    const light = labels.find(l => l.textContent.trim() === 'Light');
                    if (light) light.click();
                })()
                """
            })
            await asyncio.sleep(2.5)
            r4 = await send("Page.captureScreenshot", {"format": "png"})
            save("03_compare_datasets_light.png", base64.b64decode(r4["data"]))

            # 5. Mobile Layout (390 x 844)
            print("Configuring mobile viewport (390 x 844)...")
            await send("Emulation.setDeviceMetricsOverride", {
                "width": 390,
                "height": 844,
                "deviceScaleFactor": 2,
                "mobile": True
            })
            await asyncio.sleep(1.5)
            r5 = await send("Page.captureScreenshot", {"format": "png"})
            save("05_mobile_narrow_layout.png", base64.b64decode(r5["data"]))

            print("ALL SCREENSHOTS CAPTURED AND PERSISTED SUCCESSFULLY!")

    finally:
        proc.terminate()


def save(filename, data):
    p1 = os.path.join(SCREENSHOTS_DIR, filename)
    with open(p1, "wb") as f:
        f.write(data)
    p2 = os.path.join(ARTIFACT_DIR, filename)
    with open(p2, "wb") as f:
        f.write(data)
    print(f"Saved {filename} ({len(data):,} bytes)")


if __name__ == "__main__":
    asyncio.run(main())
