"""Build the fictional, manually art-directed page studies locally."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parent
SCENARIO = EXPERIMENT.parent / "composition_workbench/scenarios/harbour-issue.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("index.html", "style.css", "study.mjs", "plan.mjs"):
        shutil.copyfile(HERE / name, args.out / name)
    shutil.copyfile(EXPERIMENT / "model.mjs", args.out / "model.mjs")
    shutil.copyfile(EXPERIMENT / "assets/street.jpg", args.out / "street.jpg")
    shutil.copyfile(SCENARIO, args.out / "scenario.json")
    print(f"Built art-directed fictional edition studies at {args.out}")


if __name__ == "__main__":
    main()
