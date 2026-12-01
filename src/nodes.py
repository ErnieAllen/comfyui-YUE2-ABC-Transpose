"""Transpose YuE2/SheetSage2 ABC by any number of semitones."""

from __future__ import annotations

import re

from .abc_audit import apply_problems, find_problems, format_report, parse_fix_ids
from .style import (
    GENRES,
    INSTRUMENTS,
    LANGUAGES,
    MOODS,
    PERCUSSION,
    SKIP,
    TEMPO_HINT,
    TEMPO_PLACEHOLDER,
    VOCALS,
    build_style,
    choices,
)

TOKEN = re.compile(
    r'"(?P<chord>[^"\n]*)"|\[K:(?P<key>[^\]\n]+)\]|'
    r"(?P<acc>\^\^|__|\^|_|=)?(?P<note>[A-Ga-gz])"
    r"(?P<oct>[,']*)(?P<duration>[0-9]*)(?P<tie>-?)"
)
VOICE_LINE = re.compile(r"^V:\s*(\S+)", re.IGNORECASE)
FIELD_LINE = re.compile(r"^([A-Za-z]):(.*)$")
QUALITIES = (
    "", "m", "dim", "aug", "7", "maj7", "m7", "dim7", "m7b5",
    "sus4", "sus2", "6", "m6", "7sus4", "m(maj7)",
)
PITCH_NAME = r"[A-G](?:bb|##|b|#)?"
CHORD = re.compile(
    r"(?P<root>" + PITCH_NAME + r")(?P<quality>"
    + "|".join(re.escape(q) for q in QUALITIES)
    + r")(?:/(?P<bass>" + PITCH_NAME + r"))?$"
)
NATURAL = dict(zip("CDEFGAB", (0, 2, 4, 5, 7, 9, 11)))
KEYS = {
    **dict(zip(("Cb", "Gb", "Db", "Ab", "Eb", "Bb", "F", "C", "G", "D", "A", "E", "B", "F#", "C#"), range(-7, 8))),
    **dict(zip(("Abm", "Ebm", "Bbm", "Fm", "Cm", "Gm", "Dm", "Am", "Em", "Bm", "F#m", "C#m", "G#m", "D#m", "A#m"), range(-7, 8))),
}
ACC_FROM_TOKEN = {"": None, "=": 0, "_": -1, "__": -2, "^": 1, "^^": 2}
ACC_TO_TOKEN = {0: "=", 1: "^", 2: "^^", -1: "_", -2: "__"}
SHARP_PC = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_PC = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]


def _key_accidentals(key: str) -> dict[str, int]:
    if key not in KEYS:
        raise ValueError(
            f"Unsupported key {key!r}; native YuE2 keys are {', '.join(KEYS)}"
        )
    count = KEYS[key]
    result = {letter: 0 for letter in NATURAL}
    for letter in ("FCGDAEB" if count > 0 else "BEADGCF")[: abs(count)]:
        result[letter] = 1 if count > 0 else -1
    return result


def _pc_from_name(name: str) -> int:
    if not name or name[0] not in NATURAL:
        raise ValueError(f"Unsupported pitch name {name!r}")
    pc = NATURAL[name[0]]
    rest = name[1:]
    if rest in ("",):
        pass
    elif rest == "#":
        pc += 1
    elif rest == "##":
        pc += 2
    elif rest == "b":
        pc -= 1
    elif rest == "bb":
        pc -= 2
    else:
        raise ValueError(f"Unsupported pitch name {name!r}")
    return pc % 12


def _prefer_flats(key: str) -> bool:
    return KEYS[key] < 0


def _spell_pc(pc: int, prefer_flats: bool) -> str:
    pc %= 12
    return FLAT_PC[pc] if prefer_flats else SHARP_PC[pc]


def _is_minor_key(key: str) -> bool:
    return key.endswith("m") and len(key) > 1


