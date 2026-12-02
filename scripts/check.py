# /// script
# requires-python = ">=3.11"
# ///
"""Checks the plugin before it reaches a marketplace. Exit 1 with every problem listed.

--base <git ref>: also require a higher version in plugin.json when the plugin changed since that ref.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "realytics"
PLUGIN_JSON = PLUGIN / ".claude-plugin" / "plugin.json"
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# OpenAI: provider-neutral skills, no selling or plan promotion inside the plugin.
FORBIDDEN = re.compile(r"\b(claude|anthropic|subscribe|subscriptions?|pricing plans?|upgrade to|free trial)\b", re.I)

errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def version(text: str) -> tuple[int, ...]:
    m = SEMVER.match(json.loads(text).get("version", ""))
    return tuple(map(int, m.groups())) if m else ()


def scan(f: Path) -> None:
    try:
        lines = f.read_text().splitlines()
    except UnicodeDecodeError:
        return
    for n, line in enumerate(lines, 1):
        if m := FORBIDDEN.search(line):
            err(f"{f.relative_to(ROOT)}:{n}: '{m.group(0)}' is not allowed in a marketplace package")


def check_manifests() -> None:
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    if "version" in (market["plugins"][0]):
        err("marketplace.json: keep the version only in plugin.json")
    if not version(PLUGIN_JSON.read_text()):
        err("plugin.json: version must be MAJOR.MINOR.PATCH")
    for f in (PLUGIN_JSON, *sorted((ROOT / "openai").glob("*.json"))):
        scan(f)


def check_skills() -> None:
    for skill in sorted(p for p in (PLUGIN / "skills").iterdir() if p.is_dir()):
        md = skill / "SKILL.md"
        if not md.exists():
            err(f"{skill.name}: no SKILL.md")
            continue
        text = md.read_text()
        fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        meta = dict(re.findall(r"^(\w[\w-]*):\s*(.*?)\s*$", fm.group(1), re.M)) if fm else {}
        if meta.get("name") != skill.name or not NAME.match(skill.name) or len(skill.name) > 64:
            err(f"{skill.name}: frontmatter name must equal the folder name (kebab-case, ≤64)")
        desc = meta.get("description", "")
        if desc[:1] in {">", "|"} or not 0 < len(desc) <= 1024:
            err(f"{skill.name}: description must be one line of 1–1024 characters")
        files = {f.relative_to(skill).as_posix(): f for f in skill.rglob("*") if f.is_file()}
        for f in files.values():
            scan(f)
        prov = skill / ".langfuse.json"
        if prov.exists():
            listed = json.loads(prov.read_text())["files"]
            for rel in files.keys() - listed.keys() - {".langfuse.json"}:
                err(f"{skill.name}/{rel}: not from Langfuse — a generated skill takes files only from there")
            for rel, v in listed.items():
                f = skill / rel
                if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != v["sha256"]:
                    err(f"{f.relative_to(ROOT)}: differs from Langfuse {v['prompt']} v{v['version']} — edit it there")


def check_bump(base: str) -> None:
    changed = subprocess.run(["git", "diff", "--quiet", base, "--", "plugins/realytics", "openai"], cwd=ROOT).returncode
    if changed > 1:
        sys.exit(f"git diff against '{base}' failed")
    if not changed:
        return
    old = subprocess.run(
        ["git", "show", f"{base}:{PLUGIN_JSON.relative_to(ROOT)}"], cwd=ROOT, capture_output=True, text=True
    )
    if old.returncode == 0 and version(PLUGIN_JSON.read_text()) <= version(old.stdout):
        err("the plugin or openai/ changed but plugin.json version is not higher than on the base")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base")
    args = ap.parse_args()
    check_manifests()
    check_skills()
    if args.base:
        check_bump(args.base)
    for e in errors:
        print(e, file=sys.stderr)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
