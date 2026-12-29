# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Checks the plugin before it reaches a marketplace. Exit 1 with every problem listed.

--base <git ref>: also require a higher version in plugin.json when the plugin changed since that ref.
--channel dev: the develop branch, synced from the dev server; its version ends in -dev and the plugin connects
the dev server. Production (the default) has neither.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "realytics"
PLUGIN_JSON = PLUGIN / ".claude-plugin" / "plugin.json"
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)(-dev)?$")
SERVER = {"prod": "https://mcp.realytics.com/mcp", "dev": "https://mcp.dev.rint.rea/mcp"}
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# OpenAI: provider-neutral skills, no selling or plan promotion inside the plugin. `.claude-plugin/` is a path.
FORBIDDEN = re.compile(
    r"\b(claude(?!-plugin/)|anthropic|subscribe|subscriptions?|pricing plans?|upgrade to|free trial)\b", re.I
)
# Claude directory: a word check refuses a plugin whose text looks like a shell variable or a character code.
CODE_LIKE = re.compile(r"\$\{?[A-Za-z_]|%\w+%|&#?\w+;")

errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def version(text: str) -> tuple[int, ...]:
    m = SEMVER.match(json.loads(text).get("version", ""))
    return tuple(map(int, m.groups()[:3])) if m else ()


def scan(f: Path) -> None:
    try:
        lines = f.read_text().splitlines()
    except UnicodeDecodeError:
        return
    for n, line in enumerate(lines, 1):
        if m := FORBIDDEN.search(line):
            err(f"{f.relative_to(ROOT)}:{n}: '{m.group(0)}' is not allowed in a marketplace package")
        if f.is_relative_to(PLUGIN) and (m := CODE_LIKE.search(line)):
            err(f"{f.relative_to(ROOT)}:{n}: '{m.group(0)}' reads as a shell variable or a character code")


def check_manifests(channel: str) -> None:
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
    if "version" in (market["plugins"][0]):
        err("marketplace.json: keep the version only in plugin.json")
    v = json.loads(PLUGIN_JSON.read_text()).get("version", "")
    if not version(PLUGIN_JSON.read_text()) or v.endswith("-dev") != (channel == "dev"):
        suffix = "-dev" if channel == "dev" else ""
        err(f"plugin.json: version must be MAJOR.MINOR.PATCH{suffix} on the {channel} channel")
    url = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]["realytics"]["url"]
    if url != SERVER[channel]:
        err(f".mcp.json: the {channel} channel connects {SERVER[channel]}, not {url}")
    for f in (PLUGIN_JSON, PLUGIN / "README.md", *sorted((ROOT / "openai").glob("*.json"))):
        scan(f)


def check_skills() -> None:
    for skill in sorted(p for p in (PLUGIN / "skills").iterdir() if p.is_dir()):
        md = skill / "SKILL.md"
        if not md.exists():
            err(f"{skill.name}: no SKILL.md")
            continue
        text = md.read_text()
        fm = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        try:
            meta = yaml.safe_load(fm.group(1)) if fm else {}
        except yaml.YAMLError as e:
            err(f"{skill.name}: frontmatter is not valid YAML: {e}")
            continue
        meta = meta if isinstance(meta, dict) else {}
        if meta.get("name") != skill.name or not NAME.match(skill.name) or len(skill.name) > 64:
            err(f"{skill.name}: frontmatter name must equal the folder name (kebab-case, ≤64)")
        desc = str(meta.get("description") or "")
        if not 0 < len(desc) <= 1024:
            err(f"{skill.name}: description must have 1–1024 characters")
        files = {f.relative_to(skill).as_posix(): f for f in skill.rglob("*") if f.is_file()}
        for f in files.values():
            scan(f)
        prov = skill / ".mcp-skills.json"
        if prov.exists():
            listed = json.loads(prov.read_text())["files"]
            for rel in files.keys() - listed.keys() - {".mcp-skills.json"}:
                err(f"{skill.name}/{rel}: not from the server — a generated skill takes files only from there")
            for rel, digest in listed.items():
                f = skill / rel
                if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != digest:
                    err(f"{f.relative_to(ROOT)}: differs from the server copy — edit the skill in Langfuse")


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
    ap.add_argument("--channel", choices=sorted(SERVER), default="prod")
    args = ap.parse_args()
    check_manifests(args.channel)
    check_skills()
    if args.base:
        check_bump(args.base)
    for e in errors:
        print(e, file=sys.stderr)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
