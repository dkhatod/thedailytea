"""Build the image-aware fictional edition into a caller-selected directory."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parent
SCENARIO = EXPERIMENT.parent / "composition_workbench/scenarios/harbour-issue.json"


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("index.html", "style.css", "edition.mjs", "plan.mjs", "survey.svg"):
        shutil.copyfile(HERE / name, out / name)
    shutil.copyfile(EXPERIMENT / "model.mjs", out / "model.mjs")
    shutil.copyfile(EXPERIMENT / "assets/street.jpg", out / "street.jpg")
    shutil.copyfile(SCENARIO, out / "scenario.json")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build(args.out)
    print(f"Built the fictional image-aware edition at {args.out}")


if __name__ == "__main__":
    main()
