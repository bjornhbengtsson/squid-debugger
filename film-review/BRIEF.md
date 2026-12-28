# Squid Debugger design review

- **Story:** What the board does: power in, the SquidSat boards it serves, then current through every protection, selection and control block.
- **Length:** 4 min 7 s. Shot lengths come from the word count (`scene/content.py`), so there is time to read.
- **Opens:** with the first 17.4 s of the assembly film (`../film`), then the camera carries on into the review.
- **Ends:** "Built to debug the full SquidSat bus."
- **Text:** every line, number and its source is in `scene/content.py`.
- **Storyboard:** Bjorn, Dec 27: "Good storyboard", with two changes, both made: the opening above and the last line.

## Notes

- Paths are the real copper, traced from the PcbDoc (`scene/trace_maps.py`). Light shows where nets run and in what order. It is not a circuit simulation. Copper on the far side of the board shows through, dimmer.
- Satellite boards: from a clone of `squidsat-showcase` beside this repo. None has the 12-pin port yet, so the film says "through an adapter cable". The battery board is left out: its netlist has neither SWD nor CAN.
- `docs/02` 2.9 still lists 100k / 100k for the 5 V eFuse enable divider. The BOM, `docs/03` and section 2.7 say 220k / 100k (3.84 V on, 3.52 V off). The film uses the latter.
- The D5 clamp figure (21.5 V) is at full rated pulse.