def _tonic_pc(key: str) -> int:
    tonic = key[:-1] if _is_minor_key(key) else key
    return _pc_from_name(tonic)


def _tonic_shift(src: str, dst: str) -> int:
    """Nearest tonic distance in semitones, in -6..+6 (tritone goes up)."""
    delta = (_tonic_pc(dst) - _tonic_pc(src)) % 12
    if delta > 6:
        delta -= 12
    return delta


def _key_label(key: str) -> str:
    if _is_minor_key(key):
        return f"{key[:-1]} minor"
    return f"{key} major"


def _key_from_label(label: str) -> str:
    text = (label or "").strip()
    if text in KEYS:
        return text
    if text.endswith(" minor"):
        key = text[: -len(" minor")] + "m"
    elif text.endswith(" major"):
        key = text[: -len(" major")]
    else:
        key = text
    if key not in KEYS:
        raise ValueError(f"Unsupported key {label!r}; native YuE2 keys are {', '.join(KEYS)}")
    return key


KEEP_CURRENT = "(keep current)"
KEY_LABELS = [_key_label(key) for key in KEYS]


def _transpose_key(key: str, semitones: int) -> str:
    if semitones % 12 == 0:
        return key
    minor = _is_minor_key(key)
    tonic = key[:-1] if minor else key
    target = (_pc_from_name(tonic) + semitones) % 12
    prefer = _prefer_flats(key)
    matches = []
    for cand, count in KEYS.items():
        cand_minor = _is_minor_key(cand)
        if cand_minor != minor:
            continue
        cand_tonic = cand[:-1] if cand_minor else cand
        if _pc_from_name(cand_tonic) == target:
            matches.append((cand, count))
    if not matches:
        raise ValueError(f"No native YuE2 key for {key!r} shifted {semitones:+d}")
    matches.sort(key=lambda item: (prefer != (item[1] < 0), abs(item[1])))
    return matches[0][0]


def _transpose_pitch_name(name: str, semitones: int, prefer_flats: bool) -> str:
    return _spell_pc(_pc_from_name(name) + semitones, prefer_flats)


def _transpose_chord(chord: str, semitones: int, prefer_flats: bool) -> str:
    if semitones % 12 == 0:
        return chord
    match = CHORD.fullmatch(chord)
    if match is None:
        raise ValueError(f"Unsupported chord {chord!r} in full-mode ABC")
    root = _transpose_pitch_name(match.group("root"), semitones, prefer_flats)
    quality = match.group("quality") or ""
    bass = match.group("bass")
    if bass:
        bass = _transpose_pitch_name(bass, semitones, prefer_flats)
        return f"{root}{quality}/{bass}"
    return f"{root}{quality}"


def _write_pitch(letter: str, written: int) -> str:
    idx = written // 12 - 1
    if idx < 0 or idx > 10:
        raise ValueError(f"Transposed pitch is out of ABC octave range ({written})")
    if idx >= 5:
        return letter.lower() + ("'" * (idx - 5))
    return letter.upper() + ("," * (4 - idx))


def _spell_midi(midi: int, key: str, out_local: dict[str, int], prefer_flats: bool) -> str:
    if not 0 <= midi <= 127:
        raise ValueError(f"Transposed MIDI pitch {midi} is out of range")
    pc = midi % 12
    key_alt = _key_accidentals(key)
    candidates = []
    for letter, natural in NATURAL.items():
        for alt in (0, 1, -1, 2, -2):
            if (natural + alt) % 12 != pc:
                continue
            written = midi - alt
            if written % 12 != natural or written < 0 or written > 127:
                continue
            current = out_local.get(letter, key_alt[letter])
            printed = "" if alt == current else ACC_TO_TOKEN[alt]
            # Prefer a pitch that the active key already implies (no printed accidental).
            cost = (20 if printed else 0) + abs(alt)
            if prefer_flats and alt > 0:
                cost += 3
            if not prefer_flats and alt < 0:
                cost += 3
            candidates.append((cost, alt, letter, written, printed))
    if not candidates:
        raise ValueError(f"Cannot spell MIDI {midi} in key {key}")
    _cost, alt, letter, written, printed = min(candidates)
    out_local[letter] = alt
    return f"{printed}{_write_pitch(letter, written)}"


