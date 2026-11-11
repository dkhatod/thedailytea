"""The failure corpus: list, show, run."""

from __future__ import annotations

import json
import shlex
import subprocess

import env


def cmd_corpus(a) -> int:
    cdir = env.paths("corpus")
    if a.corpus_cmd == "list":
        if not cdir.exists():
            print("no corpus scenarios")
            return 0
        for f in sorted(cdir.glob("*.json")):
            try:
                s = json.loads(f.read_text())
            except Exception:
                continue
            print(f"- [{s.get('id', f.stem)}] {s.get('title', '')}")
        return 0
    if a.corpus_cmd == "show":
        for f in cdir.glob(f"*{a.id}*.json"):
            print(f.read_text())
            return 0
        return 1
    if a.corpus_cmd == "run":
        if not cdir.exists():
            print("no corpus scenarios")
            return 0
        passed = failed = 0
        for f in sorted(cdir.glob("*.json")):
            try:
                s = json.loads(f.read_text())
            except Exception:
                continue
            cmd = s.get("command")
            if not cmd:
                continue
            expected = s.get("expect_returncode", 0)
            # shlex.split, no shell: scenario commands are config, not shell text.
            r = subprocess.run(shlex.split(cmd), cwd=env.ROOT, text=True, capture_output=True)
            ok = r.returncode == expected
            print(f"[{'PASS' if ok else 'FAIL'}] {s.get('id', f.stem)}")
            if ok:
                passed += 1
            else:
                failed += 1
                print(f"       cmd: {cmd}")
                print(f"       expected rc {expected}, got {r.returncode}")
                if r.stderr:
                    print("       stderr: " + r.stderr.strip()[:300])
        print(f"\n{passed} passed, {failed} failed")
        return 0 if failed == 0 else 1
    return 0
