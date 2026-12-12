"""Exercise the skill as installed, including its privacy boundary."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "skills/inboxfound/scripts/preview.py"


@pytest.mark.parametrize(("source", "header", "row"), [
    ("apollo", "Email,Email Status,Primary Email Catch-all Status", "unverified,Yes"),
    ("millionverifier", "Email,MV Result,Quality", "catch_all,risky"),
    ("zerobounce", "Email,ZB Status,ZB Sub Status", "unknown,timeout"),
    ("generic", "Work Email,Status,Other", "accept-all,extra"),
])
def test_preview_private(tmp_path, source, header, row):
    data = tmp_path / "input.csv"
    data.write_text("\ufeff" + header + "\n" + "\n".join([
        "check@example.org," + row,
        "repeat@example.org," + row,
        "REPEAT@example.org,valid,skip",
        "=skip@example.org," + row,
    ]), encoding="utf-8")
    output = tmp_path / "private.csv"
    args = [sys.executable, str(SCRIPT), str(data), "--verify-micros", "2000", "--source", source]
    preview = subprocess.run(args, capture_output=True, text=True, check=True)
    assert json.loads(preview.stdout) == dict(rows=4, eligible=1, unresolved=3, unresolved_percent=75,
                                              excluded_unresolved=2, maximum_usd="0.002")
    assert not output.exists()
    args.extend(["--output", str(output)])
    result = subprocess.run(args, capture_output=True, text=True, check=True)
    assert "@" not in result.stdout + result.stderr
    assert output.read_text().splitlines()[1].split(",")[0] == "check@example.org"
    assert len(output.read_text().splitlines()) == 2
    assert "extra" not in output.read_text()
    assert subprocess.run(args, capture_output=True).returncode != 0


def test_conflicting_headers(tmp_path):
    data = tmp_path / "input.csv"
    data.write_text("email,status,result\nrow@example.org,valid,unknown")
    run = subprocess.run([sys.executable, str(SCRIPT), str(data)], capture_output=True, text=True)
    assert run.returncode != 0
    assert "@" not in run.stdout + run.stderr
