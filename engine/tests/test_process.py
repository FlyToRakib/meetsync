import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

TOKEN = "t" * 32


def start(tmp_path: Path, token: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-m", "meetsync", "--data-dir", str(tmp_path), "--origin", "app://x"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "MEETSYNC_TOKEN": token},
    )


def test_starts_answers_and_stops_with_its_parent(tmp_path: Path) -> None:
    process = start(tmp_path, TOKEN)
    assert process.stdin is not None
    assert process.stdout is not None
    ready = json.loads(process.stdout.readline())
    request = urllib.request.Request(
        f"http://127.0.0.1:{ready['port']}/v1/status",
        headers={"authorization": f"Bearer {TOKEN}"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        assert response.status == 200
    process.stdin.close()
    assert process.wait(timeout=10) == 0
    process.stdout.close()


def test_refuses_to_start_without_a_token(tmp_path: Path) -> None:
    with start(tmp_path, "") as process:
        assert process.stdout is not None
        assert json.loads(process.stdout.readline())["code"] == "token_missing"
    assert process.returncode == 2
