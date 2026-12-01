#!/usr/bin/env python3
"""Tests for YuE2 style-tag assembly (no ComfyUI import required)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.style import (  # noqa: E402
    GENRES,
    INSTRUMENTS,
    SKIP,
    build_style,
    genre_fragment,
    tempo_fragment,
)
from src.nodes import YuE2StyleTags  # noqa: E402


class StyleBuilderTests(unittest.TestCase):
    def test_skip_all_is_empty(self):
        self.assertEqual(build_style(), "")

    def test_genre_uses_subgenre_only(self):
        self.assertEqual(genre_fragment("Sacred / cinematic gospel"), "cinematic gospel")
        self.assertEqual(genre_fragment(SKIP), "")
        self.assertIn("Sacred / gospel hymn", GENRES)

    def test_tempo_digits_get_bpm(self):
        self.assertEqual(tempo_fragment("88"), "88 BPM")
        self.assertEqual(tempo_fragment("88 BPM"), "88 BPM")
        self.assertEqual(tempo_fragment("slow"), "slow")
        self.assertEqual(tempo_fragment(""), "")
        self.assertEqual(tempo_fragment("  upbeat  "), "upbeat")

    def test_join_order_and_skips(self):
        style = build_style(
            language="English",
            genre="Sacred / cinematic gospel",
            vocal="solo mellow male tenor vocal",
            mood="solemn and hopeful",
            percussion="epic drums",
            extra_percussion=SKIP,
            instrument_1="piano",
            instrument_2="soft strings",
            instrument_3=SKIP,
            tempo="slow",
        )
        self.assertEqual(
            style,
            "English, cinematic gospel, solo mellow male tenor vocal, "
            "solemn and hopeful, epic drums, piano, soft strings, slow",
        )

    def test_duplicate_fragments_dropped(self):
        style = build_style(
            percussion="tambourine",
            extra_percussion="tambourine",
            instrument_1="piano",
            instrument_2="piano",
        )
        self.assertEqual(style, "tambourine, piano")

    def test_instruments_listed(self):
        self.assertIn("Rhodes piano", INSTRUMENTS)
        self.assertIn("upright bass", INSTRUMENTS)


class StyleNodeTests(unittest.TestCase):
    def test_defaults_are_skip(self):
        spec = YuE2StyleTags.INPUT_TYPES()["required"]
        for name in (
            "language",
            "genre",
            "vocal",
            "mood",
            "percussion",
            "extra_percussion",
            "instrument_1",
            "instrument_2",
            "instrument_3",
        ):
            options, conf = spec[name]
            self.assertEqual(options[0], SKIP)
            self.assertEqual(conf["default"], SKIP)
        self.assertEqual(spec["tempo"][1]["default"], "")

    def test_node_output(self):
        node = YuE2StyleTags()
        result = node.run(
            language="English",
            genre="Pop / contemporary pop",
            vocal="warm female vocal",
            mood=SKIP,
            percussion=SKIP,
            extra_percussion=SKIP,
            instrument_1="piano",
            instrument_2=SKIP,
            instrument_3=SKIP,
            tempo="96",
        )
        self.assertEqual(
            result["result"],
            ("English, contemporary pop, warm female vocal, piano, 96 BPM",),
        )
        self.assertEqual(
            result["ui"]["text"],
            ["English, contemporary pop, warm female vocal, piano, 96 BPM"],
        )

    def test_node_all_skip_preview(self):
        node = YuE2StyleTags()
        result = node.run()
        self.assertEqual(result["result"], ("",))
        self.assertIn("empty", result["ui"]["text"][0])


if __name__ == "__main__":
    unittest.main()
