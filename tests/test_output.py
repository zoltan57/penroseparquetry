import tempfile
import unittest
from pathlib import Path

from penroseparquetry.output import _publish


class OutputTests(unittest.TestCase):
    def test_publication_collision_rolls_back_new_files_without_replacing_existing(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            existing = folder / "existing.svg"
            existing.write_text("original", encoding="utf-8")
            published = _publish(folder, "ABCD1234", {
                "ABCD1234_borders.svg": "new output",
                "existing.svg": "replacement",
            })
            self.assertFalse(published)
            self.assertEqual(existing.read_text(encoding="utf-8"), "original")
            self.assertEqual({path.name for path in folder.iterdir()}, {"existing.svg"})


if __name__ == "__main__":
    unittest.main()
