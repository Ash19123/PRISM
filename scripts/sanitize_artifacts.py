#!/usr/bin/env python
"""Replace this machine's paths in artifacts/ with <PRISM_ROOT> before publishing, then reseal.

Run after a factory run if you intend to commit its outputs. Only path strings change;
verdicts, counts and test ids are untouched. Certificates are resealed because the seal
covers the whole document, including the recorded commands.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.models.certificate import seal, verify_seal  # noqa: E402

MARK = "<PRISM_ROOT>"


def variants() -> list[str]:
    """The project path as it can appear in text, including inside (nested) JSON strings."""
    native, posix = str(ROOT), ROOT.as_posix()
    found = {native, posix}
    for _ in range(3):
        native = json.dumps(native)[1:-1]
        found.add(native)
    return sorted(found, key=len, reverse=True)


def clean(text: str) -> str:
    for v in variants():
        text = re.sub(re.escape(v), MARK, text, flags=re.I)
    return text


def reseal(cert: dict) -> dict:
    return seal({k: v for k, v in cert.items() if k != "integrity_digest"})


def main() -> int:
    art = ROOT / "artifacts"
    changed = 0
    for p in art.rglob("*"):
        if not p.is_file() or "harbor-jobs" in p.parts:
            continue
        try:
            before = p.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        after = clean(before)
        if p.parent.name == "certificates":
            after = json.dumps(reseal(json.loads(after)), indent=2, ensure_ascii=False) + "\n"
        elif p.name == "run-snapshot.json":
            snap = json.loads(after)
            for d in snap["docs"]:
                if d["kind"] == "certificate":
                    d["body"] = json.dumps(reseal(json.loads(d["body"])), ensure_ascii=False)
                elif d["kind"] == "candidate":
                    body = json.loads(d["body"])
                    if body.get("certificate"):
                        body["certificate"] = reseal(body["certificate"])
                        d["body"] = json.dumps(body, ensure_ascii=False)
            after = json.dumps(snap, ensure_ascii=False)
        if after != before:
            p.write_bytes(after.encode("utf-8"))
            changed += 1

    # Report anything that still names this machine's user, and any broken seal.
    user = Path.home().name
    leaks = [str(p.relative_to(ROOT)) for p in art.rglob("*") if p.is_file() and "harbor-jobs" not in p.parts
             and re.search(rf"[\\/]+{re.escape(user)}[\\/]+", p.read_bytes().decode("utf-8", "ignore"), re.I)]
    broken = [p.name for p in (art / "certificates").glob("*.json")
              if not verify_seal(json.loads(p.read_text(encoding="utf-8")))]
    print(f"rewrote {changed} file(s); remaining user paths: {leaks or 'none'}; broken seals: {broken or 'none'}")
    return 1 if leaks or broken else 0


if __name__ == "__main__":
    sys.exit(main())
