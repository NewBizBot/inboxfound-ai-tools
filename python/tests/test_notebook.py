import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2] / "notebooks"


def test_notebook_matches_skill_and_runs_without_uploads_or_network():
    saved = json.loads((ROOT / "InboxFound_CSV_Audit.ipynb").read_text())
    assert saved == runpy.run_path(str(ROOT / "build_audit.py"))["generate"]()
    for fmt in ["apollo", "zerobounce", "millionverifier", "generic"]:
        scope = {}
        for cell in saved["cells"]:
            if cell["cell_type"] != "code":
                continue
            assert not cell["outputs"]
            code = "".join(cell["source"]).replace('source = "zerobounce"', f'source = "{fmt}"')
            exec(code, scope)
        assert scope["upload_file"] is scope["download_csv"] is False
        assert scope["summary"]["unresolved"] == 4
        assert len(scope["eligible"]) == 2
