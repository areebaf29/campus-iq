"""Capture real screenshots of the running CampusIQ app.

Starts Streamlit, drives the real UI with Playwright against the system Chrome,
attaches the sample PDF through the composer's own file control, asks two
questions and screenshots the empty state and the answered thread.

Everything happens inside one process because the Streamlit server must be alive
while the browser is attached.

Usage: python tools/capture_app.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import requests
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PORT = 8531
BASE = f"http://127.0.0.1:{PORT}"
PDF = ROOT / "data" / "documents" / "osmania_ai_ds.pdf"
OUT = Path("/downloads")
START = time.time()


def log(message: str) -> None:
    print(f"[{time.time() - START:6.1f}s] {message}", flush=True)


def wait_for_server(timeout: float = 45.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if requests.get(BASE, timeout=2).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.5)
    raise SystemExit("Streamlit did not start in time")


def main() -> int:
    env = {
        **os.environ,
        "CAMPUSIQ_RUNTIME": "llamacpp",
        "CAMPUSIQ_MODEL_PATH": "/tmp/models/qwen1.5b.gguf",
        "CAMPUSIQ_EMBED_BACKEND": "llamacpp",
        "CAMPUSIQ_EMBED_PATH": "/tmp/models/nomic.gguf",
        "CAMPUSIQ_THREADS": "1",
        "CAMPUSIQ_EVIDENCE_TOKENS": "600",
        "CAMPUSIQ_MAX_TOKENS": "160",
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "app.py",
         "--server.port", str(PORT), "--server.headless", "true",
         "--browser.gatherUsageStats", "false"],
        cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        wait_for_server()
        log("streamlit up")
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", args=["--no-sandbox"])
            page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
            page.goto(BASE, wait_until="domcontentloaded")
            page.wait_for_selector("text=Attach a PDF and ask a question.", timeout=45000)
            log("empty state rendered")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(OUT / "app_empty_real.png"))
            log("empty state captured")

            # attach through the composer's own file control
            file_input = page.locator("input[type=file]").first
            file_input.set_input_files(str(PDF))
            log("file set")
            page.wait_for_timeout(1500)
            # the attachment rides with a composer submission
            composer = page.get_by_placeholder("Ask a question about the document")
            composer.click()
            composer.press("Enter")
            log("attachment submitted")
            page.wait_for_selector("text=74 chunks", timeout=60000)
            log("document indexed and shown")

            composer = page.get_by_placeholder("Ask a question about the document")
            composer.fill("What is the course code for the Machine Learning course in semester VI?")
            composer.press("Enter")
            log("first question sent")
            page.wait_for_selector("text=PC601AD", timeout=75000)
            log("first answer rendered")

            composer = page.get_by_placeholder("Ask a question about the document")
            composer.fill("Which three algorithms are named in the course objectives of Foundation of Data Science?")
            composer.press("Enter")
            log("second question sent")
            page.wait_for_selector("text=not in the retrieved evidence", timeout=75000)
            log("second answer rendered with the citation warning")
            page.wait_for_timeout(1200)
            page.screenshot(path=str(OUT / "app_thread_real.png"), full_page=False)
            log("thread captured")
            browser.close()
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
