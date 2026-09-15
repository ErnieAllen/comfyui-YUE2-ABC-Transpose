"""Transpose YuE2/SheetSage2 ABC by any number of semitones."""

from __future__ import annotations

import re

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
    return key.endswith("m")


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


def _rewrite_key_field(value: str, semitones: int) -> str:
    lead_len = len(value) - len(value.lstrip())
    lead = value[:lead_len]
    parts = value.strip().split(None, 1)
    if not parts:
        return value
    new = _transpose_key(parts[0], semitones)
    extra = f" {parts[1]}" if len(parts) > 1 else ""
    return f"{lead}{new}{extra}"


def _process_music(
    line: str,
    state: _VoiceState,
    semitones: int,
    rewrite: bool,
    rewrite_keys: bool,
) -> str:
    out = []
    cursor = 0
    write_key = _transpose_key(state.key, semitones) if rewrite_keys else state.key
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
            write_key = _transpose_key(state.key, semitones) if rewrite_keys else state.key
            prefer_flats = _prefer_flats(write_key)
            if rewrite:
                emitted = _transpose_key(key, semitones) if rewrite_keys else key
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
) -> str:
    """Shift Vocal and Ins independently. Melody and full (chords + K:) supported."""
    if semitones is not None:
        vocal_semitones = int(semitones)
        ins_semitones = int(semitones) if apply_to_ins else 0
    vocal_semitones = int(vocal_semitones)
    ins_semitones = int(ins_semitones)
    if not abc or (vocal_semitones == 0 and ins_semitones == 0):
        return abc
    source_key = _header_key(abc)
    voices = {"vocal": _VoiceState(source_key), "ins": _VoiceState(source_key)}
    current = None
    same_shift = vocal_semitones == ins_semitones
    rewrite_keys = same_shift
    key_semitones = vocal_semitones if rewrite_keys else 0
    shift_for = {"vocal": vocal_semitones, "ins": ins_semitones}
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
                    lines_out.append(
                        f"{indent}K:{_rewrite_key_field(value, key_semitones)}{newline}"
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
        rewritten = _process_music(
            raw,
            state,
            amount,
            rewrite=amount != 0,
            rewrite_keys=rewrite_keys,
        )
        lines_out.append((rewritten if amount != 0 else raw) + newline)
    return "".join(lines_out)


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


NODE_CLASS_MAPPINGS = {
    "YuE2AbcTransposeVocal": YuE2AbcTransposeVocal,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "YuE2AbcTransposeVocal": "comfyui-YUE2-ABC-Transpose",
}
