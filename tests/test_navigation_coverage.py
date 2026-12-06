from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_navigation import audit


class Coverage(unittest.TestCase):
    def test_documents_and_exceptions(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "record.html"
            for name in ("metrics", "finder", "layout"):
                p.write_text(f'<head><script defer src="/assets/tool-{name}.js?v=3"></script></head>')
                self.assertEqual(audit([p]), 1)
            for body in ('<body data-no-coolcode-layout>', '<head><meta http-equiv="Refresh"></head>', '<p>Fragment</p>'):
                p.write_text(body)
                self.assertEqual(audit([p]), 0)
            for body in ('<script src="/assets/page-views.js"></script>',
                         '<template><script src="/assets/tool-finder.js"></script></template>',
                         '<script src="/assets/tool-layout.js"></script>' * 2):
                p.write_text('<head>' + body + '</head>')
                with self.assertRaisesRegex(ValueError, 'record.html'):
                    audit([p])
