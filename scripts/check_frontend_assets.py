"""Validate static frontend references and classic-script dependencies."""
from __future__ import annotations

import posixpath
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1] / "admin" / "frontend"
HTML_ROOT = ROOT / "html"
AUTH_SHARED = ("api.js", "script.js")
PUBLIC_FILES = {"login.html", "index.html", "notice.html"}
REF_RE = re.compile(r"(?:src|href)\s*=\s*[\"']([^\"']+)[\"']", re.I)
CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.I)


def is_external(value: str) -> bool:
    parsed = urlsplit(value)
    return bool(parsed.scheme or parsed.netloc) or value.startswith(("data:", "#", "mailto:", "javascript:"))


def resolve_reference(source: Path, value: str) -> Path | None:
    if is_external(value):
        return None
    clean = value.split("?", 1)[0].split("#", 1)[0]
    if not clean:
        return None
    if clean.startswith("/"):
        candidate = ROOT / clean.lstrip("/")
    else:
        candidate = source.parent / clean
    candidate = candidate.resolve()
    root = ROOT.resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError(f"Reference escapes frontend asset root: {source}: {value}")
    return candidate


def validate_file_references(source: Path, text: str, errors: list[str]) -> None:
    for value in REF_RE.findall(text):
        try:
            target = resolve_reference(source, value)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        if target is not None and not target.exists():
            errors.append(f"Missing local reference: {source.relative_to(ROOT)} -> {value}")

    if source.suffix.lower() == ".css":
        for _, value in CSS_URL_RE.findall(text):
            try:
                target = resolve_reference(source, value)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if target is not None and not target.exists():
                errors.append(f"Missing CSS asset: {source.relative_to(ROOT)} -> {value}")


def validate_script_order(html: Path, text: str, errors: list[str]) -> None:
    scripts = re.findall(r"<script\b[^>]*?src=[\"']([^\"']+)[\"']", text, re.I)
    names = [Path(value.split("?", 1)[0]).name for value in scripts]
    if html.name in PUBLIC_FILES or "script.js" not in names:
        return
    for required in AUTH_SHARED:
        if required not in names:
            errors.append(f"Authenticated page missing {required}: {html.relative_to(ROOT)}")
    positions = {name: names.index(name) for name in AUTH_SHARED if name in names}
    if all(name in positions for name in AUTH_SHARED) and not (
        positions["api.js"] < positions["script.js"]
    ):
        errors.append(f"Invalid shared script order on {html.relative_to(ROOT)}")


def main() -> int:
    errors: list[str] = []
    sources = [*HTML_ROOT.glob("*.html"), ROOT / "index.html", *((ROOT / "css").glob("*.css"))]
    for source in sources:
        validate_file_references(source, source.read_text(encoding="utf-8"), errors)
        if source.suffix.lower() == ".html":
            validate_script_order(source, source.read_text(encoding="utf-8"), errors)
    if errors:
        print("Frontend asset validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print(f"Frontend asset and script-order validation passed ({len(sources)} source files checked).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
