"""Build the fictional experimental reader into an isolated local directory."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCENARIO = HERE.parent / "composition_workbench/scenarios/harbour-issue.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--scenario", type=Path, default=SCENARIO)
    args = parser.parse_args()
    scenario = json.loads(args.scenario.read_text())
    args.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("index.html", "style.css", "reader.mjs", "model.mjs"):
        shutil.copyfile(HERE / name, args.out / name)
    (args.out / "scenario.json").write_text(json.dumps(scenario, ensure_ascii=False))
    print(f"Built {len(scenario['items'])} selected items in {args.out}")


if __name__ == "__main__":
    main()
