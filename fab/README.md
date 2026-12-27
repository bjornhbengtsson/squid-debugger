# Fabrication files, Squid Debugger V1

Generated in Altium Designer 26.10.1 on Dec 27 2026 from `hardware/DebugBoard.PcbDoc` (last run: Dec 27 2026 15:09, after the via holes went to 0.30 mm, changelog 90)
(File > Fabrication Outputs > Gerber Files and NC Drill Files; millimetres, 4:4, relative origin).

Upload `SquidDebugger_V1_gerbers.zip` to JLCPCB. It holds the files below; `DebugBoard.DRR` (drill report) is not in the zip.

| File | Layer |
| --- | --- |
| `DebugBoard.GTL` | Top copper |
| `DebugBoard.GP1` | Inner layer 1, GND plane. POSITIVE: converted from Altium's negative file by `tools/plane_positive.py` |
| `DebugBoard.GP2` | Inner layer 2, GND plane, positive (same) |
| `DebugBoard.GBL` | Bottom copper |
| `DebugBoard.GTS`, `.GBS` | Solder mask, top and bottom |
| `DebugBoard.GTP`, `.GBP` | Paste, top and bottom (stencil): openings = pad size |
| `DebugBoard.GTO`, `.GBO` | Silkscreen, top and bottom |
| `DebugBoard.GKO` | Board outline, 61 x 110 mm (Altium's board profile file `.GM`, renamed) |
| `DebugBoard.TXT` | NC drill, all holes plated |

Drill table: 0.30 mm x 284, 0.33 x 17, 0.40 x 100, 1.0 x 40, 1.02 x 2, 1.1 x 12, 3.2 x 4, 5.45 x 5 = 464 holes.

Checked on Dec 27 2026:
- all 464 drill hits match the holes in the board file in position and size;
- paste openings: 237 top + 196 bottom = one per SMD pad;
- pictures of every layer were looked at: both copper layers, both planes, mask openings on all five jacks on both
  sides, outline closed.

Dec 27 2026: uploaded to the JLCPCB quote page, which reported "Detected 4 layer board of 110x61mm". In its Gerber viewer
(layers Inner1 / Inner2 alone) the two planes showed INVERTED: black with only the clearances drawn. Altium plots planes
negative and marks that only in a comment, which the viewer ignores. The plane files were therefore made positive
(a filled board outline, then Altium's drawing as clear polarity) and the zip rebuilt. A render of both files shows solid
copper with clearances at the pins and at the board edge.

After any new Gerber run from Altium: copy the files here, then `python tools/plane_positive.py` (it rewrites `.GP1` / `.GP2`
and rebuilds the zip). Check in JLCPCB's viewer that Inner1 and Inner2 are filled, before ordering.

Dec 27 2026, new zip uploaded by Bjorn: Inner1 and Inner2 both show as filled planes with round clearances; top, bottom,
silkscreen and outline look right; all five jack pads are open in the mask on the top side.

Order settings are in [`design/V1_ORDERING.md`](../design/V1_ORDERING.md). Regenerate these files after any board change.
