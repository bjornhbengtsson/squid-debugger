"""Cue sheet for the sound: every cut, camera move and event on screen, with its time in the film.

  python cues.py > ../CUES.md
"""
import content
import film
import schematic

TITLE = {s["id"]: s["title"] for s in content.SHOTS}
EXTRA = {
    "logo": [(0, "Black, one strip of light walks across the logo")], "back": [(0, "Pull back, the back parts land in layers")],
    "name": [(0, "Light passes over 'Squid Debugger V1'")], "flip": [(0, "Camera goes around the edge of the board")],
    "front": [(0, "Front parts land, the Pico last")],
    "inputs": [(1.6, "Current leaves the four jacks")],
    "bus": [(1.25 + 0.7 * i, f"Cable {i + 1} lights up: {b[0]}") for i, b in enumerate(content.SHOTS[1]["boards"].values())],
    "port": [(0.9, "Current reaches the port")],
    "stack": [(0.2, "The four copper layers part"), *((4.0 + 1.4 * i, f"Layer {i + 1} lights up") for i in range(4))],
    "live": [(-0.2, "Layers close"), (1.6, "Board whole again, current runs, last line on screen"), (film.take.seconds - film.SPAN["live"][0] - 0.8, "Fade to black")],
}


def events(shot):
    if shot not in schematic.CIRCUITS:
        return EXTRA[shot]
    c = schematic.CIRCUITS[shot]()
    out = [(1.5, "Schematic starts drawing itself")]
    if shot == "mux":
        return out + [(c.START, "Current starts, bench supply selected"), (c.SAG[0], "Bench supply sags"), (c.to_usb, "Switches to USB (amber to blue)"),
                      (c.BACK[0], "Bench supply recovers to 4.60 V, stays on USB"), (c.FULL[0], "Bench supply rises again"), (c.to_bench, "Switches back to bench (blue to amber)")]
    c.draw(c.START + 1)
    first, *rest = c.notes
    out += [(c.START, f"Current starts. {first[1]}"), *rest]
    return out + ([(a, "Retry pulse") for a in c.TRY[1:]] if shot == "efuse" else [])


def clock(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


print(f"# Cue sheet\n\n{clock(film.take.seconds)} long, 24 fps, 1920 x 1080. The camera moves for about 0.7 s before and 0.95 s after each section starts.\n")
for shot, (a, z) in film.SPAN.items():
    print(f"## {clock(a)} to {clock(z)}  {TITLE.get(shot, 'Opening: ' + shot)}\n")
    for x, what in sorted(events(shot)):
        print(f"- {clock(a + x)}  {what}")
    print()
