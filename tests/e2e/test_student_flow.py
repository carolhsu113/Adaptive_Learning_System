"""Shared browser environment for the current student workspace tests."""

from __future__ import annotations

import socket
import time
from pathlib import Path
from threading import Thread

import pytest
import uvicorn
from playwright.sync_api import sync_playwright

from app.api import create_app
from app.contracts import SkillIdentity


class Runtime:
    def invoke(self, invocation):
        if invocation.student_input:
            return {"student_visible_text": "", "teaching_status": "natural_end", "teaching_progress": {"checkpoint": "finished"}}
        return {"student_visible_text": "请检查 <script>alert(1)</script> 这一行。", "teaching_status": "continue", "teaching_progress": {"checkpoint": "examining"}}


@pytest.fixture
def student_page(tmp_path, request):
    skill = SkillIdentity(id="SK-01", version="2.0", package_sha256="a" * 64)
    app = create_app(data_dir=tmp_path, skill=skill, runtime=getattr(request, "param", None) or Runtime(), model="test-model")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 5
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.01)
    assert server.started
    try:
        with sync_playwright() as playwright:
            chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
            browser = playwright.chromium.launch(headless=True, executable_path=str(chrome) if chrome.is_file() else None)
            page = browser.new_page()
            yield page, f"http://127.0.0.1:{port}", tmp_path
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
