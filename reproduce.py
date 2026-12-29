"""Single public numerical reproduction entry point. Python 3.11+, standard library."""
from hashlib import file_digest
from pathlib import Path
import runpy
import sys


def main():
    if not __debug__:
        raise SystemExit("Assertions are required. Run Python without -O.")
    sys.dont_write_bytecode = True
    root = Path(__file__).resolve().parent
    checked = set()
    for line in (root / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ", 1)
        path = (root / name).resolve()
        if path in checked or not path.is_relative_to(root):
            raise SystemExit(f"Unexpected checksum path {name}")
        with path.open("rb") as stream:
            actual = file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise SystemExit(f"Checksum mismatch for {name}. Restore the distributed bytes.")
        checked.add(path)
    print(f"Verified {len(checked)} repository files.")
    for script in ("workstream-a/prompt-and-scoring/verify.py",
                   "workstream-a/tools/schedule.py",
                   "workstream-b/tools/inputs.py",
                   "scripts/reproduce.py"):
        path = root / script
        if path.resolve() not in checked:
            raise SystemExit(f"Missing checksum for {script}")
        runpy.run_path(str(path), run_name="__main__")
    print("PASS — both studies match the frozen numerical results.")


if __name__ == "__main__":
    main()
