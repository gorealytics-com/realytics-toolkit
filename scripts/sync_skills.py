# /// script
# requires-python = ">=3.11"
# ///
"""Pull the skills listed in skills.txt from Langfuse into the plugin and bump its version.

Langfuse (project atlas-ai-sdk, the same skills atlas-chat serves) owns the text: prompt `skills/<id>/SKILL` is
SKILL.md, `skills/<id>/<path>` is any other file. The copies here are build output; `.langfuse.json` in each skill
records the prompt versions and file hashes, and check.py rejects hand edits.

Bump: a skill removed → major, added → minor, text changed → patch. Prints the bump (or nothing) for CI.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import ssl
import sys
import urllib.parse
import urllib.request
from base64 import b64encode
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "realytics"
SKILLS = PLUGIN / "skills"
PLUGIN_JSON = PLUGIN / ".claude-plugin" / "plugin.json"
ALLOWLIST = ROOT / "skills.txt"
CHANGELOG = ROOT / "CHANGELOG.md"
PROVENANCE = ".langfuse.json"
SKILL_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class Langfuse:
    def __init__(self) -> None:
        try:
            self.base = os.environ["LANGFUSE_BASE_URL"].rstrip("/")
            pk, sk = os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"]
        except KeyError as e:
            sys.exit(f"missing env {e}")
        self.auth = "Basic " + b64encode(f"{pk}:{sk}".encode()).decode()
        self.ctx = ssl.create_default_context(cafile=os.environ.get("LANGFUSE_CA_FILE") or None)

    def get(self, path: str) -> dict:
        req = urllib.request.Request(self.base + path, headers={"Authorization": self.auth})
        with urllib.request.urlopen(req, timeout=60, context=self.ctx) as r:
            return json.load(r)

    def names(self, label: str) -> list[str]:
        out, page = [], 1
        while True:
            r = self.get(f"/api/public/v2/prompts?label={urllib.parse.quote(label)}&limit=100&page={page}")
            out += [p["name"] for p in r["data"]]
            if page >= r["meta"].get("totalPages", 1):
                return out
            page += 1

    def prompt(self, name: str, label: str) -> dict:
        q = urllib.parse.quote(name, safe="")
        r = self.get(f"/api/public/v2/prompts/{q}?label={urllib.parse.quote(label)}")
        if r.get("type") != "text":
            sys.exit(f"{name}: expected a text prompt, got {r.get('type')}")
        return r


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize(text: str) -> bytes:
    """Langfuse text as written to disk: LF line ends, one final newline."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return (text if text.endswith("\n") else text + "\n").encode()


def generated() -> dict[str, dict[str, str]]:
    """Generated skills on disk: id → {relative path: sha256}."""
    out = {}
    for prov in SKILLS.glob(f"*/{PROVENANCE}"):
        out[prov.parent.name] = {f: v["sha256"] for f, v in json.loads(prov.read_text())["files"].items()}
    return out


def frontmatter_name(text: str) -> str | None:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    n = m and re.search(r"^name:\s*(.+?)\s*$", m.group(1), re.M)
    return n.group(1).strip("\"'") if n else None


def fetch(lf: Langfuse, ids: list[str], label: str) -> dict[str, dict[str, tuple[bytes, str, int]]]:
    """id → {relative path: (text, prompt name, prompt version)}; fails on a missing or inconsistent skill."""
    names = lf.names(label)
    out = {}
    for sid in ids:
        files = {}
        for name in sorted(n for n in names if n.startswith(f"skills/{sid}/")):
            rel = name.removeprefix(f"skills/{sid}/")
            p = lf.prompt(name, label)
            files["SKILL.md" if rel == "SKILL" else rel] = (normalize(p["prompt"]), name, p["version"])
        if "SKILL.md" not in files:
            sys.exit(f"skills/{sid}/SKILL has no '{label}' version in Langfuse")
        if frontmatter_name(files["SKILL.md"][0].decode()) != sid:
            sys.exit(f"skills/{sid}/SKILL: frontmatter name must be '{sid}'")
        out[sid] = files
    return out


def write(fetched: dict[str, dict[str, tuple[bytes, str, int]]], label: str) -> None:
    for sid in generated():
        shutil.rmtree(SKILLS / sid)
    for sid, files in fetched.items():
        d = SKILLS / sid
        if d.exists():
            sys.exit(f"{d.relative_to(ROOT)} exists and is not generated: rename the Langfuse skill or the local one")
        prov = {"source": "langfuse", "label": label, "files": {}}
        for rel, (text, name, version) in files.items():
            f = d / rel
            if not f.resolve().is_relative_to(d.resolve()):
                sys.exit(f"{name}: path escapes the skill folder")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(text)
            prov["files"][rel] = {"prompt": name, "version": version, "sha256": sha(text)}
        (d / PROVENANCE).write_text(json.dumps(prov, indent=2) + "\n")


def bump_kind(before: dict, after: dict) -> str | None:
    if before.keys() - after.keys():
        return "major"
    if after.keys() - before.keys():
        return "minor"
    return "patch" if before != after else None


def bump(kind: str) -> str:
    meta = json.loads(PLUGIN_JSON.read_text())
    major, minor, patch = map(int, meta["version"].split("."))
    major, minor, patch = {
        "major": (major + 1, 0, 0),
        "minor": (major, minor + 1, 0),
        "patch": (major, minor, patch + 1),
    }[kind]
    meta["version"] = f"{major}.{minor}.{patch}"
    PLUGIN_JSON.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")
    return meta["version"]


def changelog(version: str, before: dict, after: dict) -> None:
    lines = [f"- added `{s}`" for s in sorted(after.keys() - before.keys())]
    lines += [f"- removed `{s}`" for s in sorted(before.keys() - after.keys())]
    lines += [f"- updated `{s}`" for s in sorted(before.keys() & after.keys()) if before[s] != after[s]]
    entry = f"## {version} — {datetime.now(UTC):%Y-%m-%d}\n\n" + "\n".join(lines) + "\n\n"
    head = "# Changelog\n\n"
    old = CHANGELOG.read_text().removeprefix(head) if CHANGELOG.exists() else ""
    CHANGELOG.write_text(head + entry + old)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--label", default="production")
    ap.add_argument("--dry-run", action="store_true", help="print the bump, change nothing")
    args = ap.parse_args()

    ids = [s for s in (ln.split("#")[0].strip() for ln in ALLOWLIST.read_text().splitlines()) if s]
    for s in ids:
        if not SKILL_ID.match(s):
            sys.exit(f"skills.txt: bad skill id '{s}'")
    fetched = fetch(Langfuse(), ids, args.label)

    before = generated()
    after = {sid: {rel: sha(t) for rel, (t, _, _) in files.items()} for sid, files in fetched.items()}
    kind = bump_kind(before, after)
    if args.dry_run:
        print(kind or "")
        return
    if not kind:  # same text: leave provenance alone, a new Langfuse version alone is no release
        return
    write(fetched, args.label)
    version = bump(kind)
    changelog(version, before, after)
    print(f"{kind} {version}")


if __name__ == "__main__":
    main()
