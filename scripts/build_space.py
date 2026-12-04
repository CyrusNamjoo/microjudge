"""Assemble the Hugging Face Space folder: space/ files + vendored microjudge package + policy.

    python scripts/build_space.py        # -> dist/hf_space/  (upload its contents to the Space)
"""

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "hf_space"
KEEP = ["__init__.py", "schema.py", "policy.py", "service.py", "calibration.py",
        "eval/__init__.py", "eval/metrics.py",
        "verifiers/__init__.py", "verifiers/base.py", "verifiers/hhem.py"]


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "configs").mkdir(parents=True)
    for f in ("app.py", "requirements.txt", "README.md"):
        shutil.copy(ROOT / "space" / f, OUT / f)
    shutil.copy(ROOT / "configs" / "policy.json", OUT / "configs" / "policy.json")
    for rel in KEEP:
        src = ROOT / "src" / "microjudge" / rel
        dst = OUT / "microjudge" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.exists():
            shutil.copy(src, dst)
        else:
            dst.write_text("")
    print(f"Space folder ready: {OUT}")
    for p in sorted(OUT.rglob("*")):
        if p.is_file():
            print("  ", p.relative_to(OUT))


if __name__ == "__main__":
    main()
