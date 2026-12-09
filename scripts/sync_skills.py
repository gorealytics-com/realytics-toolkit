# /// script
# requires-python = ">=3.11"
# dependencies = ["fastmcp==4.2.6", "httpx"]
# ///
"""Pull the skills listed in skills.txt from the Realytics MCP server into the plugin and bump its version.

Langfuse (project Realytics MCP, folders `skills/<id>/`) owns the text; the server serves it as MCP Skills, the
same files every client gets. The copies here are build output: `.mcp-skills.json` in each skill records the
server and the sha256 of every file, and check.py rejects hand edits.

Auth: a Keycloak client-credentials token when MCP_CLIENT_ID and MCP_CLIENT_SECRET are set, none otherwise (a
local server with auth off). Bump: a skill removed → major, added → minor, text changed → patch; a -dev version
(the develop branch, synced from the dev server) stays -dev. Prints the bump (or nothing) for CI.
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
from fastmcp import Client
from fastmcp.client.auth import BearerAuth
from fastmcp.client.transports import StreamableHttpTransport
from fastmcp.skills import SkillsClientExtension
from fastmcp.skills.models import ListSkillsParams, ListSkillsRequest, ListSkillsResult

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "realytics"
SKILLS = PLUGIN / "skills"
PLUGIN_JSON = PLUGIN / ".claude-plugin" / "plugin.json"
ALLOWLIST = ROOT / "skills.txt"
CHANGELOG = ROOT / "CHANGELOG.md"
PROVENANCE = ".mcp-skills.json"
SKILL_ID = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TOKEN_URL = "https://auth.realytics.com/realms/Realytics/protocol/openid-connect/token"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def token() -> str | None:
    cid, secret = os.environ.get("MCP_CLIENT_ID"), os.environ.get("MCP_CLIENT_SECRET")
    if not (cid and secret):
        return None
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.post(
            TOKEN_URL, data={"grant_type": "client_credentials", "client_id": cid, "client_secret": secret}
        )
        r.raise_for_status()
        return str(r.json()["access_token"])


async def fetch(url: str, ids: list[str]) -> dict[str, dict[str, bytes]]:
    """id → {relative path: bytes}; fails on a missing skill or a file whose sha256 differs from the manifest."""
    tok = await token()
    transport = StreamableHttpTransport(url, auth=BearerAuth(tok) if tok else None)
    out: dict[str, dict[str, bytes]] = {}
    async with Client(transport, extensions=[SkillsClientExtension()]) as client:
        listed, cursor = [], None
        while True:
            page = await client.session.send_request(
                ListSkillsRequest(params=ListSkillsParams(cursor=cursor)), ListSkillsResult
            )
            listed += page.skills
            cursor = page.next_cursor
            if not cursor:
                break
        by_name = {s.frontmatter.root.get("name"): s for s in listed}
        for sid in ids:
            skill = by_name.get(sid)
            if skill is None:
                sys.exit(f"{url} serves no skill '{sid}' (it serves: {', '.join(sorted(map(str, by_name)))})")
            if not isinstance(skill.resources, list):
                sys.exit(f"{sid}: the server lists its files as dynamic; a static manifest is required")
            prefix = f"skill://{sid}/"
            files: dict[str, bytes] = {}
            for res in skill.resources:
                if not res.uri.startswith(prefix):
                    sys.exit(f"{sid}: file {res.uri} is outside the skill")
                contents = await client.read_resource(res.uri)
                data = contents[0].text.encode() if hasattr(contents[0], "text") else contents[0].blob.encode()
                if f"sha256:{sha(data)}" != res.digest:
                    sys.exit(f"{res.uri}: sha256 differs from the server's manifest")
                files[res.uri.removeprefix(prefix)] = data
            if "SKILL.md" not in files:
                sys.exit(f"{sid}: no SKILL.md")
            out[sid] = files
    return out


def generated() -> dict[str, dict[str, str]]:
    """Generated skills on disk: id → {relative path: sha256}."""
    return {prov.parent.name: json.loads(prov.read_text())["files"] for prov in SKILLS.glob(f"*/{PROVENANCE}")}


def write(fetched: dict[str, dict[str, bytes]], url: str) -> None:
    for sid in generated():
        shutil.rmtree(SKILLS / sid)
    for sid, files in fetched.items():
        d = SKILLS / sid
        if d.exists():
            sys.exit(f"{d.relative_to(ROOT)} exists and is not generated: rename the server skill or the local one")
        for rel, data in files.items():
            f = d / rel
            if not f.resolve().is_relative_to(d.resolve()):
                sys.exit(f"{sid}/{rel}: path escapes the skill folder")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        prov = {"source": url, "files": {rel: sha(data) for rel, data in sorted(files.items())}}
        (d / PROVENANCE).write_text(json.dumps(prov, indent=2) + "\n")


def bump_kind(before: dict, after: dict) -> str | None:
    if before.keys() - after.keys():
        return "major"
    if after.keys() - before.keys():
        return "minor"
    return "patch" if before != after else None


def bump(kind: str) -> str:
    meta = json.loads(PLUGIN_JSON.read_text())
    number, dev, _ = meta["version"].partition("-dev")
    major, minor, patch = map(int, number.split("."))
    major, minor, patch = {
        "major": (major + 1, 0, 0),
        "minor": (major, minor + 1, 0),
        "patch": (major, minor, patch + 1),
    }[kind]
    meta["version"] = f"{major}.{minor}.{patch}{'-dev' if dev else ''}"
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
    ap.add_argument("--url", default="https://mcp.realytics.com/mcp")
    ap.add_argument("--dry-run", action="store_true", help="print the bump, change nothing")
    ap.add_argument("--no-bump", action="store_true", help="write the files, leave version and changelog")
    args = ap.parse_args()

    ids = [s for s in (ln.split("#")[0].strip() for ln in ALLOWLIST.read_text().splitlines()) if s]
    for s in ids:
        if not SKILL_ID.match(s):
            sys.exit(f"skills.txt: bad skill id '{s}'")
    fetched = asyncio.run(fetch(args.url, ids))

    before = generated()
    after = {sid: {rel: sha(data) for rel, data in sorted(files.items())} for sid, files in fetched.items()}
    kind = bump_kind(before, after)
    if args.dry_run:
        print(kind or "")
        return
    if not kind:  # same text: nothing to release
        return
    write(fetched, args.url)
    if args.no_bump:
        return
    version = bump(kind)
    changelog(version, before, after)
    print(f"{kind} {version}")


if __name__ == "__main__":
    main()
