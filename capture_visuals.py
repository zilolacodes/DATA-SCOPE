"""
Automated Visual Evidence Capture via Chrome DevTools Protocol (CDP)
Connects directly to Chrome headless instance to capture authentic screenshots
of the live Streamlit application in Light Mode, Dark Mode, and Mobile viewport.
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

SCREENSHOTS_DIR = os.path.abspath("screenshots")
ARTIFACT_DIR = r"C:\Users\Zilola Jo'rayeva\.gemini\antigravity\brain\74d2407c-fbcf-420b-b2ed-90e08f15f3dd\screenshots"
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9333


async def capture_cdp_screenshots():
    temp_dir = tempfile.mkdtemp()
    cmd = [
        CHROME_PATH,
        "--headless=new",
        f"--remote-debugging-port={PORT}",
        f"--user-data-dir={temp_dir}",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "about:blank"
    ]
    
    print(f"Launching Chrome CDP on port {PORT}...")
    proc = subprocess.Popen(cmd)
    try:
        # Wait for Chrome DevTools server
        ws_url = None
        for _ in range(25):
            time.sleep(0.4)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=2) as resp:
                    data = json.loads(resp.read().decode())
                    if data and len(data) > 0:
                        ws_url = data[0].get("webSocketDebuggerUrl")
                        if ws_url:
                            break
            except Exception:
                continue

        if not ws_url:
            print("Failed to connect to Chrome DevTools endpoint.")
            return False

        print(f"Connecting to CDP WebSocket: {ws_url}")
        async with websockets.connect(ws_url, max_size=20 * 1024 * 1024) as ws:
            msg_id = 0

            async def send_cmd(method, params=None):
                nonlocal msg_id
                msg_id += 1
                payload = {"id": msg_id, "method": method}
                if params:
                    payload["params"] = params
                await ws.send(json.dumps(payload))
                while True:
                    res = json.loads(await ws.recv())
                    if res.get("id") == msg_id:
                        return res.get("result", {})

            await send_cmd("Page.enable")
            await send_cmd("Emulation.setDeviceMetricsOverride", {
                "width": 1280,
                "height": 900,
                "deviceScaleFactor": 1,
                "mobile": False
            })

            # Navigate to Data-Scope app
            print("Navigating to http://localhost:8501 ...")
            await send_cmd("Page.navigate", {"url": "http://localhost:8501"})
            
            # Wait for Streamlit React rendering & WebSocket connect
            print("Waiting for Streamlit app hydration (5s)...")
            await asyncio.sleep(5.0)

            # 1. Capture Light Mode Overview
            snap1 = await send_cmd("Page.captureScreenshot", {"format": "png"})
            b1 = base64.b64decode(snap1.get("data", ""))
            save_screenshot("01_light_mode_overview.png", b1)
            print("[CAPTURED] 01_light_mode_overview.png")

            # 2. Switch to Dark Mode via JS click
            print("Toggling to Dark Mode...")
            await send_cmd("Runtime.evaluate", {
                "expression": """
                const radios = Array.from(document.querySelectorAll('div[data-testid="stRadio"] label'));
                const darkRadio = radios.find(l => l.innerText.includes('Dark'));
                if (darkRadio) darkRadio.click();
                """
            })
            await asyncio.sleep(2.5)

            snap2 = await send_cmd("Page.captureScreenshot", {"format": "png"})
            b2 = base64.b64decode(snap2.get("data", ""))
            save_screenshot("02_dark_mode_overview.png", b2)
            print("[CAPTURED] 02_dark_mode_overview.png")

            # 3. Switch to Compare Datasets mode
            print("Switching to Compare Datasets Workspace...")
            await send_cmd("Runtime.evaluate", {
                "expression": """
                const radios = Array.from(document.querySelectorAll('div[data-testid="stRadio"] label'));
                const cmpRadio = radios.find(l => l.innerText.includes('Compare Datasets'));
                if (cmpRadio) cmpRadio.click();
                """
            })
            await asyncio.sleep(2.5)

            snap3 = await send_cmd("Page.captureScreenshot", {"format": "png"})
            b3 = base64.b64decode(snap3.get("data", ""))
            save_screenshot("03_compare_datasets_workspace.png", b3)
            print("[CAPTURED] 03_compare_datasets_workspace.png")

            # 4. Mobile / Narrow-screen layout (390 x 844)
            print("Simulating Mobile Viewport (390 x 844)...")
            await send_cmd("Emulation.setDeviceMetricsOverride", {
                "width": 390,
                "height": 844,
                "deviceScaleFactor": 2,
                "mobile": True
            })
            await asyncio.sleep(1.5)

            snap4 = await send_cmd("Page.captureScreenshot", {"format": "png"})
            b4 = base64.b64decode(snap4.get("data", ""))
            save_screenshot("04_mobile_narrow_layout.png", b4)
            print("[CAPTURED] 04_mobile_narrow_layout.png")

        return True

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def save_screenshot(filename: str, img_bytes: bytes):
    p1 = os.path.join(SCREENSHOTS_DIR, filename)
    with open(p1, "wb") as f:
        f.write(img_bytes)

    p2 = os.path.join(ARTIFACT_DIR, filename)
    with open(p2, "wb") as f:
        f.write(img_bytes)


if __name__ == "__main__":
    asyncio.run(capture_cdp_screenshots())
