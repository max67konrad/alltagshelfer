from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.services.documents import (
    clean_title,
    extract_text,
    lexical_score,
    split_chunks,
    validate_extension,
)


class DocumentServiceTests(unittest.TestCase):
    def test_text_extraction_and_chunking(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wissen.txt"
            path.write_text("Projekt Alpha\n\nWichtige Frist ist der 20. August.\n\n" + "Details " * 600)
            text = extract_text(path, ".txt")
            chunks = split_chunks(text)
        self.assertIn("20. August", text)
        self.assertGreaterEqual(len(chunks), 2)
        self.assertGreater(lexical_score("wichtige frist", text), 0)

    def test_filename_helpers(self):
        self.assertEqual(validate_extension("Anleitung.PDF"), ".pdf")
        self.assertEqual(clean_title("mein_projekt-plan.md"), "mein projekt plan")
        with self.assertRaises(ValueError):
            validate_extension("script.exe")


if __name__ == "__main__":
    unittest.main()
