"""Verify the generated desktop HTML enforces its intended script CSP."""

from __future__ import annotations

import argparse
import base64
import hashlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


class _DocumentInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.csp_values: list[str] = []
        self.inline_scripts: list[str] = []
        self.external_scripts: list[str] = []
        self._in_head = False
        self._in_script = False
        self._script_parts: list[str] = []
        self._script_is_external = False
        self._seen_script = False
        self.csp_before_first_script = False
        self.csp_meta_in_head = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "head":
            self._in_head = True
        if tag == "meta" and values.get("http-equiv", "").lower() == "content-security-policy":
            content = values.get("content")
            if content:
                self.csp_values.append(content)
                self.csp_meta_in_head = self.csp_meta_in_head or self._in_head
                if not self._seen_script:
                    self.csp_before_first_script = True
        if tag == "script":
            self._seen_script = True
            self._in_script = True
            self._script_parts = []
            self._script_is_external = values.get("src") is not None
            if self._script_is_external and values.get("src"):
                self.external_scripts.append(values["src"] or "")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        if self._in_script and not self._script_is_external:
            self._script_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._in_script:
            if not self._script_is_external:
                self.inline_scripts.append("".join(self._script_parts))
            self._in_script = False
            self._script_parts = []
        elif tag == "head":
            self._in_head = False


def verify_html(source: str, file_name: str = "<html>") -> list[str]:
    inspector = _DocumentInspector()
    try:
        inspector.feed(source)
        inspector.close()
    except Exception as error:
        return [f"{file_name}: HTML parsing failed: {error}"]

    errors: list[str] = []
    if len(inspector.csp_values) != 1:
        errors.append(f"{file_name}: expected exactly one Content-Security-Policy meta tag.")
        return errors
    if not inspector.csp_meta_in_head:
        errors.append(f"{file_name}: CSP meta tag must be inside the document head.")
    if inspector._seen_script and not inspector.csp_before_first_script:
        errors.append(f"{file_name}: CSP meta tag must appear before every script.")

    directives: dict[str, list[str]] = {}
    for item in inspector.csp_values[0].split(";"):
        parts = item.strip().split()
        if parts:
            directives[parts[0].lower()] = parts[1:]
    script_sources = directives.get("script-src")
    if not script_sources:
        errors.append(f"{file_name}: CSP is missing script-src.")
        return errors
    if "'unsafe-inline'" in script_sources or "'unsafe-eval'" in script_sources:
        errors.append(f"{file_name}: script-src must not allow unsafe-inline or unsafe-eval.")

    allowed_hashes = set(script_sources)
    for index, script in enumerate(inspector.inline_scripts, start=1):
        digest = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode("ascii")
        if f"'sha256-{digest}'" not in allowed_hashes:
            errors.append(f"{file_name}: inline script {index} is not covered by a CSP SHA-256 hash.")

    for src in inspector.external_scripts:
        parsed = urlsplit(src)
        if parsed.scheme or parsed.netloc:
            errors.append(f"{file_name}: external script must be same-origin, not {src!r}.")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify CSP coverage in the exported desktop frontend.")
    parser.add_argument(
        "directory",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "apps" / "web" / "out",
        help="Directory containing the exported HTML files.",
    )
    args = parser.parse_args()

    if not args.directory.is_dir():
        print(f"Frontend export directory does not exist: {args.directory}")
        return 2
    files = sorted(args.directory.rglob("*.html"))
    if not files:
        print(f"No exported HTML files found in: {args.directory}")
        return 2

    failures = 0
    for file in files:
        errors = verify_html(file.read_text(encoding="utf-8"), str(file))
        for error in errors:
            print("FAIL: " + error)
            failures += 1

    if failures:
        print(f"Desktop frontend CSP verification failed with {failures} issue(s).")
        return 1
    print(f"Desktop frontend CSP verified across {len(files)} HTML file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