class _VoiceState:
    def __init__(self, key: str):
        self.key = key
        self.local: dict[str, int] = {}
        self.out_local: dict[str, int] = {}
        self.pending: tuple[int, int] | None = None

    def reset_bar(self) -> None:
        self.local = {}
        self.out_local = {}

    def set_key(self, key: str) -> None:
        self.key = key
        self.reset_bar()


def _header_key(abc: str) -> str:
    for line in abc.splitlines():
        if line.startswith("K:"):
            key = line[2:].strip().split()[0]
            _key_accidentals(key)
            return key
    raise ValueError("ABC has no K: field")


def _rewrite_key_field(value: str, semitones: int, *, new_key: str | None = None) -> str:
    lead_len = len(value) - len(value.lstrip())
    lead = value[:lead_len]
    parts = value.strip().split(None, 1)
    if not parts:
        return value
    new = new_key if new_key is not None else _transpose_key(parts[0], semitones)
    extra = f" {parts[1]}" if len(parts) > 1 else ""
    return f"{lead}{new}{extra}"


def _write_key_for(
    state_key: str,
    semitones: int,
    rewrite_keys: bool,
    home_source_key: str | None,
    home_write_key: str | None,
) -> str:
    if rewrite_keys and home_write_key and state_key == home_source_key:
        return home_write_key
    return _transpose_key(state_key, semitones) if rewrite_keys else state_key


def _process_music(
    line: str,
    state: _VoiceState,
    semitones: int,
    rewrite: bool,
    rewrite_keys: bool,
    home_source_key: str | None = None,
    home_write_key: str | None = None,
) -> str:
    out = []
    cursor = 0
    write_key = _write_key_for(state.key, semitones, rewrite_keys, home_source_key, home_write_key)
    prefer_flats = _prefer_flats(write_key)
    while cursor < len(line):
        ch = line[cursor]
        if ch == "|":
            state.reset_bar()
            if rewrite:
                out.append(ch)
            cursor += 1
            continue
        if ch.isspace():
            if rewrite:
                out.append(ch)
            cursor += 1
            continue
        match = TOKEN.match(line, cursor)
        if match is None:
            if rewrite:
                out.append(ch)
            cursor += 1
            continue
        chord, key = match.group("chord", "key")
        if chord is not None:
            if rewrite:
                out.append(f'"{_transpose_chord(chord, semitones, prefer_flats)}"')
            cursor = match.end()
            continue
        if key is not None:
            state.set_key(key)
            write_key = _write_key_for(state.key, semitones, rewrite_keys, home_source_key, home_write_key)
            prefer_flats = _prefer_flats(write_key)
            if rewrite:
                emitted = write_key if rewrite_keys else key
                out.append(f"[K:{emitted}]")
            cursor = match.end()
            continue
        note, acc, marks, duration, tie = match.group(
            "note", "acc", "oct", "duration", "tie"
        )
        if note == "z":
            if rewrite:
                out.append(match.group(0))
            state.pending = None
            cursor = match.end()
            continue
        letter = note.upper()
        written = 60 + NATURAL[letter] + (12 if note.islower() else 0)
        written += 12 * ((marks or "").count("'") - (marks or "").count(","))
        key_alt = _key_accidentals(state.key)
        alteration = state.local.get(letter, key_alt[letter])
        if acc:
            alteration = ACC_FROM_TOKEN[acc]
            state.local[letter] = alteration
        pitch = written + alteration
        if state.pending is not None and not acc and written == state.pending[1]:
            pitch = state.pending[0]
        if rewrite:
            new_pitch = pitch + semitones
            out.append(
                f"{_spell_midi(new_pitch, write_key, state.out_local, prefer_flats)}"
                f"{duration or ''}{tie or ''}"
            )
        state.pending = (pitch, written) if tie else None
        cursor = match.end()
    return "".join(out) if rewrite else line


