"""The page with all recordings as one HTML file. It opens by double click, without server or internet.

    PYTHONPATH=src python -m ui.export
    PYTHONPATH=src python -m ui.portable build/site RootProof.html

It holds what `ui.export` has written and checked, and nothing else.
"""

import argparse
import base64
import hashlib
import json
import re
from pathlib import Path


def _hash(text: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'"


def build(site: Path, output: Path) -> None:
    page, style, script = ((site / name).read_text(encoding="utf-8") for name in ("index.html", "style.css", "app.js"))
    if re.search(r"</style", style, re.I) or re.search(r"</script|<!--", script, re.I):
        raise ValueError("style.css or app.js would end its own element")
    overview = json.loads((site / "data/overview.json").read_text(encoding="utf-8"))
    runs = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((site / "data/runs").glob("*.json"))}
    if not runs or set(runs) != {r["id"] for r in overview["recordings"]}:
        raise ValueError("the recordings do not match the overview")
    data = json.dumps({"overview": overview, "runs": runs}, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    # Only this script and this style may run, and the page can load and send nothing.
    policy = (f"default-src 'none'; img-src data:; base-uri 'none'; form-action 'none'; "
              f"script-src {_hash(script)}; style-src {_hash(style)}")
    for old, new in (
            (r'(?<=<meta http-equiv="Content-Security-Policy" content=")[^"]*', policy),
            (r'<link rel="stylesheet" href="style\.css">', f"<style>{style}</style>"),
            (r'<script src="app\.js" defer></script>\n', ""),
            (r"</body>", f'<script type="application/json" id="recorded-data">{data}</script>\n<script>{script}</script>\n</body>')):
        page, times = re.subn(old, lambda _: new, page)
        if times != 1:
            raise ValueError(f"index.html has changed: {old} was found {times} times")
    output.write_bytes(page.encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("site", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.site, args.output)
