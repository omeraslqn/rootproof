"""Check the full suite's exit status without starting any services or tests."""

from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path("runs/stageB/tests/full_run.sh")


class FullRunTest(unittest.TestCase):
    def test_each_part_can_fail_the_suite(self):
        for failed in ("none", "a", "b", "c", "abc"):
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "tests").mkdir()
                for test in (ROOT / "tests").glob("test_*.py"):
                    (root / "tests" / test.name).touch()
                script = root / SCRIPT
                script.parent.mkdir(parents=True)
                source = (ROOT / SCRIPT).read_text()
                source = source.replace("sandbox-exec ", 'fake_attempt "$1" ')
                self.assertNotIn("sandbox-exec", source)
                script.write_text("""
git() { return 0; }
fake_attempt() {
  print "simulated peak" > "$here/full_peak_$stamp.txt"
  print "simulated part $1"
  [[ $FAILED != *$1* ]]
}
""" + source)
                monitor = root / ".venv/bin/python"
                monitor.parent.mkdir(parents=True)
                monitor.write_text('#!/bin/sh\nexec /bin/sleep 10\n')
                monitor.chmod(0o700)
                result = subprocess.run(
                    ["/bin/zsh", "-f", str(script)], cwd=root, text=True, capture_output=True,
                    env={"PATH": "/bin:/usr/bin", "HOME": tmp, "TMPDIR": tmp, "FAILED": failed},
                    timeout=15,
                )
                for part in "abc":
                    code = int(part in failed)
                    self.assertIn(f"{part} exit {code}: simulated part {part}", result.stdout, result)
                self.assertEqual(result.returncode, int(failed != "none"), result)


if __name__ == "__main__":
    unittest.main()
