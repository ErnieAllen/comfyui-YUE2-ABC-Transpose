# comfyui-YUE2-ABC-Transpose

ComfyUI nodes for YuE2 / SheetSage2 ABC: chromatic transpose (**Vocal** and **Ins** separately), change to any major/minor key, an audit/fix node for register and verse/chorus mismatches, and a style-tag picker that builds the YuE2 **Style** line. Transpose works with both **melody** (notes only) and **full** (notes plus quoted chords).

![comfyui-YUE2-ABC-Transpose node](screenshot.png)

The screenshot drops instruments by 4 semitones (`ins_semitones = -4`) and vocals one octave below that (`vocal_semitones = -16`, which is −4 plus −12).

## Install

Clone into ComfyUI's custom nodes folder, then restart ComfyUI:

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/ErnieAllen/comfyui-YUE2-ABC-Transpose.git
```

Search for **comfyui-YUE2-ABC-Transpose**, **YuE2 ABC Change Key**, **YuE2 ABC Audit**, or **YuE2 Style Tags**.

## Use

Wire it between transcription and generation:

`SheetSage2 Audio to ABC` → **comfyui-YUE2-ABC-Transpose** → `YuE2 Generate Music` (`abc`)

| Widget | Meaning |
|---|---|
| `abc` | ABC in (socket only) and ABC out |
| `vocal_semitones` | Shift `V: Vocal`. `+1` is C→C♯. `±12` is one octave. `0` leaves Vocal alone |
| `ins_semitones` | Same, for `V: Ins`, independent of Vocal |

Quoted chords move with the voice they sit on. The `K:` field is rewritten only when both amounts are the same and non-zero. If they differ, the original key stays and accidentals are written per voice.

## YuE2 ABC Change Key

`SheetSage2 Audio to ABC` → **YuE2 ABC Change Key** → `YuE2 Generate Music` (`abc`)

Retune the whole song (both voices, plus quoted chords) to any native YuE2 major or minor key.

ComfyUI cannot set a combo from the ABC until after a run, so `to_key` defaults to **(keep current)**. Queue once: the node reads header `K:` and the menu selects that key (for example `C# major`). Pick another key and queue again.

| Widget / output | Meaning |
|---|---|
| `abc` in / out | ABC; unchanged while `to_key` is `(keep current)` or the detected key |
| `to_key` | `(keep current)` or any major/minor |
| `detected_key` | Header `K:` token (`C#`, `Am`, …) |

Tonic distance uses the nearest path (−6 to +6 semitones). C♯ major → D major is +1. C major → C minor keeps pitches and rewrites `K:` to the parallel minor. Use the transpose node if you also need a full octave.

## YuE2 ABC Audit

`SheetSage2 Audio to ABC` → **YuE2 ABC Audit** → `YuE2 Generate Music` (`abc`)

ComfyUI cannot grow a checkbox per problem: widget lists are fixed before a run, and adding toggles in JS shifts saved `widgets_values`. This node lists each problem on its own numbered line and applies only the numbers you type.

| Widget / output | Meaning |
|---|---|
| `abc` in | ABC to inspect |
| `abc` out | Unchanged until you put numbers in `fixes` |
| `report` | The same numbered list (wire **Preview as Text** if you want it off-node) |
| `fixes` | `1,3` or `1-3` or `all`. Empty = list only. `-2` uses the later section as the template |

Queue once with `fixes` empty, read the list on the node, then set `fixes` and queue again.

Positive `2` rewrites chorus 2 from chorus 1. Negative `-2` means chorus 2 is the good one: copy it onto every other chorus.

It looks for:

- Vocal notes below C3 (bass/tenor flip). Fix: raise `V: Vocal` one octave.
- Later verses/choruses that do not match the first (extra `M:1/4`, different bar count, different contour). Fix: rewrite that section from section 1.

Instrumental interludes are left alone.

## YuE2 Style Tags

**YuE2 Style Tags** → `YuE2 Generate ABC` / `YuE2 Generate Music` (`style`)

YuE2 has no closed tag list. This node builds one comma-separated style line from skippable menus:

| Widget | Meaning |
|---|---|
| `language` | Sung language |
| `genre` | Genre / subgenre (only the subgenre is written) |
| `vocal` | Lead vocal character |
| `mood` | Mood or energy |
| `percussion` / `extra_percussion` | Drum kit or other percussion |
| `instrument_1` / `instrument_2` / `instrument_3` | Band instruments |
| `tempo` | Optional. Empty skips. `88` becomes `88 BPM`; or type `slow`, `upbeat`, `mid tempo`, `relaxed`, `unhurried`, `fast` |

Every menu defaults to **(skip)**. Skipped sections are omitted. Wire `style` into the YuE2 generate nodes.

## License

MIT. See [LICENSE](LICENSE).

Code written by Grok 4.6.
