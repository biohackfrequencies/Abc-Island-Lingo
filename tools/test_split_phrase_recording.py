import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_phrase_recording as split


class SplitMathTest(unittest.TestCase):
    def test_pauses_become_one_span_per_phrase(self):
        silences = [(0.5, 1.2), (2.0, 2.8)]
        spans, dropped = split.phrase_spans(5.0, silences, pad=0.0, min_phrase=0.2)
        self.assertEqual(dropped, 0)
        self.assertEqual([(round(span.start, 2), round(span.end, 2)) for span in spans], [
            (0.0, 0.5), (1.2, 2.0), (2.8, 5.0),
        ])

    def test_pad_stays_inside_the_pause(self):
        spans, _dropped = split.phrase_spans(5.0, [(0.5, 1.2), (2.0, 2.8)], pad=0.5, min_phrase=0.2)
        self.assertLessEqual(spans[0].end, spans[1].start)
        self.assertAlmostEqual(spans[0].end, 0.85, places=2)
        self.assertAlmostEqual(spans[1].start, 1.2 - 0.35, places=2)

    def test_a_click_is_dropped(self):
        spans, dropped = split.phrase_spans(3.0, [(0.4, 1.0), (1.08, 1.8)], pad=0.0, min_phrase=0.2)
        self.assertEqual(dropped, 1)
        self.assertEqual(len(spans), 2)

    def test_matching_count_uses_the_ids_in_order(self):
        phrases = [split.Phrase("bas-1", "Bon dia", "Good morning"), split.Phrase("bas-2", "Bon tardi", "Good afternoon")]
        spans = [split.Span(0, 1), split.Span(2, 3)]
        plan = split.plan_split(phrases, spans, "auto")
        self.assertEqual(plan.kind, "match")
        self.assertEqual([phrase.id for phrase, _span in plan.assigned], ["bas-1", "bas-2"])

    def test_a_spoken_number_before_each_phrase_is_dropped(self):
        phrases = [split.Phrase("bas-1", "Bon dia", "Good morning"), split.Phrase("bas-2", "Bon tardi", "Good afternoon")]
        spans = [split.Span(0, 0.4), split.Span(1, 1.8), split.Span(3, 3.4), split.Span(4, 5)]
        plan = split.plan_split(phrases, spans, "auto")
        self.assertEqual(plan.kind, "markers")
        self.assertEqual([phrase.id for phrase, _span in plan.assigned], ["bas-1", "bas-2"])
        self.assertEqual(plan.assigned[0][1].start, 1)
        self.assertEqual(len(plan.unused), 2)

    def test_any_other_count_is_a_mismatch(self):
        phrases = [split.Phrase("bas-1", "Bon dia", "Good morning")]
        plan = split.plan_split(phrases, [split.Span(0, 1), split.Span(2, 3), split.Span(4, 5)], "auto")
        self.assertEqual(plan.kind, "mismatch")
        self.assertEqual(plan.assigned, [])
        self.assertEqual(len(plan.unused), 3)

    def test_silence_log_pairs_starts_and_ends(self):
        log = "silence_start: 0.50\nsilence_end: 1.20 | silence_duration: 0.70\nsilence_start: 4.00\n"
        self.assertEqual(split.parse_silences(log, 5), [(0.5, 1.2), (4.0, 5.0)])


class SplitRecordingTest(unittest.TestCase):
    def test_three_tones_become_three_named_mp3s(self):
        from pydub import AudioSegment
        from pydub.generators import Sine

        phrases = [
            split.Phrase("aaa", "Un", "One"),
            split.Phrase("bbb", "Dos", "Two"),
            split.Phrase("ccc", "Tres", "Three"),
        ]
        silence = AudioSegment.silent(duration=700)
        take = AudioSegment.silent(duration=200)
        for frequency in (440, 520, 600):
            take += Sine(frequency).to_audio_segment(duration=400) + silence
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "take.wav"
            take.export(source, format="wav")
            csv_path = root / "phrases.csv"
            csv_path.write_text(
                "id,papiamentu,english\n" + "".join(f"{item.id},{item.papiamentu},{item.english}\n" for item in phrases),
                encoding="utf-8",
            )
            out = root / "out"
            code = split.main([str(source), "--csv", str(csv_path), "--out", str(out), "--min-silence", "0.4"])
            self.assertEqual(code, 0)
            for phrase in phrases:
                written = out / f"{phrase.id}.mp3"
                self.assertTrue(written.is_file(), written)
                self.assertGreater(written.stat().st_size, 200)
            report = (out / "split-report.txt").read_text(encoding="utf-8")
            self.assertIn("Result: match", report)
            self.assertNotIn("unmatched", report)


if __name__ == "__main__":
    unittest.main()
