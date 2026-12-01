"""Build a YuE2 style line from skippable combo fragments."""

from __future__ import annotations

SKIP = "(skip)"

LANGUAGES = [
    "English",
    "Mandarin",
    "Cantonese",
    "Chinese",
    "Japanese",
    "Korean",
    "Spanish",
    "French",
    "Portuguese",
    "German",
    "Italian",
    "Russian",
]

GENRES = [
    "Pop / pop",
    "Pop / contemporary pop",
    "Pop / indie pop",
    "Pop / dance pop",
    "Pop / city pop",
    "Pop / synthpop",
    "Pop / K-pop",
    "Rock / rock",
    "Rock / classic rock",
    "Rock / indie rock",
    "Rock / alternative rock",
    "Rock / pop rock",
    "Rock / arena rock",
    "Rock / punk",
    "Rock / grunge",
    "Metal / metal",
    "Metal / heavy metal",
    "Metal / thrash metal",
    "Metal / death metal",
    "Metal / black metal",
    "Metal / power metal",
    "Metal / symphonic metal",
    "Hip-hop / hip-hop",
    "Hip-hop / rap",
    "Hip-hop / trap",
    "R&B / R&B",
    "R&B / neo-soul",
    "R&B / soul",
    "Electronic / electronic",
    "Electronic / house",
    "Electronic / techno",
    "Electronic / EDM",
    "Electronic / synthwave",
    "Electronic / lo-fi",
    "Electronic / ambient",
    "Electronic / downtempo",
    "Jazz / jazz",
    "Jazz / smooth jazz",
    "Jazz / jazz-funk",
    "Jazz / bossa nova",
    "Funk / funk",
    "Funk / disco",
    "Folk / folk",
    "Folk / indie folk",
    "Folk / singer-songwriter",
    "Country / country",
    "Country / Americana",
    "Country / bluegrass",
    "Sacred / gospel",
    "Sacred / gospel hymn",
    "Sacred / cinematic gospel",
    "Sacred / choral",
    "Cinematic / soundtrack",
    "Cinematic / orchestral",
    "World / reggae",
    "World / salsa",
    "World / flamenco",
    "World / Latin pop",
    "World / Celtic",
]

VOCALS = [
    "warm female vocal",
    "expressive female vocal",
    "soft female vocal",
    "airy female soprano vocal",
    "velvety female mezzo vocal",
    "smoky female alto vocal",
    "expressive male vocal",
    "warm male tenor vocal",
    "solo mellow male tenor vocal",
    "raspy male baritone",
    "warm smooth male baritone",
    "deep resonant male bass vocal",
    "solo mellow male bass vocal",
    "male and female duet",
    "choir",
    "rap lead",
    "instrumental, no lead vocal",
]

MOODS = [
    "uplifting",
    "hopeful",
    "solemn",
    "solemn and hopeful",
    "melancholic",
    "intimate",
    "anthemic",
    "energetic",
    "relaxed",
    "dreamy",
    "nostalgic",
    "aggressive",
    "epic",
    "joyful",
    "dark",
    "romantic",
    "calm",
    "soulful",
    "festive",
    "tender",
    "cinematic",
    "late-night",
    "playful",
]

PERCUSSION = [
    "acoustic drum kit",
    "restrained drums",
    "tight drums",
    "soft drums",
    "light drums",
    "brushed drums",
    "epic drums",
    "driving drums",
    "double-kick drums",
    "trap drums",
    "808 drums",
    "drum machine",
    "lo-fi drums",
    "marching snare",
    "brushed snare",
    "cajón",
    "congas",
    "bongos",
    "djembe",
    "tabla",
    "tambourine",
    "shaker",
    "maracas",
    "claps",
    "finger snaps",
    "palmas",
    "triangle",
    "cowbell",
    "timpani",
    "steel pan",
    "glockenspiel",
    "marimba",
    "xylophone",
    "vibraphone",
    "church bells",
]

INSTRUMENTS = [
    "piano",
    "acoustic piano",
    "Rhodes piano",
    "electric piano",
    "organ",
    "church organ",
    "synthesizer",
    "analog synths",
    "pad synths",
    "strings",
    "soft strings",
    "orchestral strings",
    "violin",
    "cello",
    "harp",
    "acoustic guitar",
    "nylon-string guitar",
    "electric guitar",
    "clean electric guitar",
    "overdriven electric guitar",
    "pedal steel guitar",
    "banjo",
    "ukulele",
    "bass",
    "electric bass",
    "rounded electric bass",
    "upright bass",
    "synth bass",
    "saxophone",
    "tenor saxophone",
    "alto saxophone",
    "trumpet",
    "trombone",
    "brass",
    "flute",
    "harmonica",
    "fiddle",
    "erhu",
    "sitar",
    "accordion",
]

TEMPO_HINT = (
    "Leave empty to skip. Type a BPM (88 or 88 BPM) or a description: "
    "slow, upbeat, mid tempo, relaxed, unhurried, fast."
)
TEMPO_PLACEHOLDER = "88 BPM, slow, upbeat, mid tempo, relaxed, unhurried, fast"


def choices(options: list[str]) -> list[str]:
    return [SKIP, *options]


def is_skip(value: str | None) -> bool:
    text = (value or "").strip()
    return text == "" or text == SKIP


def genre_fragment(value: str | None) -> str:
    text = (value or "").strip()
    if is_skip(text):
        return ""
    if " / " in text:
        return text.split(" / ", 1)[1].strip()
    return text


def tempo_fragment(value: str | None) -> str:
    text = (value or "").strip()
    if not text or text == SKIP:
        return ""
    if text.isdigit():
        return f"{text} BPM"
    return text


def build_style(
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
) -> str:
    """Join selected fragments with commas. Skip empty or (skip) parts."""
    raw = [
        "" if is_skip(language) else language.strip(),
        genre_fragment(genre),
        "" if is_skip(vocal) else vocal.strip(),
        "" if is_skip(mood) else mood.strip(),
        "" if is_skip(percussion) else percussion.strip(),
        "" if is_skip(extra_percussion) else extra_percussion.strip(),
        "" if is_skip(instrument_1) else instrument_1.strip(),
        "" if is_skip(instrument_2) else instrument_2.strip(),
        "" if is_skip(instrument_3) else instrument_3.strip(),
        tempo_fragment(tempo),
    ]
    parts: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not item or item in seen:
            continue
        seen.add(item)
        parts.append(item)
    return ", ".join(parts)