def transpose_abc(
    abc: str,
    vocal_semitones: int = 0,
    ins_semitones: int = 0,
    *,
    semitones: int | None = None,
    apply_to_ins: bool = False,
    target_key: str | None = None,
) -> str:
    """Shift Vocal and Ins independently. Melody and full (chords + K:) supported.

    `target_key` retunes both voices to that major/minor: tonic shift plus a
    rewritten header K:. Inline key changes keep their own mode.
    """
    if semitones is not None:
        vocal_semitones = int(semitones)
        ins_semitones = int(semitones) if apply_to_ins else 0
    vocal_semitones = int(vocal_semitones)
    ins_semitones = int(ins_semitones)
    if not abc:
        return abc
    source_key = _header_key(abc)
    home_write_key = None
    if target_key:
        target_key = _key_from_label(target_key)
        if target_key == source_key:
            return abc
        shift = _tonic_shift(source_key, target_key)
        vocal_semitones = ins_semitones = shift
        home_write_key = target_key
    elif vocal_semitones == 0 and ins_semitones == 0:
        return abc
    voices = {"vocal": _VoiceState(source_key), "ins": _VoiceState(source_key)}
    current = None
    same_shift = vocal_semitones == ins_semitones
    rewrite_keys = same_shift
    key_semitones = vocal_semitones if rewrite_keys else 0
    shift_for = {"vocal": vocal_semitones, "ins": ins_semitones}
    force_rewrite = home_write_key is not None
    lines_out = []
    for line in abc.splitlines(keepends=True):
        raw = line[:-1] if line.endswith("\n") else line
        newline = "\n" if line.endswith("\n") else ""
        stripped = raw.lstrip()
        voice_match = VOICE_LINE.match(stripped)
        if voice_match:
            current = voice_match.group(1).lower()
            lines_out.append(line)
            continue
        field = FIELD_LINE.match(stripped)
        if field:
            name, value = field.group(1), field.group(2)
            if name == "K":
                orig = value.strip().split()[0]
                for st in voices.values():
                    st.set_key(orig)
                if rewrite_keys:
                    indent = raw[: len(raw) - len(stripped)]
                    forced = home_write_key if orig == source_key and home_write_key else None
                    lines_out.append(
                        f"{indent}K:{_rewrite_key_field(value, key_semitones, new_key=forced)}{newline}"
                    )
                else:
                    lines_out.append(line)
            else:
                lines_out.append(line)
            continue
        if not stripped or stripped.startswith("%"):
            lines_out.append(line)
            continue
        state = voices.get(current) if current in voices else None
        if state is None:
            lines_out.append(line)
            continue
        amount = shift_for.get(current, 0)
        do_rewrite = force_rewrite or amount != 0
        rewritten = _process_music(
            raw,
            state,
            amount,
            rewrite=do_rewrite,
            rewrite_keys=rewrite_keys,
            home_source_key=source_key if home_write_key else None,
            home_write_key=home_write_key,
        )
        lines_out.append((rewritten if do_rewrite else raw) + newline)
    return "".join(lines_out)


def change_key(abc: str, to_key: str) -> str:
    """Move the song to `to_key` (native major or minor). Both voices shift together."""
    return transpose_abc(abc, target_key=to_key)


