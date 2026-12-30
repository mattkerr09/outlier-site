#!/usr/bin/env python3
"""Offline checks for Round 3's O5 answer and its pre-push snapshot.

The best O1 page belongs to Round 1. The dedicated O2 and O3 pages are under
vs/, outside this job's allowed paths, so this round selects only O5.
Reuse Round 1's visible-number, source-link and first-screen checks.
"""
from pathlib import Path
import re
import unittest

from test_measured_answers import QUICK, check_answer, pre_push_to_next, lead_of, visible, where_the_hook_runs


# Retired the Round 3 O5 measured-answer job's old-base scope and byte pins:
# later reviewed sitewide edits make those byte pins wrong.
ROOT = Path(__file__).resolve().parent.parent
PAGES = ("best/free-local-ai-mac/index.html",)
TEST = "scripts/test_measured_answers_3.py"
SOURCE = "/data/local-ai-time-to-first-token-mac/"
RAM_SOURCE = "/data/mac-ram-to-model-size/"


class MeasuredAnswersRoundThree(unittest.TestCase):
    def test_answers_and_controls(self):
        source = (ROOT / SOURCE.lstrip("/") / "index.html").read_text(encoding="utf-8")
        for rel in PAGES:
            with self.subTest(page=rel, question="O5"):
                raw = (ROOT / rel).read_text(encoding="utf-8")
                quick, answer = check_answer(raw, required_sources=(SOURCE, RAM_SOURCE))
                self.assertEqual([RAM_SOURCE, SOURCE], [href for href, _label in answer.links])
                # CEO, 2026-12-29: these words moved up, right under the headline.
                self.assertIn("for free on Apple silicon", visible(lead_of(raw).group(1)).text)
                self.assertIn("Nano", answer.text)
                self.assertIn("build 1.11.908", answer.text)
                self.assertIn("0.31 to 0.33 seconds", answer.text)
                self.assertIn("Mac Studio M1 Ultra with 64 GB", answer.text)
                self.assertIn("four questions with the model loaded and saved prompt work reused", answer.text)
                self.assertIn("your wait may differ", answer.text)

                # Pin the model, build and column, not just numbers anywhere on
                # the source page. Table 3's second asks reused the saved work.
                table = re.search(r"<h3>Table 3:.*?</table>", source, re.S)
                self.assertIsNotNone(table)
                self.assertIn("1.11.908", table.group())
                self.assertIn("908 ask 2 (s)", visible(table.group()).text)
                rows = re.findall(r"<tr><td>Nano</td>.*?</tr>", table.group(), re.S)
                self.assertEqual(len(rows), 4)
                times = [visible(re.findall(r"<td>(.*?)</td>", row, re.S)[-1]).text for row in rows]
                self.assertEqual(times, ["0.32", "0.31", "0.31", "0.33"])
                self.assertIn("Hardware: Mac Studio, M1 Ultra, 64 GB unified memory", visible(source).text)
                self.assertIn("The model was already loaded in every run", visible(source).text)

                invented = quick.group().replace("0.31", "987654.321", 1)
                self.assertNotEqual(invented, quick.group(), "invented-figure plant did not land")
                self.assertNotIn("987654.321", source)
                with self.assertRaisesRegex(AssertionError, "unsourced number: 987654.321"):
                    check_answer(raw[:quick.start()] + invented + raw[quick.end():],
                                 required_sources=(SOURCE, RAM_SOURCE))

                for href, label in ((SOURCE, "first-token test"), (RAM_SOURCE, "8 GB Mac")):
                    missing = quick.group().replace(f'<a href="{href}">{label}</a>', label)
                    self.assertNotEqual(missing, quick.group(), "missing-link plant did not land")
                    with self.assertRaisesRegex(AssertionError, "missing data link: " + re.escape(href)):
                        check_answer(raw[:quick.start()] + missing + raw[quick.end():],
                                     required_sources=(SOURCE, RAM_SOURCE))
                print(f"O5 {rel}: sourced answer passes; invented figure and either missing data link fail", flush=True)

    @where_the_hook_runs
    def test_pre_push_to_next(self):
        self.assertEqual(pre_push_to_next(PAGES, TEST), 0, "pre-push returned nonzero")


if __name__ == "__main__":
    unittest.main(verbosity=2)
