"""Step 0 spike helper: rewrite route_session/state.json once a second (atomic: .tmp then rename).

Run from anywhere:  python tools/route/spike_state.py [seconds]
The Altium spike form (tools/altium/copilot_spike.pas) should show the heartbeat counting up.
Prints how often the rename had to be retried because the HUD had the file open (Windows).
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SESSION = ROOT / "route_session"


def write_atomic(path: Path, data: dict, retries: int = 20) -> int:
    """Write JSON next to `path`, then rename over it. Returns the number of retries used."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
    for n in range(retries):
        try:
            os.replace(tmp, path)
            return n
        except PermissionError:      # reader has the file open (Windows sharing violation)
            time.sleep(0.02)
    raise PermissionError(f"could not replace {path}: still open in another program")


def main() -> None:
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    SESSION.mkdir(exist_ok=True)
    retried = 0
    for beat in range(1, seconds + 1):
        state = {"mode": "assist", "progress": {"routed": beat % 370, "total": 369}, "heartbeat": beat}
        retried += write_atomic(SESSION / "state.json", state)
        print(f"\rheartbeat {beat}/{seconds}  rename retries so far: {retried}", end="", flush=True)
        time.sleep(1)
    print()


if __name__ == "__main__":
    main()
