"""
Run every program of the course, and compare what it prints with the files in expected/.

    python check.py              all of them
    python check.py 08 23        only these films
    python check.py --write      keep what they print now

Names that the coordinator makes up, times and fingerprints are different every
time, so they are compared as "...".
"""
import difflib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
EXPECTED = HERE / "expected"

DIFFERENT_EVERY_TIME = [
    r"\b(tsk|art|dlb|hof)_[0-9A-Z]{26}\b",              # names of tasks and other things
    r"\b[0-9a-f]{32}\b",                                # names of messages
    r"\b20\d\d-\d\d-\d\dT[\d:.]+Z",                     # times
    r"(?<=sha256:)[0-9a-f]+", r"(?<=ed25519:)[\w-]+",   # fingerprints and signatures
    r"(?<=Key )[\w-]{43}",                              # names of keys
]


def steady(text):
    for pattern in DIFFERENT_EVERY_TIME:
        text = re.sub(pattern, "...", text)
    return text


def run(program):
    with_what = ["node"] if program.suffix == ".mjs" else [sys.executable]
    environment = {**os.environ, "PYTHONIOENCODING": "utf-8", "NODE_NO_WARNINGS": "1"}
    done = subprocess.run(with_what + [program.name], cwd=HERE, env=environment, timeout=180,
                          capture_output=True, text=True, encoding="utf-8")
    return done.returncode, done.stdout, done.stderr


def main():
    wanted = [word.zfill(2) for word in sys.argv[1:] if word.isdigit()]
    write = "--write" in sys.argv
    has_node = shutil.which("node") and (HERE / "node_modules").exists()
    wrong = 0
    for program in sorted(HERE.glob("[0-9][0-9]_*.*")):
        if program.suffix not in (".py", ".mjs") or (wanted and program.name[:2] not in wanted):
            continue
        if program.suffix == ".mjs" and not has_node:
            print(f"  left out  {program.name}: it needs Node.js 22, and npm install")
            continue
        code, printed, errors = run(program)
        kept = EXPECTED / (program.name + ".txt")
        if write and code == 0:
            EXPECTED.mkdir(exist_ok=True)
            kept.write_text(printed.strip("\n") + "\n", encoding="utf-8")
        was = kept.read_text(encoding="utf-8") if kept.exists() else ""
        same = steady(printed).strip() == steady(was).strip()
        print(f"  {'fine' if code == 0 and same else 'WRONG':9} {program.name}")
        if code != 0:
            print(errors)
        elif not same:
            before, now = steady(was).strip().splitlines(), steady(printed).strip().splitlines()
            print("\n".join(difflib.unified_diff(before, now, "expected", "printed", lineterm="")))
        wrong += code != 0 or not same
    raise SystemExit(f"{wrong} of them went wrong." if wrong else 0)


if __name__ == "__main__":
    main()
