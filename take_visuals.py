"""
Robust CDP Screenshot Taker with timeout and logging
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
PORT = 9444
SCREENSHOTS_DIR = os.path.abspath("screenshots")
ARTIFACT_DIR = r"C:\Users\Zilola Jo'rayeva\.gemini\antigravity\brain\74d2407c-fbcf-420b-b2ed-90e08f15f3dd\screenshots"
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)


async def main():
    temp_dir = tempfile.mkdtemp()
    cmd = [
        CHROME_PATH,
        "--headless=new",
        f"--remote-debugging-port={PORT}",
        f"--user-data-dir={temp_dir}",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--remote-allow-origins=*",
        "about:blank"
    ]
    print("Launching Chrome...")
    proc = subprocess.Popen(cmd)
    try:
        ws_url = None
        for i in range(20):
            await asyncio.sleep(0.3)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=1) as resp:
                    targets = json.loads(resp.read().decode())
                    if targets:
                        ws_url = targets[0].get("webSocketDebuggerUrl")
                        if ws_url:
                            print(f"Found target URL after {i+1} attempts: {ws_url}")
                            break
            except Exception:
                pass

        if not ws_url:
            print("ERROR: No ws_url found.")
            return

        async with websockets.connect(ws_url, max_size=50 * 1024 * 1024) as ws:
            req_id = 0

            async def cdp(method, params=None):
                nonlocal req_id
                req_id += 1
                curr_id = req_id
                payload = {"id": curr_id, "method": method}
                if params:
                    payload["params"] = params
                await ws.send(json.dumps(payload))
                
                # Listen with timeout
                start = time.time()
                while time.time() - start < 15:
                    raw = await asyncio.wait_for(ws.recv(), timeout=10.0)
                    msg = json.loads(raw)
                    if msg.get("id") == curr_id:
                        if "error" in msg:
                            print(f"CDP Error for {method}:", msg["error"])
                        return msg.get("result", {})
                raise TimeoutError(f"CDP command {method} timed out")

            print("Enabling Page & Runtime...")
            await cdp("Page.enable")
            await cdp("Runtime.enable")
            await cdp("Emulation.setDeviceMetricsOverride", {
                "width": 1280,
                "height": 900,
                "deviceScaleFactor": 1,
                "mobile": False
            })

            print("Navigating to http://localhost:8501 ...")
            await cdp("Page.navigate", {"url": "http://localhost:8501"})

            print("Sleeping 6s for Streamlit app hydration...")
            await asyncio.sleep(6.0)

            # 1. Light Mode Screenshot
            print("Capturing 01_light_mode_overview.png...")
            res1 = await cdp("Page.captureScreenshot", {"format": "png"})
            data1 = base64.b64decode(res1["data"])
            save("01_light_mode_overview.png", data1)
            print(f"Saved 01_light_mode_overview.png ({len(data1)} bytes)")

            # 2. Toggle to Dark Mode
            print("Toggling to Dark Mode...")
            eval_res = await cdp("Runtime.evaluate", {
                "expression": """
                (() => {
                    const labels = Array.from(document.querySelectorAll('label'));
                    const dark = labels.find(l => l.textContent.includes('Dark'));
                    if (dark) { dark.click(); return 'clicked'; }
                    return 'not found';
                })()
                """
            })
            print("Dark toggle result:", eval_res.get("result", {}).get("value"))
            await asyncio.sleep(3.0)

            print("Capturing 02_dark_mode_overview.png...")
            res2 = await cdp("Page.captureScreenshot", {"format": "png"})
            data2 = base64.b64decode(res2["data"])
            save("02_dark_mode_overview.png", data2)
            print(f"Saved 02_dark_mode_overview.png ({len(data2)} bytes)")

            # 3. Toggle to Compare Datasets
            print("Toggling to Compare Datasets mode...")
            eval_res2 = await cdp("Runtime.evaluate", {
                "expression": """
                (() => {
                    const labels = Array.from(document.querySelectorAll('label'));
                    const cmp = labels.find(l => l.textContent.includes('Compare Datasets'));
                    if (cmp) { cmp.click(); return 'clicked'; }
                    return 'not found';
                })()
                """
            })
            print("Compare toggle result:", eval_res2.get("result", {}).get("value"))
            await asyncio.sleep(3.0)

            print("Capturing 03_compare_datasets_workspace.png...")
            res3 = await cdp("Page.captureScreenshot", {"format": "png"})
            data3 = base64.b64decode(res3["data"])
            save("03_compare_datasets_workspace.png", data3)
            print(f"Saved 03_compare_datasets_workspace.png ({len(data3)} bytes)")

            # 4. Mobile Layout
            print("Setting mobile viewport (390 x 844)...")
            await cdp("Emulation.setDeviceMetricsOverride", {
                "width": 390,
                "height": 844,
                "deviceScaleFactor": 2,
                "mobile": True
            })
            await asyncio.sleep(2.0)

            print("Capturing 04_mobile_narrow_layout.png...")
            res4 = await cdp("Page.captureScreenshot", {"format": "png"})
            data4 = base64.b64decode(res4["data"])
            save("04_mobile_narrow_layout.png", data4)
            print(f"Saved 04_mobile_narrow_layout.png ({len(data4)} bytes)")

            print("ALL SCREENSHOTS CAPTURED SUCCESSFULLY!")

    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def save(filename, content):
    p1 = os.path.join(SCREENSHOTS_DIR, filename)
    with open(p1, "wb") as f:
        f.write(content)
    p2 = os.path.join(ARTIFACT_DIR, filename)
    with open(p2, "wb") as f:
        f.write(content)


if __name__ == "__main__":
    asyncio.run(main())
