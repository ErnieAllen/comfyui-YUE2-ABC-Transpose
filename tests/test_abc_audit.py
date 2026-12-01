#!/usr/bin/env python3
"""Tests for YuE2 ABC audit (no ComfyUI import required)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.abc_audit import (  # noqa: E402
    apply_problems,
    find_problems,
    parse_fix_ids,
    split_sections,
)
from src.nodes import transpose_abc  # noqa: E402

HYMN = """X:1
T:
M:2/4
L:1/32
Q:1/4=85
V: Vocal clef=treble name="Vocal Melody" snm="Vocal"
V: Ins clef=treble name="Ins Melody" snm="Inst."
K:D
% verse
V: Vocal
"D"D,8D,8|"G"D,8B,,8|"D"A,,16|"D"z16|
V: Ins
Z4|
V: Vocal
"Bm"B,,8D,8|"G"G,8E,8|"A"E,16|"A"z16|
V: Ins
Z4|
% chorus
V: Vocal
"G"B,16|"D"A,16|"A"E,16|"D"D,16|
V: Ins
Z4|
% verse
V: Vocal
"D"D,8D,8|"G"D,8B,,8|"D"A,,16|"D"z16|
V: Ins
Z4|
V: Vocal
M:1/4
"A"E,8|
V: Ins
M:1/4
Z|
V: Vocal
M:2/4
"Bm"B,,8D,8|"G"G,8E,8|"A"E,16|
V: Ins
M:2/4
Z3|
% chorus
V: Vocal
"G"B,16|"D"A,16|"A"E,16|"D"D,16|
V: Ins
Z4|
"""


class AuditTests(unittest.TestCase):
    def problems(self, abc=HYMN):
        return find_problems(abc, transpose_vocal=transpose_abc)

    def test_detects_low_vocal_and_verse_mismatch(self):
        problems = self.problems()
        kinds = [p.kind for p in problems]
        self.assertIn("low_vocal", kinds)
        strophes = [p for p in problems if p.kind == "strophe"]
        self.assertTrue(any("Verse 2" in p.explanation for p in strophes))
        self.assertTrue(any("1/4" in p.explanation for p in strophes))
        self.assertFalse(any("Chorus 2" in p.explanation for p in strophes))

    def test_empty_fixes_leaves_abc(self):
        problems = self.problems()
        out, warnings = apply_problems(HYMN, problems, [])
        self.assertEqual(out, HYMN)
        self.assertEqual(warnings, [])

    def test_apply_verse_rewrites_second_verse(self):
        problems = self.problems()
        verse = next(p for p in problems if "Verse 2" in p.explanation)
        out, _ = apply_problems(HYMN, problems, [verse.number])
        remaining = find_problems(out, transpose_vocal=transpose_abc)
        self.assertFalse(any("Verse 2" in p.explanation for p in remaining))
        _header, sections = split_sections(out)
        verses = [s for s in sections if s.kind == "verse"]
        self.assertEqual(verses[0].body, verses[1].body)

    def test_negative_fix_copies_later_verse_onto_the_first(self):
        problems = self.problems()
        verse = next(p for p in problems if "Verse 2" in p.explanation)
        out, warnings = apply_problems(HYMN, problems, [-verse.number])
        self.assertEqual(warnings, [])
        remaining = find_problems(out, transpose_vocal=transpose_abc)
        self.assertFalse(any("Verse 2" in p.explanation for p in remaining))
        _header, sections = split_sections(out)
        verses = [s for s in sections if s.kind == "verse"]
        self.assertEqual(verses[0].body, verses[1].body)
        self.assertIn("M:1/4", "".join(verses[0].body))

    def test_negative_octave_is_ignored(self):
        problems = self.problems()
        low = next(p for p in problems if p.kind == "low_vocal")
        out, warnings = apply_problems(HYMN, problems, [-low.number])
        self.assertEqual(out, HYMN)
        self.assertTrue(warnings)

    def test_apply_octave_raises_vocal(self):
        problems = self.problems()
        low = next(p for p in problems if p.kind == "low_vocal")
        out, _ = apply_problems(HYMN, problems, [low.number])
        remaining = find_problems(out, transpose_vocal=transpose_abc)
        self.assertFalse(any(p.kind == "low_vocal" for p in remaining))
        self.assertNotIn("A,,", out.split("% verse", 1)[1].split("V: Ins")[0])

    def test_parse_fix_ids(self):
        ids, warnings = parse_fix_ids("1, 3", 4)
        self.assertEqual(ids, [1, 3])
        self.assertEqual(warnings, [])
        ids, warnings = parse_fix_ids("-2", 4)
        self.assertEqual(ids, [-2])
        self.assertEqual(warnings, [])
        ids, warnings = parse_fix_ids("all", 2)
        self.assertEqual(ids, [1, 2])
        ids, warnings = parse_fix_ids("9", 2)
        self.assertEqual(ids, [])
        self.assertTrue(warnings)
        ids, _ = parse_fix_ids("", 3)
        self.assertEqual(ids, [])
        ids, _ = parse_fix_ids("1-3", 5)
        self.assertEqual(ids, [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
