"""Rasterise chosen current paths through the real copper, chained across parts.

  python trace_maps.py ../../hardware/DebugBoard.PcbDoc boards     (writes <shot>_<layer>_<side>.png)

Each map holds distance travelled from the source, in mm: value = (mm + 1) * 100. 0 = not on the path.
A path is a set of nets. Light crosses from net to net wherever one part has a pad on both.
Also writes the four copper layers for the exploded view (inner planes from the fab Gerbers).
"""
import heapq
import math
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "film/tools/converters/altium"))
import pcb  # noqa: E402

RAILS = ("3V3", "5V", "5V_RF", "12V")
PSU, LIM, TGT = ([f"+{r}_{k}" for r in RAILS] for k in ("PSU", "LIM", "TGT"))
EN, G, DIS = ([f"{k}_{r}" for r in ("3V3", "5V", "5VRF", "12V")] for k in ("EN", "G", "DIS"))
OV = ["OV1_3V3", "OV1_5V", "OV1_5VRF", "OV1_12V", "OV2_3V3", "OV2_5V"]
SPI = ["CAN_SPI_SCK", "CAN_SPI_MOSI", "CAN_SPI_MISO", "CAN_SPI_CS", "CAN_INT", "CAN_RST"]
SWD = ["SWCLK", "SWDIO", "SWO", "MCU_RESET"]
UART = ["PICO_UART_TX", "PICO_UART_RX", "UART_TX", "UART_RX", "NetD2_A", "NetD3_A"]
JACKS = ["TP1", "TP2", "TP3", "TP4"]
SHOTS = {       # name: (nets, parts the light starts from)
    "inputs_a": (PSU, JACKS), "inputs_b": (["+VBUS", "+VBUS_PROT"], ["U1"]),
    "port_a": (TGT, ["U3", "U5", "U7", "U8"]), "port_b": (SWD + ["CAN_H", "CAN_L"], ["R2", "R4", "R8", "R9", "U2"]),
    "tvs_a": (["+5V_PSU"], ["TP1"]),
    "efuse_a": (["+5V_PSU", "+5V_LIM"], ["TP1"]), "efuse_b": (["EN_LIM_5V", "ILM_LIM_5V", "OVC_5V"], ["U15"]),
    "aux_a": (PSU + ["+VBUS", "VAUX", "+3V3_AUX"], JACKS + ["U1"]), "aux_b": (["XREF_2V5"], ["U10"]),
    "usb_a": (["+VBUS", "+VBUS_PROT", "NetC21_2", "+3V3_USB"], ["U1"]), "usb_b": (["NetD1_A", "NetD1_K"], ["D1"]),
    "mux_a": (["+5V_PSU", "+5V_LIM", "+5V_TGT"], ["TP1"]), "mux_b": (["+VBUS", "+VBUS_PROT"], ["U1"]),
    "muxnet_a": (["+5V_TGT"], ["U5"]),      # which part of mux_a lies after the switch
    # single nets of the paths above that switch on their own
    "efuselim_a": (["+5V_LIM"], ["U15"]), "auxusb_a": (["+VBUS"], ["U1"]), "aux12_a": (["+12V_PSU"], ["TP2"]),
    "auxoff_a": (["+3V3_PSU", "+5V_PSU", "+5V_RF_PSU"], JACKS), "auxvaux_a": (["VAUX"], ["D8"]),
    "usbbuck_a": (["NetC21_2", "+3V3_USB"], ["U13"]), "ledd1_a": (["NetD1_A", "NetD1_K"], ["D1"]),
    "en5_b": (["EN_5V", "G_5V"], ["U1"]), "dis5_b": (["DIS_5V", "OV1_5V", "OV2_5V"], ["D14"]),
    "enoff_b": ([n for n in EN + G if n not in ("EN_5V", "G_5V")], ["U1"]),
    "cantx_b": (["CAN_TX"], ["U6"]), "cans_b": (["CAN_S"], ["U1"]), "canback_b": (["CAN_RX", "CAN_H", "CAN_L", "CAN_SPI_MISO"], ["U2", "U6"]),
    "adc5_b": (["ADC_5V", "ST_5V", "PICO_ST_5V"], ["R52", "U5"]),
    "picoswd_b": (["PICO_SWCLK", "PICO_SWDIO", "SWCLK", "SWDIO"], ["U1"]), "picouart_b": (UART[:2], ["U1"]),
    "picospi_b": (SPI[:4], ["U1"]), "picopower_b": (["EN_3V3", "ADC_3V3"], ["U1"]),
    "ovp_a": (TGT, ["U3", "U5", "U7", "U8"]), "ovp_b": (OV, ["U3", "U5", "U7", "U8"]),
    "rail_a": (TGT, ["U3", "U5", "U7", "U8"]), "rail_b": (EN + G + DIS + OV, ["U1"]),
    "dip_a": (TGT, ["U3", "U5", "U7", "U8"]), "dip_b": (DIS + OV, ["SW1"]),
    "pico_b": (EN + SPI + ["PICO_SWCLK", "PICO_SWDIO", "PICO_SWO", "PICO_MCU_RESET", "CAN_S", "CAN_SHDN",
                           "ADC_3V3", "ADC_5V", "ADC_12V", "PICO_ST_3V3", "PICO_ST_5V"] + UART[:2] + SWD, ["U1"]),
    "adc_a": (["+3V3_TGT", "+5V_TGT", "+12V_TGT"], ["U3", "U5", "U8"]),
    "adc_b": (["ADC_3V3", "ADC_5V", "ADC_12V", "ST_3V3", "ST_5V", "PICO_ST_3V3", "PICO_ST_5V"], ["R50", "R52", "R54", "U3", "U5"]),
    "can_b": (SPI + ["CAN_TX", "CAN_RX", "CAN_H", "CAN_L", "CAN_S"], ["U1"]),
    "led_a": (["+VBUS", "NetD1_A", "NetD1_K"], ["U1"]), "led_b": (UART, ["U1"]),
    "live_a": (PSU + LIM + TGT, JACKS), "live_b": (SPI + SWD + ["PICO_SWCLK", "PICO_SWDIO", "PICO_SWO", "PICO_MCU_RESET",
                                                                   "CAN_TX", "CAN_RX", "CAN_H", "CAN_L"] + EN, ["U1"]),
}


