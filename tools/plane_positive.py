"""Turn Altium's NEGATIVE plane Gerbers (.GP1/.GP2) into POSITIVE files.

Why: Altium plots internal planes negative (drawn shapes = clearances) and marks
that only in a comment (G04 #@! TF.FilePolarity,Negative). JLCPCB's Gerber viewer
ignores the comment and shows the clearances as copper (seen Dec 27 2026).

How: the positive file = one dark region filling the board outline, then
%LPC*% (clear polarity), then the original drawing unchanged. Every shape the
negative file drew is now cut out of solid copper, which is what it meant.

Usage:  python tools/plane_positive.py [--check]
        reads fab/DebugBoard.GP1/.GP2 as copied from Altium, rewrites them in
        place and rebuilds fab/SquidDebugger_V1_gerbers.zip. Idempotent.
        --check only reports the polarity of the files.
"""
import math
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAB = os.path.join(ROOT, 'fab')
PLANES = ['DebugBoard.GP1', 'DebugBoard.GP2']
ZIP = 'SquidDebugger_V1_gerbers.zip'
NEG = 'G04 #@! TF.FilePolarity,Negative*'
POS = 'G04 #@! TF.FilePolarity,Positive*'
MARK = 'G04 plane_positive.py: board fill, then original drawing as clear*'

# Board outline in Gerber coordinates (mm, origin = Board_Origin): 61 x 110 mm, corner radius 5 mm.
X0, X1, Y0, Y1, R = -30.5, 30.5, -79.9987, 30.0013, 5.0


def outline_points(step_deg=5):
    pts = []
    corners = [(X1 - R, Y1 - R, 90, 0), (X1 - R, Y0 + R, 0, -90),
               (X0 + R, Y0 + R, -90, -180), (X0 + R, Y1 - R, 180, 90)]
    for cx, cy, a0, a1 in corners:
        n = int(abs(a1 - a0) / step_deg)
        for k in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * k / n)
            pts.append((cx + R * math.cos(a), cy + R * math.sin(a)))
    pts.append(pts[0])
    return pts


def fmt(v):
    return str(int(round(v * 1e4)))


def region():
    pts = outline_points()
    out = [MARK, '%LPD*%', 'G36*', 'X%sY%sD02*' % (fmt(pts[0][0]), fmt(pts[0][1]))]
    out += ['X%sY%sD01*' % (fmt(x), fmt(y)) for x, y in pts[1:]]
    out += ['G37*', '%LPC*%']
    return out


def outline_matches():
    """The outline file must have the extents assumed above."""
    import re
    t = open(os.path.join(FAB, 'DebugBoard.GKO')).read()
    xs = [int(m) / 1e4 for m in re.findall(r'X(-?\d+)', t)]
    ys = [int(m) / 1e4 for m in re.findall(r'Y(-?\d+)', t)]
    return (abs(min(xs) - X0) < 1e-3 and abs(max(xs) - X1) < 1e-3
            and abs(min(ys) - Y0) < 1e-3 and abs(max(ys) - Y1) < 1e-3)


def convert(name):
    path = os.path.join(FAB, name)
    lines = open(path).read().split('\n')
    if MARK in lines:
        return 'already positive'
    if NEG not in lines:
        raise SystemExit('%s: no negative-polarity mark; not an Altium plane file?' % name)
    if any(l.startswith('%LP') for l in lines) or '%FSLAX44Y44*%' not in lines or '%MOMM*%' not in lines:
        raise SystemExit('%s: unexpected format (LP command present, or not mm 4:4)' % name)
    lines[lines.index(NEG)] = POS
    at = lines.index('G75*') + 1
    lines[at:at] = region()
    open(path, 'w', newline='').write('\r\n'.join(lines))  # Altium writes CRLF
    return 'converted'


def rebuild_zip():
    z = os.path.join(FAB, ZIP)
    names = sorted(n for n in os.listdir(FAB) if n.startswith('DebugBoard.') and not n.endswith('.DRR'))
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as f:
        for n in names:
            f.write(os.path.join(FAB, n), n)
    return names


def main():
    if '--check' in sys.argv:
        for n in PLANES:
            t = open(os.path.join(FAB, n)).read()
            print(n, 'positive' if MARK in t else 'NEGATIVE (as Altium wrote it)')
        return
    if not outline_matches():
        raise SystemExit('board outline differs from the one in this script: update X0..R first')
    for n in PLANES:
        print(n, convert(n))
    print('zip:', len(rebuild_zip()), 'files')


if __name__ == '__main__':
    main()
