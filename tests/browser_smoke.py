import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
TMP = Path("/private/tmp/reelmaker-browser-smoke")
FRONTEND_URL = os.getenv("REELMAKER_FRONTEND_URL", "http://127.0.0.1:3000").rstrip("/")
API_URL = os.getenv("REELMAKER_API_URL", "http://localhost:8000/api/v1").rstrip("/")

sys.path.insert(0, str(BACKEND))
from services.media_tools import get_ffmpeg_command  # noqa: E402


def api_json(path: str):
    with urllib.request.urlopen(f"{API_URL}{path}", timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def wait_for_api(predicate, timeout: float = 30.0, interval: float = 0.5):
    deadline = time.time() + timeout
    last_value = None
    while time.time() < deadline:
        last_value = predicate()
        if last_value:
            return last_value
        time.sleep(interval)
    raise AssertionError(f"Timed out waiting for API condition. Last value: {last_value!r}")


def make_fixtures():
    TMP.mkdir(parents=True, exist_ok=True)
    video_path = TMP / "sample-reel-source.mp4"
    srt_path = TMP / "sample-reel-source.srt"

    subprocess.run(
        [
            get_ffmpeg_command(),
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=720x1280:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=880:sample_rate=44100",
            "-t",
            "8",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(video_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    srt_path.write_text(
        """1
00:00:00,500 --> 00:00:01,500
This is the hook that stops the scroll.

2
00:00:01,600 --> 00:00:02,600
The insight is simple and useful.

3
00:00:02,700 --> 00:00:03,700
Creators can turn one podcast into many reels.

4
00:00:03,800 --> 00:00:04,800
The best clips start with a strong promise.

5
00:00:04,900 --> 00:00:07,500
Then they give context quickly and end cleanly.
""",
        encoding="utf-8",
    )
    return video_path, srt_path


def main():
    video_path, srt_path = make_fixtures()
    run_id = int(time.time())
    title = f"Smoke Test Reel Episode {run_id}"
    console_errors = []
    page_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.set_default_timeout(15_000)
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))

        page.goto(FRONTEND_URL, wait_until="networkidle")
        expect(page.get_by_role("heading", name="Dashboard", exact=True)).to_be_visible()

        for route, heading in [
            ("/episodes", "Episodes"),
            ("/clips", "Clips"),
            ("/performance", "Performance Tracking"),
            ("/settings", "Settings"),
        ]:
            page.goto(f"{FRONTEND_URL}{route}")
            page.wait_for_load_state("networkidle")
            expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()

        page.goto(f"{FRONTEND_URL}/episodes/new", wait_until="networkidle")
        expect(page.get_by_role("heading", name="Add New Episode", exact=True)).to_be_visible()
        page.get_by_placeholder("Enter episode title...").fill(title)
        page.locator('input[type="file"][accept="video/*"]').set_input_files(str(video_path))
        page.locator('input[type="file"][accept=".srt,.vtt"]').set_input_files(str(srt_path))
        page.get_by_role("button", name="Create Episode").click()
        page.wait_for_url(re.compile(r"/episodes/\d+$"), timeout=20_000)
        episode_id = int(page.url.rstrip("/").split("/")[-1])
        expect(page.get_by_role("heading", name=title)).to_be_visible()

        page.get_by_role("button", name=re.compile("Start AI Analysis")).click()
        segments = wait_for_api(
            lambda: api_json(f"/segments/?episode_id={episode_id}&limit=50") or None,
            timeout=30,
        )
        assert len(segments) >= 1, "Expected at least one generated segment"

        page.reload(wait_until="networkidle")
        page.get_by_role("button", name=re.compile("Approve All")).click()
        approved = wait_for_api(
            lambda: [
                segment
                for segment in api_json(f"/segments/?episode_id={episode_id}&limit=50")
                if segment["status"] == "approved"
            ]
            or None,
            timeout=15,
        )
        assert len(approved) >= 1, "Expected at least one approved segment"

        page.reload(wait_until="networkidle")
        page.get_by_role("button", name=re.compile(r"Generate \d+ Clips")).click()
        ready_clips = wait_for_api(
            lambda: [
                clip
                for clip in api_json(f"/clips/?episode_id={episode_id}")
                if clip["status"] == "ready"
            ]
            or None,
            timeout=45,
        )
        assert len(ready_clips) >= 1, "Expected at least one ready generated clip"

        page.goto(f"{FRONTEND_URL}/clips", wait_until="networkidle")
        expect(page.get_by_text("READY").first).to_be_visible()
        page.screenshot(path=str(TMP / "reelmaker-smoke.png"), full_page=True)

        browser.close()

    ignored_console = [
        error
        for error in console_errors
        if "favicon" not in error and "ResizeObserver loop" not in error
    ]
    if page_errors or ignored_console:
        raise AssertionError(
            f"Browser errors detected. page_errors={page_errors!r} console_errors={ignored_console!r}"
        )

    print(
        json.dumps(
            {
                "episode_id": episode_id,
                "segments": len(segments),
                "approved": len(approved),
                "ready_clips": len(ready_clips),
                "screenshot": str(TMP / "reelmaker-smoke.png"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