def main(path, out, only=None, height=2048):
    q = pcb.Pcb(path)
    lo, hi = q.outline.min(0), q.outline.max(0)
    S = height / (hi - lo).max()
    W, H = (int(round(v)) for v in (hi - lo) * S)
    out = Path(out)
    out.mkdir(exist_ok=True)
    ident = {n: i for i, n in enumerate(q.nets)}
    ref = {i: c["SOURCEDESIGNATOR"] for i, c in enumerate(q.comps) if "SOURCEDESIGNATOR" in c}

    def px(x, y):
        return int((x - lo[0]) * S * 8), int((H - (y - lo[1]) * S) * 8)

    for shot, (nets, starts) in SHOTS.items():
        if only and shot != only:
            continue
        want = {ident[n] for n in nets}
        assert len(want) == len(nets), shot
        # graph: track ends per net, pads, and hops across parts
        graph, spots = defaultdict(list), defaultdict(set)
        key = lambda n, x, y: (n, round(x * 20), round(y * 20))  # noqa: E731

        def join(a, b, d):
            graph[a].append((b, d))
            graph[b].append((a, d))
        tracks = [t for t in q.tracks if t[1]["net"] in want]
        for t in tracks:
            a, b = key(t[1]["net"], t[2], t[3]), key(t[1]["net"], t[4], t[5])
            join(a, b, math.hypot(t[4] - t[2], t[5] - t[3]))
            spots[a[0]] |= {a, b}
        pads = [p for p in q.pads if p["net"] in want]
        by_part = defaultdict(list)
        for p in pads:
            k = key(p["net"], p["x"], p["y"])
            spots[p["net"]].add(k)
            by_part[p["comp"]].append(k)
        for ks in by_part.values():
            for i, a in enumerate(ks):
                for b in ks[i + 1:]:
                    if a[0] != b[0]:
                        join(a, b, math.hypot(a[1] - b[1], a[2] - b[2]) / 20)
        for ks in spots.values():               # pads, vias and pours: tie nearby points of one net together
            ks = sorted(ks)
            tree = cKDTree([k[1:] for k in ks])
            for i, j in tree.query_pairs(24):
                join(ks[i], ks[j], 1.4 * math.hypot(ks[i][1] - ks[j][1], ks[i][2] - ks[j][2]) / 20 + 0.05)
        far = {}
        heap = [(0.0, k) for p in pads if ref.get(p["comp"]) in starts for k in [key(p["net"], p["x"], p["y"])]]
        assert heap, shot
        while True:
            while heap:
                d, u = heapq.heappop(heap)
                if d >= far.get(u, 1e9):
                    continue
                far[u] = d
                for v, step in graph[u]:
                    if d + step < far.get(v, 1e9):
                        heapq.heappush(heap, (d + step, v))
            # an island joined only by a pour: enter it from the nearest reached point of the same net
            best = None
            for n, ks in spots.items():
                done, todo = [k for k in ks if k in far], [k for k in ks if k not in far]
                if done and todo:
                    d, i = cKDTree([k[1:] for k in done]).query([k[1:] for k in todo])
                    j = int(d.argmin())
                    if best is None or d[j] < best[0]:
                        best = d[j], far[done[i[j]]] + d[j] / 20, todo[j]
            if not best:
                break
            heap = [best[1:]]
        missed = {q.nets[k[0]] for ks in spots.values() for k in ks if k not in far}
        if missed:
            print("  not reached in", shot, missed)
        for side, layer in (("top", 1), ("bot", 32)):
            dist, area = np.zeros((H, W), np.float32), np.zeros((H, W), np.uint8)
            for t in tracks:
                if t[0] != layer:
                    continue
                a, b = far.get(key(t[1]["net"], t[2], t[3])), far.get(key(t[1]["net"], t[4], t[5]))
                if a is None or b is None:
                    continue
                n = max(1, int(math.hypot(t[4] - t[2], t[5] - t[3]) / 0.2))
                for k in range(n):
                    f, g = k / n, (k + 1) / n
                    cv2.line(dist, px(t[2] + (t[4] - t[2]) * f, t[3] + (t[5] - t[3]) * f),
                             px(t[2] + (t[4] - t[2]) * g, t[3] + (t[5] - t[3]) * g),
                             float(a + (b - a) * (f + g) / 2) + 1, max(1, round(t[6] * S)), cv2.LINE_8, 3)
            for r in q.regions:                 # pours and teardrops take the distance of the nearest track
                if r[0] == layer and r[1]["net"] in want and r[3].get("KIND", "0") == "0":
                    cv2.fillPoly(area, [np.array([px(*p) for p in poly], np.int32) for poly in r[2]], 255, cv2.LINE_8, 3)
            if dist.any():
                i = distance_transform_edt(dist == 0, return_distances=False, return_indices=True)
                full = dist[tuple(i)]
                dist = np.where((dist > 0) | (area > 0), full, 0)
            cv2.imwrite(str(out / f"{shot}_{side}.png"), np.clip(dist * 100, 0, 65535).astype(np.uint16))
        print(shot, f"{max(far.values()):.0f} mm")

    if only:
        return
    # the four copper layers, RGBA: copper in red, board outline minus holes in alpha
    import cairosvg
    from gerbonara import GerberFile
    fab = str(HERE.parents[1] / "fab/DebugBoard.")
    (x0, y0), (x1, y1) = GerberFile.open(fab + "GKO").bounding_box()
    cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, *(hi - lo) / 2
    body = np.zeros((H, W), np.uint8)
    cv2.fillPoly(body, [np.array([px(*p) for p in q.outline], np.int32)], 255, cv2.LINE_AA, 3)
    for p in q.pads:
        if p["hole"] > 0:
            cv2.circle(body, px(p["x"], p["y"]), int(p["hole"] / 2 * S * 8), 0, -1, cv2.LINE_AA, 3)
    for n, ext in enumerate(("GTL", "GP1", "GP2", "GBL"), 1):
        svg = str(GerberFile.open(fab + ext).to_svg(force_bounds=((cx - w, cy - h), (cx + w, cy + h)), fg="white", bg="black"))
        cu = cv2.imdecode(np.frombuffer(cairosvg.svg2png(bytestring=svg.encode(), output_width=W, output_height=H,
                                                         background_color="black"), np.uint8), 0)
        cv2.imwrite(str(out / f"L{n}.png"), cv2.merge([cu, cu, cu, body]))


main(*sys.argv[1:4])
