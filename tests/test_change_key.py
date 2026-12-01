#!/usr/bin/env python3
"""Tests for YuE2 ABC change-key (no ComfyUI import required)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.nodes import (  # noqa: E402
    KEEP_CURRENT,
    YuE2AbcChangeKey,
    _header_key,
    _key_from_label,
    _key_label,
    _tonic_shift,
    change_key,
)

SCALE = """X:1
T:
M:4/4
L:1/8
Q:1/4=120
V: Vocal clef=treble name="Vocal Melody" snm="Vocal"
V: Ins clef=treble name="Ins Melody" snm="Inst."
K:C
% verse
V: Vocal
C2D2E2F2|G2A2B2c2|
V: Ins
Z2|
"""


class ChangeKeyTests(unittest.TestCase):
    def test_labels_round_trip(self):
        self.assertEqual(_key_label("C#"), "C# major")
        self.assertEqual(_key_label("Am"), "A minor")
        self.assertEqual(_key_from_label("C# major"), "C#")
        self.assertEqual(_key_from_label("A minor"), "Am")
        self.assertEqual(_key_from_label("Dm"), "Dm")

    def test_tonic_shift_nearest(self):
        self.assertEqual(_tonic_shift("C#", "D"), 1)
        self.assertEqual(_tonic_shift("C#", "C"), -1)
        self.assertEqual(_tonic_shift("C", "C"), 0)
        self.assertEqual(_tonic_shift("C", "Am"), -3)

    def test_change_c_to_d(self):
        out = change_key(SCALE, "D")
        self.assertEqual(_header_key(out), "D")
        self.assertIn("D2E2F2G2", out)
        self.assertNotIn("C2D2E2F2", out)

    def test_parallel_minor_keeps_tonic_pitches(self):
        out = change_key(SCALE, "Cm")
        self.assertEqual(_header_key(out), "Cm")
        self.assertIn("C2D2", out)

    def test_same_key_is_noop(self):
        self.assertEqual(change_key(SCALE, "C"), SCALE)

    def test_node_keep_current(self):
        node = YuE2AbcChangeKey()
        result = node.run(SCALE, KEEP_CURRENT)
        abc, detected = result["result"]
        self.assertEqual(abc, SCALE)
        self.assertEqual(detected, "C")
        self.assertEqual(result["ui"]["detected_key"], ["C major"])

    def test_node_changes_key(self):
        node = YuE2AbcChangeKey()
        result = node.run(SCALE, "G major")
        abc, detected = result["result"]
        self.assertEqual(detected, "C")
        self.assertEqual(_header_key(abc), "G")


if __name__ == "__main__":
    unittest.main()
