# Squid Debugger design review

- **Watch:** <https://youtu.be/y_n0sRXVQQA>
- **Story:** What the board does: power in, the SquidSat boards it serves, then current through every protection, selection and control block.
- **Length:** 4 min 30 s. Shot lengths come from the word count, or from the circuit's own story where there is a schematic (`scene/content.py`), so there is time to read.
- **Opens:** with the first 17.4 s of the assembly film (`../film`), then the camera carries on into the review.
- **Ends:** on the finished board, "Built to debug the full SquidSat bus."
- **Text:** every line, number and its source is in `scene/content.py`.
- **Schematics:** twelve sections draw their circuit beside the board (`scene/schematic.py`). The board's copper changes at the same moment. Parts, nets and values are from the board file, BOM and `docs/02`.
- **Code:** the firmware section shows lines taken straight from `code/pico_demo.c`. It compiles for the RP2040 with the Pico SDK and passes `code/test/run.sh` against simulated chips. Not yet run on the board.
- **Sound:** original score and sound design, in the film file. The firmware code is typed on a mechanical keyboard: Holy Panda switch recordings from [tplai/kbsim](https://github.com/tplai/kbsim) (MIT, Copyright (c) Thomas Lai). Instrument recordings: VCSL and VSCO 2 CE (CC0). `CUES.md` lists every event with its time.
- **Storyboard:** Bjorn, Dec 27: "Good storyboard", with two changes, both made: the opening above and the last line.

## Notes

- Colours: amber is the bench supply, blue is USB and signals, white is a supply made on the board, red is a fault.
- Critique, Dec 28: three reviews (electronics, picture, clarity). Main changes: a hot-plug spike stays below D5's breakdown (docs/02 2.7), a USB short takes the 3.3 V buck down with it, the mux waits at 4.60 V inside its hysteresis band, undervoltage shown at the eFuse, Pico before rail control.
- Paths are the real copper, traced from the PcbDoc (`scene/trace_maps.py`). Light shows where nets run and in what order. It is not a circuit simulation. Load currents, spike shape and event timing are illustrative; thresholds are not. Copper on the far side of the board shows through, dimmer.
- Satellite boards: from a clone of `squidsat-showcase` beside this repo. None has the 12-pin port yet, so the film says "through an adapter cable". The battery board is left out: its netlist has neither SWD nor CAN.
- `docs/02` 2.9 still lists 100k / 100k for the 5 V eFuse enable divider. The BOM, `docs/03` and section 2.7 say 220k / 100k (3.84 V on, 3.52 V off). The film uses the latter.
- The D5 clamp figure (21.5 V) is at full rated pulse.
