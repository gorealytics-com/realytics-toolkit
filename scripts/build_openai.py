# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.23"]
# ///
"""Build the OpenAI (ChatGPT/Codex) plugin zip from the Claude plugin: dist/realytics-openai-<version>.zip.

Name, version, description, author, links and keywords come from plugins/realytics/.claude-plugin/plugin.json;
openai/ holds only what OpenAI needs on top. Skills are copied without the Langfuse provenance file.
"""

import copy
import json
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins" / "realytics"
DIST = ROOT / "dist"
SHARED = ("name", "version", "description", "author", "homepage", "repository", "keywords")


def schema(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def validate(doc: dict) -> None:
    jsonschema.validate(doc, schema(doc["$schema"]))


def main() -> None:
    claude = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
    manifest = json.loads((ROOT / "openai" / "plugin.json").read_text())
    manifest.update({k: claude[k] for k in SHARED if k in claude})
    mcp = json.loads((ROOT / "openai" / "mcp.json").read_text())

    validate(manifest)
    # OpenAI documents auth at mcpServers.<name>.extensions."com.openai".auth, which the published
    # mcp.schema.json 1.0.0 does not allow on a server yet: validate everything except that block.
    bare = copy.deepcopy(mcp)
    for server in bare["mcpServers"].values():
        server.pop("extensions", None)
    validate(bare)

    out = DIST / "realytics-openai"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(PLUGIN / "skills", out / "skills", ignore=shutil.ignore_patterns(".langfuse.json"))
    (out / "assets").mkdir()
    shutil.copy(PLUGIN / ".claude-plugin" / "icon.png", out / "assets" / "icon.png")
    (out / "plugin.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    (out / "mcp.json").write_text(json.dumps(mcp, indent=2) + "\n")

    archive = DIST / f"realytics-openai-{manifest['version']}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(out))
    print(archive.relative_to(ROOT))


if __name__ == "__main__":
    sys.exit(main())
