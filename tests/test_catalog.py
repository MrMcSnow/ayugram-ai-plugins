import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import build_index


class CatalogTests(unittest.TestCase):
    def test_published_entry_matches_file(self):
        path = build_index.ROOT / "extera-plugins.json"
        catalog = json.loads(path.read_bytes())
        self.assertEqual(catalog["schema"], 1)
        entry, = catalog["plugins"]
        self.assertEqual(entry["id"], "ayugram_chatgpt")
        self.assertFalse(Path(entry["file"]).is_absolute())
        data = (build_index.ROOT / entry["file"]).read_bytes()
        self.assertEqual(entry["size"], len(data))
        self.assertEqual(entry["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(path.read_bytes(), build_index.render_index(build_index.ROOT))

    def test_invalid_plugins_do_not_build(self):
        cases = {
            "missing metadata": ('__id__ = "x"\n', ValueError),
            "duplicate metadata": ('__id__ = "x"\n__id__ = "y"\n', ValueError),
            "non-semver": ('__id__ = "x"\n__name__ = "X"\n__version__ = "01.1.0"\n', ValueError),
            "compiler error": ('return 1\n', SyntaxError),
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "example.plugin"
            for name, (source, error) in cases.items():
                with self.subTest(name=name):
                    path.write_text(source)
                    with self.assertRaises(error):
                        build_index.plugin_entry(path, root)

    def test_check_detects_stale_bytes_without_rewriting(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / "build_index.py"
            script.write_bytes((build_index.ROOT / script.name).read_bytes())
            plugins = root / "plugins"
            plugins.mkdir()
            plugin = plugins / "example.plugin"
            plugin.write_text('__id__ = "x"\n__name__ = "X"\n__version__ = "0.1.1"\n')
            subprocess.run([sys.executable, script], check=True)
            index = root / "extera-plugins.json"
            original = index.read_bytes()
            plugin.write_text(plugin.read_text() + "# one byte change is detectable\n")
            result = subprocess.run([sys.executable, script, "--check"], capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(index.read_bytes(), original)
