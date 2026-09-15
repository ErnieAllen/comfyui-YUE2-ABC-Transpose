# comfyui-YUE2-ABC-Transpose

ComfyUI node that transposes YuE2 / SheetSage2 ABC. **Vocal** and **Ins** have separate semitone amounts. Works with both **melody** (notes only) and **full** (notes plus quoted chords).

![comfyui-YUE2-ABC-Transpose node](screenshot.png)

The screenshot drops instruments by 4 semitones (`ins_semitones = -4`) and vocals one octave below that (`vocal_semitones = -16`, which is −4 plus −12).

## Install

Clone into ComfyUI's custom nodes folder, then restart ComfyUI:

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/ErnieAllen/comfyui-YUE2-ABC-Transpose.git
```

Search for **comfyui-YUE2-ABC-Transpose**.

## Use

Wire it between transcription and generation:

`SheetSage2 Audio to ABC` → **comfyui-YUE2-ABC-Transpose** → `YuE2 Generate Music` (`abc`)

| Widget | Meaning |
|---|---|
| `abc` | ABC in (socket only) and ABC out |
| `vocal_semitones` | Shift `V: Vocal`. `+1` is C→C♯. `±12` is one octave. `0` leaves Vocal alone |
| `ins_semitones` | Same, for `V: Ins`, independent of Vocal |

Quoted chords move with the voice they sit on. The `K:` field is rewritten only when both amounts are the same and non-zero. If they differ, the original key stays and accidentals are written per voice.

## License

MIT. See [LICENSE](LICENSE).

Code written by Grok 4.6.
