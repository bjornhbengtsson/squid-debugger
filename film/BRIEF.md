# Squid Debugger Assembly

- **Story:** A bare board becomes a working debugger: the back is built, its name is read, the front is built, then current flows.
- **Length:** 27 s, one take, no cuts
- **Reference:** [Mahony Maiden Flight, full film](https://www.youtube.com/watch?v=AqYHhS2tfgw), the part before launch (0 to 44 s). Taken from it: logo macro opening, parts landing in layers, orange current in the real copper, black background.
- **Must show:** SDSL logo, assembly of both sides, push in on "Squid Debugger V1", slow current at the end, the mantis
- **Ending:** The board rolls over with current still moving, light rakes along the mantis, everything fades out.
- **Sound:** `sound/score.py`. D minor, the A-D-E call from the Mahony film, one sound per landing, harmony changes with each wave of current. Effects: SFX Kit by Wyzowl, CC0. This was the first version. The published film (30 s, Dec 28) has a later soundtrack that Bjorn supplied; `score.py` does not make it. Credits for that soundtrack: choir samples FluidR3 GM via midi-js-soundfonts (CC BY 3.0); instrument recordings VCSL and VSCO 2 CE (CC0).
- **Bjorn's notes, Dec 27:** no close-ups of parts; zoom in on the name; shorter; current only at the end, slower and more elegant.

## Source data

| What | File and revision | Checked against |
|---|---|---|
| Board, copper, parts, 3D bodies | `hardware/DebugBoard.PcbDoc`, Dec 27 2026 | Fab Gerbers: copper overlap 97.6 % top, 96.8 % bottom. All 157 electrical parts in the BOM are present (79 back, 78 front) |
| Silkscreen | `fab/DebugBoard.GTO`, `.GBO` | These are the order files |

## Text on screen

None added. The only words are the board's own silkscreen.

## Missing or guessed

- Solder mask colour: not in the ordering notes. Shown black to match the Mahony film; `--look green` is ready.
- U6 (MCP2515) is a plain block in the PcbDoc. A simple SOIC-18 with leads was built for the film (`scene/board_fixup.py`).
- Part colours are drained toward grey, as in the Mahony film.
- The light shows where copper runs. It is not a circuit simulation.
- No cable or target board is shown: there is no CAD for them here.
