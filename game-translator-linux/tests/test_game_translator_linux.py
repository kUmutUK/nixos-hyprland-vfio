import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from game_translator_linux import SubtitleStabilizer, clean_ocr


class CleanOcrTests(unittest.TestCase):
    def test_joins_multiline_subtitles(self):
        self.assertEqual(clean_ocr("Hello,\nworld!"), "Hello, world!")

    def test_removes_empty_and_symbol_noise(self):
        self.assertEqual(clean_ocr("||| \nA\n***\nStay close."), "Stay close.")

    def test_removes_duplicate_adjacent_lines(self):
        self.assertEqual(clean_ocr("Stay close.\nStay close."), "Stay close.")


class StabilizerTests(unittest.TestCase):
    def test_requires_consecutive_stable_reads(self):
        stabilizer = SubtitleStabilizer(required_frames=2)
        self.assertIsNone(stabilizer.feed("We should go."))
        self.assertEqual(stabilizer.feed("We should go."), "We should go.")
        self.assertIsNone(stabilizer.feed("We should go."))

    def test_small_ocr_variation_is_stabilized(self):
        stabilizer = SubtitleStabilizer(required_frames=2)
        self.assertIsNone(stabilizer.feed("The old house"))
        self.assertEqual(stabilizer.feed("The old housc"), "The old housc")

    def test_new_subtitle_is_published(self):
        stabilizer = SubtitleStabilizer(required_frames=1)
        self.assertEqual(stabilizer.feed("First line."), "First line.")
        self.assertEqual(stabilizer.feed("Second line."), "Second line.")

    def test_same_subtitle_can_reappear_after_blank_frames(self):
        stabilizer = SubtitleStabilizer(required_frames=1)
        self.assertEqual(stabilizer.feed("Stay here."), "Stay here.")
        stabilizer.feed("")
        stabilizer.feed("")
        stabilizer.feed("")
        self.assertEqual(stabilizer.feed("Stay here."), "Stay here.")


if __name__ == "__main__":
    unittest.main()
