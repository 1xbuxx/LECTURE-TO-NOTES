import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lecture_to_notes import extract_pdf_text, structure_offline  # noqa: E402


class OfflineStructurer(unittest.TestCase):
    def test_headings_and_lists(self):
        out = structure_offline(
            "Topic: The State\n"
            "Subtopic: Elements\n"
            "The elements of the state are: territory, population, "
            "government and sovereignty.\n")
        self.assertIn("# The State", out)
        self.assertIn("## Elements", out)
        self.assertIn("- Territory", out)
        self.assertIn("- Sovereignty", out)

    def test_dedupes_repetition(self):
        out = structure_offline(
            "Power matters in politics. Power matters in politics. "
            "States seek security.")
        self.assertEqual(out.count("Power matters"), 1)
        self.assertIn("States seek security.", out)

    def test_invents_nothing(self):
        out = structure_offline("Diplomacy is negotiation between states.")
        self.assertIn("Diplomacy is negotiation between states.", out)
        self.assertNotIn("Morgenthau", out)


class PdfExtraction(unittest.TestCase):
    def test_extracts_literal_text(self):
        pdf = (b"%PDF-1.4\n1 0 obj<</Length 60>>stream\n"
               b"BT /F1 12 Tf (Sovereignty and the state) Tj ET\n"
               b"endstream endobj\n%%EOF")
        self.assertIn("Sovereignty and the state", extract_pdf_text(pdf))


if __name__ == "__main__":
    unittest.main()
