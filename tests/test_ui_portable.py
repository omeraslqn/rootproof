"""The one HTML file with all recordings."""

import base64
import hashlib
import json
import re

import pytest

from runner.batch import ROOT
from ui.export import _page, export
from ui.portable import build
from ui.server import STATIC, App


def test_the_file_holds_everything_and_may_load_nothing(tmp_path):
    site, output = tmp_path / "site", tmp_path / "one.html"
    (site / "data/runs").mkdir(parents=True)
    overview = {"recordings": [{"id": "one"}]}
    (site / "data/overview.json").write_text(json.dumps(overview))
    (site / "index.html").write_text(_page(1))
    for name in ("app.js", "style.css"):
        (site / name).write_bytes((STATIC / name).read_bytes())
    with pytest.raises(ValueError, match="overview"):
        build(site, output)
    run = {"text": "</script><script>alert(1)</script> \u0130stanbul"}
    (site / "data/runs/one.json").write_text(json.dumps(run))
    build(site, output)
    page = output.read_text(encoding="utf-8")
    assert 'src="' not in page.split('id="recorded-data">')[0] and 'href="style.css"' not in page
    data = page.split('id="recorded-data">')[1].split("</script>")[0]
    assert "<" not in data and json.loads(data) == {"overview": overview, "runs": {"one": run}}
    policy = re.search(r'Content-Security-Policy" content="([^"]*)', page)[1]
    assert policy.startswith("default-src 'none'; img-src data:;") and "connect-src" not in policy and "unsafe" not in policy
    for tag in ("script", "style"):
        content = re.search(f"<{tag}>(.*?)</{tag}>", page, re.S)[1]
        assert f"{tag}-src 'sha256-{base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()}'" in policy


def test_the_file_in_the_repository_is_made_from_the_present_page_and_records(tmp_path):
    export(App(tmp_path / "home", ledger=tmp_path / "ledger"), tmp_path / "site", tmp_path / "no.env", names=set())
    build(tmp_path / "site", tmp_path / "one.html")
    assert (tmp_path / "one.html").read_bytes() == (ROOT / "RootProof.html").read_bytes(), "build it again, see ui/portable.py"