class YuE2StyleTags:
    """Pick skippable YuE2 style fragments and output one style line."""

    @classmethod
    def INPUT_TYPES(cls):
        skip = {"default": SKIP, "tooltip": "Skip this section to omit it from the style line."}
        return {
            "required": {
                "language": (choices(LANGUAGES), {**skip, "tooltip": "Sung language. Skip to omit."}),
                "genre": (
                    choices(GENRES),
                    {**skip, "tooltip": "Genre / subgenre. Only the subgenre is written. Skip to omit."},
                ),
                "vocal": (choices(VOCALS), {**skip, "tooltip": "Lead vocal character. Skip to omit."}),
                "mood": (choices(MOODS), {**skip, "tooltip": "Mood or energy. Skip to omit."}),
                "percussion": (
                    choices(PERCUSSION),
                    {**skip, "tooltip": "Drum kit or percussion. Skip to omit."},
                ),
                "extra_percussion": (
                    choices(PERCUSSION),
                    {**skip, "tooltip": "Second percussion color. Skip to omit."},
                ),
                "instrument_1": (
                    choices(INSTRUMENTS),
                    {**skip, "tooltip": "First instrument. Skip to omit."},
                ),
                "instrument_2": (
                    choices(INSTRUMENTS),
                    {**skip, "tooltip": "Second instrument. Skip to omit."},
                ),
                "instrument_3": (
                    choices(INSTRUMENTS),
                    {**skip, "tooltip": "Third instrument. Skip to omit."},
                ),
                "tempo": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "placeholder": TEMPO_PLACEHOLDER,
                        "tooltip": TEMPO_HINT,
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("style",)
    FUNCTION = "run"
    CATEGORY = "audio/yue2"
    DESCRIPTION = (
        "Build a YuE2 style line from language, genre, vocal, mood, percussion, "
        "instruments, and an optional tempo. Any section set to (skip), and an "
        "empty tempo, is left out. Wire style into YuE2 Generate ABC or Generate Music."
    )

    def run(
        self,
        language: str = SKIP,
        genre: str = SKIP,
        vocal: str = SKIP,
        mood: str = SKIP,
        percussion: str = SKIP,
        extra_percussion: str = SKIP,
        instrument_1: str = SKIP,
        instrument_2: str = SKIP,
        instrument_3: str = SKIP,
        tempo: str = "",
    ):
        style = build_style(
            language=language,
            genre=genre,
            vocal=vocal,
            mood=mood,
            percussion=percussion,
            extra_percussion=extra_percussion,
            instrument_1=instrument_1,
            instrument_2=instrument_2,
            instrument_3=instrument_3,
            tempo=tempo,
        )
        return {"ui": {"text": [style or "(empty style — every section skipped)"]}, "result": (style,)}


class YuE2AbcTransposeVocal:
    """Transpose YuE2 ABC; Vocal and Ins have separate semitone amounts."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "abc": (
                    "STRING",
                    {
                        "forceInput": True,
                        "tooltip": "YuE2 / SheetSage2 ABC (melody or full).",
                    },
                ),
                "vocal_semitones": (
                    "INT",
                    {
                        "default": 0,
                        "min": -24,
                        "max": 24,
                        "tooltip": "V: Vocal shift. +1 is C→C#; ±12 is one octave. 0 leaves Vocal unchanged.",
                    },
                ),
                "ins_semitones": (
                    "INT",
                    {
                        "default": 0,
                        "min": -24,
                        "max": 24,
                        "tooltip": "V: Ins shift. Independent of Vocal. 0 leaves instruments unchanged.",
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("abc",)
    FUNCTION = "run"
    CATEGORY = "audio/yue2"
    DESCRIPTION = (
        "Transpose YuE2/SheetSage2 ABC by any number of semitones, with separate "
        "amounts for V: Vocal and V: Ins. Melody moves notes; full mode also moves "
        "quoted chords. K: is rewritten only when both voices move by the same amount."
    )

    def run(self, abc: str, vocal_semitones: int = 0, ins_semitones: int = 0):
        return (transpose_abc(abc, int(vocal_semitones), int(ins_semitones)),)


class YuE2AbcChangeKey:
    """Change YuE2 ABC to any native major or minor key."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "abc": (
                    "STRING",
                    {
                        "forceInput": True,
                        "tooltip": "YuE2 / SheetSage2 ABC (melody or full).",
                    },
                ),
                "to_key": (
                    [KEEP_CURRENT, *KEY_LABELS],
                    {
                        "default": KEEP_CURRENT,
                        "tooltip": (
                            "Destination key. Default keeps the ABC as-is. After a run, "
                            "the menu selects the detected K: so you can change it."
                        ),
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("abc", "detected_key")
    FUNCTION = "run"
    CATEGORY = "audio/yue2"
    DESCRIPTION = (
        "Change YuE2/SheetSage2 ABC to any native major or minor key. Reads the "
        "header K: (shown after you queue once). Picking a new key shifts both "
        "voices by the nearest tonic distance and rewrites K: and chords. "
        "(keep current) does not transpose."
    )

    def run(self, abc: str, to_key: str = KEEP_CURRENT):
        source = abc or ""
        if not source.strip():
            return {
                "ui": {"detected_key": [""], "text": ["No ABC."]},
                "result": ("", ""),
            }
        detected = _header_key(source)
        label = _key_label(detected)
        if to_key in (KEEP_CURRENT, "", None):
            msg = f"Detected {label}. Output unchanged."
            return {
                "ui": {"detected_key": [label], "text": [msg]},
                "result": (source, detected),
            }
        target = _key_from_label(to_key)
        if target == detected:
            msg = f"Detected {label}. Already in that key."
            out = source
        else:
            out = change_key(source, target)
            shift = _tonic_shift(detected, target)
            msg = (
                f"Detected {label}. Changed to {_key_label(target)} "
                f"({shift:+d} semitone{'s' if abs(shift) != 1 else ''})."
            )
        return {
            "ui": {"detected_key": [label], "text": [msg]},
            "result": (out, detected),
        }


class YuE2AbcAudit:
    """List strophic/register ABC problems and apply selected numbered fixes."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "abc": (
                    "STRING",
                    {
                        "forceInput": True,
                        "tooltip": "YuE2 / SheetSage2 ABC to inspect.",
                    },
                ),
                "fixes": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": False,
                        "tooltip": (
                            "Problem numbers to apply: 1,3 or 1-3 or all. "
                            "Negative (-2) uses that later verse/chorus as the template "
                            "for every section of the same kind. Empty lists only."
                        ),
                    },
                ),
            },
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("abc", "report")
    FUNCTION = "run"
    CATEGORY = "audio/yue2"
    DESCRIPTION = (
        "Inspect YuE2/SheetSage2 ABC for hymn-style problems (bass/tenor register "
        "splits, extra M:1/4 bars, verses/choruses that do not match the first). "
        "Queue once with fixes empty, read the numbered list on the node, then set "
        "fixes to those numbers (or all) and queue again. Use -N when the later "
        "verse/chorus is the good one."
    )

    def run(self, abc: str, fixes: str = ""):
        source = abc or ""
        problems = find_problems(source, transpose_vocal=transpose_abc)
        selected, warnings = parse_fix_ids(fixes, len(problems))
        out, apply_warnings = apply_problems(source, problems, selected)
        warnings.extend(apply_warnings)
        remaining = (
            find_problems(out, transpose_vocal=transpose_abc) if selected else problems
        )
        report = format_report(problems, selected, warnings, remaining if selected else [])
        return {"ui": {"text": [report]}, "result": (out, report)}


NODE_CLASS_MAPPINGS = {
    "YuE2AbcTransposeVocal": YuE2AbcTransposeVocal,
    "YuE2AbcChangeKey": YuE2AbcChangeKey,
    "YuE2AbcAudit": YuE2AbcAudit,
    "YuE2StyleTags": YuE2StyleTags,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "YuE2AbcTransposeVocal": "comfyui-YUE2-ABC-Transpose",
    "YuE2AbcChangeKey": "YuE2 ABC Change Key",
    "YuE2AbcAudit": "YuE2 ABC Audit",
    "YuE2StyleTags": "YuE2 Style Tags",
}
