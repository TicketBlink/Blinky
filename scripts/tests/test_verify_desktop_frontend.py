import base64
import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_desktop_frontend import verify_html


class DesktopCspVerificationTests(unittest.TestCase):
    def test_accepts_hash_covered_inline_script(self):
        script = "window.blinkyReady = true;"
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        html = (
            '<html><head><meta http-equiv="Content-Security-Policy" '
            f'content="default-src \'self\'; script-src \'self\' \'sha256-{digest}\'">'
            '</head><body><script>' + script + '</script></body></html>'
        )
        self.assertEqual(verify_html(html), [])

    def test_rejects_unhashed_inline_script(self):
        html = (
            '<html><head><meta http-equiv="Content-Security-Policy" '
            'content="default-src \'self\'; script-src \'self\'"></head>'
            '<body><script>alert(1)</script></body></html>'
        )
        self.assertTrue(any("not covered" in error for error in verify_html(html)))

    def test_rejects_missing_csp(self):
        self.assertTrue(any("exactly one" in error for error in verify_html("<html><head></head></html>")))

    def test_rejects_remote_script(self):
        html = (
            '<html><head><meta http-equiv="Content-Security-Policy" '
            'content="default-src \'self\'; script-src \'self\'"></head>'
            '<body><script src="https://example.com/app.js"></script></body></html>'
        )
        self.assertTrue(any("same-origin" in error for error in verify_html(html)))

    def test_requires_csp_before_scripts(self):
        html = (
            '<html><head><script src="/app.js"></script>'
            '<meta http-equiv="Content-Security-Policy" '
            'content="default-src \'self\'; script-src \'self\'"></head></html>'
        )
        self.assertTrue(any("before every script" in error for error in verify_html(html)))


if __name__ == "__main__":
    unittest.main()
