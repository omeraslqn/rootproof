"""Round 2: raw look at both archives, `._` names and tar headers included."""
import lzma, re, tarfile
from pathlib import Path
R = Path(__file__).resolve().parents[2]; B = R / "runs/alk_env"; RUN = "20261229T222326056259Z"
me = Path.home().name.encode()
KEY = rb"AIza[0-9A-Za-z_-]{20}|sk-[A-Za-z0-9_-]{16}|gh[pousr]_[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}|-----BEGIN|Bearer [A-Za-z0-9]|eyJ[A-Za-z0-9_-]{10,}\."
MAIL = rb"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}"
for arc, folder in ((f"counted_{RUN}.tar.xz", B / "counted" / RUN), ("dev.tar.xz", B / "dev")):
    raw = lzma.open(B / arc).read()  # headers too
    with tarfile.open(B / arc) as t:
        ms = t.getmembers(); files = {m.name: t.extractfile(m).read() for m in ms if m.isfile()}
    pre = folder.name + "/"
    disk = {pre + str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    print(arc, "files", len(files), "| equals folder", files == disk, "| ._ names", sum("/._" in "/" + m.name for m in ms),
          "| owners", {(m.uid, m.gid, m.uname, m.gname) for m in ms}, "| pax", {k for m in ms for k in m.pax_headers},
          "| odd types", sum(not (m.isfile() or m.isdir()) for m in ms))
    print("   raw stream: user name", raw.count(me), "home path", len(re.findall(rb"/Users/|/home/[a-z]", raw)),
          "key", len(re.findall(KEY, raw)), "e-mail", len(re.findall(MAIL, raw)), "/var/folders", raw.count(b"/var/folders/"))
    if folder.name == "dev": print("   runs", len({n.split("/")[1] for n in files}), "| my two", all(any(x in n for n in files) for x in ("20261229T223633004971Z", "20261229T223639944461Z")))
