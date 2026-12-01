"""Find and optionally fix SheetSage2/YuE2 ABC problems in strophic songs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Callable

TOKEN = re.compile(
    r'"(?P<chord>[^"\n]*)"|\[K:(?P<key>[^\]\n]+)\]|'
    r"(?P<acc>\^\^|__|\^|_|=)?(?P<note>[A-Ga-gz])"
    r"(?P<oct>[,']*)(?P<duration>[0-9]*)(?P<tie>-?)"
)
VOICE_LINE = re.compile(r"^V:\s*(\S+)", re.IGNORECASE)
FIELD_LINE = re.compile(r"^([A-Za-z]):(.*)$")
Z_MEASURE = re.compile(r"^Z(\d*)$")
METER_RE = re.compile(r"^(\d+)/(\d+)$")
NATURAL = dict(zip("CDEFGAB", (0, 2, 4, 5, 7, 9, 11)))
PC_NAME = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
KEYS = {
    **dict(zip(("Cb", "Gb", "Db", "Ab", "Eb", "Bb", "F", "C", "G", "D", "A", "E", "B", "F#", "C#"), range(-7, 8))),
    **dict(zip(("Abm", "Ebm", "Bbm", "Fm", "Cm", "Gm", "Dm", "Am", "Em", "Bm", "F#m", "C#m", "G#m", "D#m", "A#m"), range(-7, 8))),
}
STROPHE_KINDS = ("verse", "chorus")
TENOR_FLOOR = 48  # C3
OCTAVE_MAX = 69  # A4: do not offer +12 if the top is already above this


def midi_name(midi: int) -> str:
    return f"{PC_NAME[midi % 12]}{midi // 12 - 1}"


def _key_accidentals(key: str) -> dict[str, int]:
    if key not in KEYS:
        raise ValueError(f"Unsupported key {key!r}")
    count = KEYS[key]
    result = {letter: 0 for letter in NATURAL}
    for letter in ("FCGDAEB" if count > 0 else "BEADGCF")[: abs(count)]:
        result[letter] = 1 if count > 0 else -1
    return result


def _parse_meter(text: str) -> tuple[int, int]:
    match = METER_RE.fullmatch(text.strip().split()[0])
    if match is None:
        raise ValueError(f"Unsupported meter {text!r}")
    return int(match.group(1)), int(match.group(2))


def _bar_units(meter: tuple[int, int], l_den: int) -> int:
    n, d = meter
    units = n * l_den // d
    if units <= 0:
        raise ValueError(f"Meter {meter} is shorter than L:1/{l_den}")
    return units


def _header_fields(lines: list[str]) -> tuple[tuple[int, int], int, str]:
    meter, l_den, key = (4, 4), 8, "C"
    for raw in lines:
        stripped = raw.strip()
        field = FIELD_LINE.match(stripped)
        if not field:
            continue
        name, value = field.group(1), field.group(2)
        if name == "M":
            meter = _parse_meter(value)
        elif name == "L":
            parts = value.strip().split("/")
            if len(parts) != 2 or parts[0] != "1":
                raise ValueError(f"Unsupported L: field {value!r}")
            l_den = int(parts[1])
        elif name == "K":
            key = value.strip().split()[0]
            _key_accidentals(key)
    return meter, l_den, key


@dataclass
class VoiceScan:
    meters: list[tuple[int, int]] = field(default_factory=list)
    quarters: Fraction = Fraction(0)
    bars: int = 0
    midi: list[int] = field(default_factory=list)


@dataclass
class Section:
    kind: str
    title: str
    start: int
    end: int
    body: list[str]
    vocal: VoiceScan = field(default_factory=VoiceScan)
    ins: VoiceScan = field(default_factory=VoiceScan)


@dataclass
class Problem:
    number: int
    kind: str
    explanation: str
    apply: Callable[[str], str]
    apply_reverse: Callable[[str], str] | None = None


def _measure_units(body: str) -> int:
    if Z_MEASURE.fullmatch(body.strip()):
        return 0
    units = 0
    cursor = 0
    while cursor < len(body):
        if body[cursor].isspace() or body[cursor] == "|":
            cursor += 1
            continue
        match = TOKEN.match(body, cursor)
        if match is None:
            cursor += 1
            continue
        if match.group("chord") is not None or match.group("key") is not None:
            cursor = match.end()
            continue
        if match.group("note") is None:
            cursor = match.end()
            continue
        units += int(match.group("duration") or "1")
        cursor = match.end()
    return units


def _z_bars(body: str) -> int:
    match = Z_MEASURE.fullmatch(body.strip())
    if not match:
        return 0
    return int(match.group(1) or "1")


def _scan_music(
    line: str,
    meter: tuple[int, int],
    l_den: int,
    key: str,
    collect_midi: bool,
) -> VoiceScan:
    scan = VoiceScan()
    bar_len = _bar_units(meter, l_den)
    units_per_quarter = l_den // 4
    local: dict[str, int] = {}
    pending: tuple[int, int] | None = None
    key_alt = _key_accidentals(key)

    def flush_bar_reset() -> None:
        nonlocal local
        local = {}

    parts = line.strip().split("|")
    if parts and parts[-1].strip() == "":
        parts = parts[:-1]
    for part in parts:
        body = part.strip()
        if not body:
            continue
        z_bars = _z_bars(body)
        if z_bars:
            scan.bars += z_bars
            scan.meters.extend([meter] * z_bars)
            scan.quarters += Fraction(meter[0] * 4, meter[1]) * z_bars
            flush_bar_reset()
            pending = None
            continue
        units = _measure_units(body)
        n_bars = max(1, (units + bar_len - 1) // bar_len) if bar_len else 1
        if units == bar_len:
            n_bars = 1
        elif units % bar_len == 0 and units > 0:
            n_bars = units // bar_len
        scan.bars += n_bars
        scan.meters.extend([meter] * n_bars)
        scan.quarters += Fraction(units, units_per_quarter) if units_per_quarter else 0
        if collect_midi:
            cursor = 0
            while cursor < len(body):
                if body[cursor].isspace():
                    cursor += 1
                    continue
                match = TOKEN.match(body, cursor)
                if match is None:
                    cursor += 1
                    continue
                if match.group("chord") is not None:
                    cursor = match.end()
                    continue
                if match.group("key") is not None:
                    cursor = match.end()
                    continue
                note, acc, marks, tie = match.group("note", "acc", "oct", "tie")
                if note == "z":
                    pending = None
                    cursor = match.end()
                    continue
                letter = note.upper()
                written = 60 + NATURAL[letter] + (12 if note.islower() else 0)
                written += 12 * ((marks or "").count("'") - (marks or "").count(","))
                alteration = local.get(letter, key_alt[letter])
                if acc:
                    alteration = {"": 0, "=": 0, "_": -1, "__": -2, "^": 1, "^^": 2}[acc]
                    local[letter] = alteration
                pitch = written + alteration
                if pending is not None and not acc and written == pending[1]:
                    pitch = pending[0]
                if pending is None:
                    scan.midi.append(pitch)
                pending = (pitch, written) if tie else None
                cursor = match.end()
        flush_bar_reset()
    return scan


def _kind_from_title(title: str) -> str:
    token = title.lstrip("%").strip().split()[0].lower() if title.strip() else "section"
    return token


def split_sections(abc: str) -> tuple[list[str], list[Section]]:
    lines = abc.splitlines(keepends=True)
    header: list[str] = []
    i = 0
    while i < len(lines) and not lines[i].lstrip().startswith("%"):
        header.append(lines[i])
        i += 1
    sections: list[Section] = []
    while i < len(lines):
        title = lines[i]
        start = i
        i += 1
        body: list[str] = []
        while i < len(lines) and not lines[i].lstrip().startswith("%"):
            body.append(lines[i])
            i += 1
        sections.append(Section(_kind_from_title(title), title, start, i, body))
    return header, sections


def _join_abc(header: list[str], sections: list[Section]) -> str:
    parts = list(header)
    for section in sections:
        parts.append(section.title if section.title.endswith("\n") else section.title + "\n")
        parts.extend(section.body)
    text = "".join(parts)
    if abc_has_trailing_newline(header, sections) and not text.endswith("\n"):
        text += "\n"
    return text


def abc_has_trailing_newline(header: list[str], sections: list[Section]) -> bool:
    if sections:
        if sections[-1].body:
            return sections[-1].body[-1].endswith("\n")
        return sections[-1].title.endswith("\n")
    return bool(header) and header[-1].endswith("\n")


def _scan_section(section: Section, meter0: tuple[int, int], l_den: int, key: str) -> None:
    meter = {"vocal": meter0, "ins": meter0}
    current = None
    for raw in section.body:
        stripped = raw.strip()
        if not stripped:
            continue
        voice_match = VOICE_LINE.match(stripped)
        if voice_match:
            current = voice_match.group(1).lower()
            continue
        field = FIELD_LINE.match(stripped)
        if field:
            if field.group(1) == "M" and current in meter:
                meter[current] = _parse_meter(field.group(2))
            elif field.group(1) == "K":
                key = field.group(2).strip().split()[0]
            continue
        if stripped.startswith("%") or current not in ("vocal", "ins"):
            continue
        scan = _scan_music(stripped, meter[current], l_den, key, collect_midi=current == "vocal")
        target = section.vocal if current == "vocal" else section.ins
        target.meters.extend(scan.meters)
        target.quarters += scan.quarters
        target.bars += scan.bars
        target.midi.extend(scan.midi)


def _contour_mismatch(a: list[int], b: list[int]) -> str | None:
    if not a or not b:
        return None
    if abs(len(a) - len(b)) > 2:
        return f"{len(b)} sung notes vs {len(a)}"
    n = min(len(a), len(b))
    mismatches = sum(1 for i in range(n) if (a[i] % 12) != (b[i] % 12))
    if n and mismatches / n > 0.25:
        return f"pitch-class contour differs on {mismatches}/{n} notes"
    return None


def _replace_kind_instance(abc: str, kind: str, instance: int, source: int = 1) -> str:
    header, sections = split_sections(abc)
    matches = [s for s in sections if s.kind == kind]
    if (
        instance < 1
        or source < 1
        or instance > len(matches)
        or source > len(matches)
        or instance == source
    ):
        return abc
    gold = list(matches[source - 1].body)
    matches[instance - 1].body = gold
    return _join_abc(header, sections)


def _copy_kind_from(abc: str, kind: str, source: int) -> str:
    """Copy section `source` (1-based) onto every other instance of that kind."""
    header, sections = split_sections(abc)
    matches = [s for s in sections if s.kind == kind]
    if source < 1 or source > len(matches):
        return abc
    gold = list(matches[source - 1].body)
    for i, section in enumerate(matches):
        if i != source - 1:
            section.body = list(gold)
    return _join_abc(header, sections)


def parse_fix_ids(text: str, count: int) -> tuple[list[int], list[str]]:
    """Parse `1,3`, `1-3`, `-2`, or `all` into signed problem numbers.

    A negative number reverses a strophic copy: use that later section as
    the template for every instance of the same kind.
    """
    warnings: list[str] = []
    raw = (text or "").strip().lower()
    if not raw or raw in ("none", "0"):
        return [], warnings
    if raw == "all":
        return list(range(1, count + 1)), warnings
    chosen: list[int] = []

    def add(n: int) -> None:
        if n in chosen or -n in chosen:
            return
        chosen.append(n)

    for part in raw.split(","):
        token = part.strip()
        if not token:
            continue
        if re.fullmatch(r"-?\d+", token):
            n = int(token)
            if n == 0:
                warnings.append("ignored 0")
                continue
            if not 1 <= abs(n) <= count:
                warnings.append(f"ignored {n} (not in 1–{count})")
                continue
            add(n)
            continue
        if re.fullmatch(r"\d+-\d+", token):
            start_s, end_s = token.split("-", 1)
            start, end = int(start_s), int(end_s)
            if start > end:
                start, end = end, start
            for n in range(start, end + 1):
                if 1 <= n <= count:
                    add(n)
                else:
                    warnings.append(f"ignored {n} (not in 1–{count})")
            continue
        warnings.append(f"ignored {token!r}")
    return chosen, warnings


def find_problems(abc: str, *, transpose_vocal: Callable[[str, int, int], str] | None = None) -> list[Problem]:
    if not (abc or "").strip():
        return []
    header, sections = split_sections(abc)
    meter0, l_den, key = _header_fields(header)
    for section in sections:
        _scan_section(section, meter0, l_den, key)

    problems: list[Problem] = []

    vocal_midi = [p for section in sections for p in section.vocal.midi]
    if vocal_midi:
        low = min(vocal_midi)
        high = max(vocal_midi)
        bass_notes = sum(1 for p in vocal_midi if p < TENOR_FLOOR)
        if bass_notes and high <= OCTAVE_MAX + 7:
            def raise_vocal(text: str, _low=low, _n=bass_notes) -> str:
                if transpose_vocal is None:
                    return text
                return transpose_vocal(text, 12, 0)

            split = high >= 60 and low < TENOR_FLOOR
            extra = (
                f" Those low notes sit with tenor-range notes (up to {midi_name(high)}), so YuE2 often flips between bass and tenor."
                if split
                else ""
            )
            problems.append(
                Problem(
                    0,
                    "low_vocal",
                    (
                        f"Vocal melody reaches {midi_name(low)}, below tenor C3. "
                        f"{bass_notes} notes are in bass register.{extra} "
                        "Fix: raise V: Vocal one octave; Ins is unchanged."
                    ),
                    raise_vocal,
                )
            )

    by_kind: dict[str, list[tuple[int, Section]]] = {}
    counts: dict[str, int] = {}
    for section in sections:
        counts[section.kind] = counts.get(section.kind, 0) + 1
        by_kind.setdefault(section.kind, []).append((counts[section.kind], section))

    for kind in STROPHE_KINDS:
        items = by_kind.get(kind, [])
        if len(items) < 2:
            continue
        _idx0, gold = items[0]
        for instance, section in items[1:]:
            reasons: list[str] = []
            if section.vocal.meters != gold.vocal.meters:
                extra = sorted({f"{n}/{d}" for n, d in section.vocal.meters if (n, d) not in gold.vocal.meters})
                if extra:
                    reasons.append("extra meter " + ", ".join(extra))
                if section.vocal.bars != gold.vocal.bars:
                    reasons.append(f"{section.vocal.bars} bars vs {gold.vocal.bars}")
                elif section.vocal.quarters != gold.vocal.quarters:
                    reasons.append(
                        f"{section.vocal.quarters} quarter notes vs {gold.vocal.quarters}"
                    )
            elif section.vocal.bars != gold.vocal.bars:
                reasons.append(f"{section.vocal.bars} bars vs {gold.vocal.bars}")
            contour = _contour_mismatch(gold.vocal.midi, section.vocal.midi)
            if contour:
                reasons.append(contour)
            if not reasons:
                continue

            def replace(text: str, _kind=kind, _instance=instance) -> str:
                return _replace_kind_instance(text, _kind, _instance, source=1)

            def replace_reverse(text: str, _kind=kind, _instance=instance) -> str:
                return _copy_kind_from(text, _kind, _instance)

            problems.append(
                Problem(
                    0,
                    "strophe",
                    (
                        f"{kind.capitalize()} {instance} does not match {kind} 1: "
                        + "; ".join(reasons)
                        + f". Lyrics on later lines of {kind} {instance} can sit on the wrong notes. "
                        f"Fix: rewrite {kind} {instance} using {kind} 1. "
                        f"Use -N to rewrite every {kind} from {kind} {instance} instead."
                    ),
                    replace,
                    replace_reverse,
                )
            )

    for i, problem in enumerate(problems, start=1):
        problem.number = i
    return problems


def format_report(
    problems: list[Problem],
    selected: list[int],
    warnings: list[str],
    remaining: list[Problem],
) -> str:
    selected = list(selected)
    lines: list[str] = []
    if not problems:
        lines.append("No problems found. Output ABC is unchanged unless a previous fix already applied.")
    else:
        lines.append(
            "Found "
            f"{len(problems)} problem(s). Set fixes to comma-separated numbers (or all) "
            "and queue again. A negative number (-2) uses that later verse/chorus as the "
            "template for every section of the same kind."
        )
        lines.append("")
        for problem in problems:
            if problem.number in selected:
                mark = " [selected]"
            elif -problem.number in selected:
                mark = " [selected reversed]"
            else:
                mark = ""
            lines.append(f"{problem.number}. {problem.explanation}{mark}")
    if warnings:
        lines.append("")
        lines.append("Warnings: " + "; ".join(warnings))
    lines.append("")
    if selected:
        known = {p.number for p in problems}
        applied = ", ".join(str(n) for n in selected if abs(n) in known)
        lines.append(f"Applied: {applied or 'none'}.")
    else:
        lines.append("Applied: none. Output ABC is unchanged.")
    if selected:
        lines.append("")
        if remaining:
            lines.append("Remaining after this pass:")
            for problem in remaining:
                lines.append(f"- {problem.explanation}")
        else:
            lines.append("Remaining after this pass: none.")
    return "\n".join(lines) + "\n"


def apply_problems(abc: str, problems: list[Problem], selected: list[int]) -> tuple[str, list[str]]:
    """Apply signed fix ids in order. Negative ids reverse a strophic copy."""
    by_num = {p.number: p for p in problems}
    out = abc
    warnings: list[str] = []
    for n in selected:
        problem = by_num.get(abs(n))
        if problem is None:
            continue
        if n < 0:
            if problem.apply_reverse is None:
                warnings.append(f"{n} ignored; only verse/chorus copies can be reversed")
                continue
            out = problem.apply_reverse(out)
        else:
            out = problem.apply(out)
    return out, warnings
