"""Pack the records without the owner's account name: python runs/alk_env/pack.py"""
import tarfile
from pathlib import Path

HERE = Path(__file__).parent


def clean(member):
    member.uid = member.gid = 0
    member.uname = member.gname = ""
    return member


def pack(target, folders, base):
    with tarfile.open(HERE / target, "w:xz") as tar:
        for folder in folders:
            tar.add(folder, arcname=str(folder.relative_to(base)), filter=clean)


pack("dev.tar.xz", [HERE / "dev"], HERE)
if (HERE / "gemini").is_dir():
    pack("gemini.tar.xz", [HERE / "gemini"], HERE)
for run in sorted((HERE / "counted").iterdir()):
    if run.is_dir():
        pack(f"counted_{run.name}.tar.xz", [run], HERE / "counted")
