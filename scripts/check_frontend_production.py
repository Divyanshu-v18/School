"""Verify the source tree is ready for Cloudflare Workers Assets packaging."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "admin" / "frontend"


def load_jsonc(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    # Wrangler JSONC currently has no inline comments. Only remove full-line
    # comments so URL values such as https://... remain intact.
    text = re.sub(r"^\s*//.*?$", "", text, flags=re.MULTILINE)
    return json.loads(text)


def main() -> int:
    config_path = ROOT / "wrangler.jsonc"
    worker = ROOT / "worker.js"
    if not config_path.exists():
        print(f"Missing Wrangler configuration: {config_path}")
        return 1
    if not worker.exists():
        print(f"Missing Worker entry point: {worker}")
        return 1
    config = load_jsonc(config_path)
    asset_dir = ROOT / config.get("assets", {}).get("directory", "")
    if not asset_dir.is_dir():
        print(f"Configured asset directory does not exist: {asset_dir}")
        return 1
    required = [ROOT / "index.html", ROOT / "html" / "login.html", ROOT / "js" / "api.js"]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    if missing:
        print("Missing required production assets: " + ", ".join(missing))
        return 1
    checker = Path(__file__).with_name("check_frontend_assets.py")
    result = subprocess.run([sys.executable, str(checker)], check=False)
    if result.returncode:
        return result.returncode
    print(f"Cloudflare static asset layout verified: {asset_dir.relative_to(ROOT)}")
    print("No transformed build output is required by the current Wrangler configuration.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
