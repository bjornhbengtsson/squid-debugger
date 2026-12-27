"""Fill the title block of the six schematic sheets IN PLACE (no regeneration: hand edits stay).

Sets sheet-level parameters (the title block labels are =Name special strings), appends the ones the
sheets do not have, and replaces the server-only =ItemRevision labels by plain text.
Run again after any gen_sheet1.py / gen_sheet2.py run. Idempotent.

    python tools/titleblock.py          # write
    python tools/titleblock.py --dry    # show what would change
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from schgen import load, write_cfb, stream_from, uid

HW = os.path.join(os.path.dirname(__file__), '..', 'hardware')
DATE = '12/27/26'
SHEETS = {  # file: title  (the title font is large: keep it short)
    'DebugBoard.SchDoc': 'Pico, CAN, debug port',
    'DebugBoardMuxes.SchDoc': 'Inputs, 5V RF, 12V mux',
    'DebugBoardPowerControl.SchDoc': 'Power control',
    'DebugBoard3V3Mux.SchDoc': '3.3 V mux',
    'DebugBoard5VMux.SchDoc': '5 V mux',
    'DebugBoardLimiters.SchDoc': 'Input limiters',
}
COMMON = {  # parameter name: value. Widths are tight: see the box sizes in the template.
    'Project': 'Squid Debugger',
    # the four address lines sit right-aligned under the template logo: about 3 characters show
    'Address1': 'ASU', 'Address2': '-', 'Address3': '-', 'Address4': '-',
    'Organization': 'Sun Devil Satellite Laboratory', 'CompanyName': 'Sun Devil Satellite Laboratory',
    'Engineer': 'Bjorn Bengtsson', 'ENG_APP_DATE': DATE,
    'DrawnBy': 'B. Bengtsson + A. Jaber', 'DSN_APP_DATE': DATE,
    'CheckedBy': '-', 'CHK_APP_DATE': '-',
    'Author': 'Bjorn Bengtsson, Alex Jaber',
    'Revision': 'V1', 'DocumentNumber': 'SQD-DBG-V1-SCH',
    'DOC_NO_SCH_DWG': 'SQD-DBG-V1-SCH', 'DOC_NO_BOM': 'V1_BOM.csv', 'DOC_NO_FAB_DWG': 'fab/',
    'DOC_NO_ASSY_DWG': 'N/A', 'PCB_DWG_NO': 'DebugBoard', 'CAGE_CODE': 'N/A', 'SCH_SCALE': 'NTS',
}
LABELS = {'=ItemRevision': 'V1', '=Address2': ' ', '=Address3': ' ', '=Address4': ' ',
          # version-control / server fields: a long git hash that overran its box (removed on Bjorn's word)
          '=VersionControl_ProjFolderRevNumber': ' ', '=VersionControl_RevNumber': ' ', '=Item': ' '}          # label text -> plain text (Altium 365 release data, never filled here)
SMALL = {'=Project': ('Arial Narrow', '9'), '=DrawnBy': ('Arial Narrow', '6')}   # label -> font that fits its box


def font_id(sheet, name, size):
    n = int(sheet.get('FONTIDCOUNT'))
    for i in range(1, n + 1):
        if sheet.get(f'FONTNAME{i}') == name and sheet.get(f'SIZE{i}') == size \
                and not sheet.get(f'ROTATION{i}') and not sheet.get(f'BOLD{i}') and not sheet.get(f'ITALIC{i}'):
            return i
    n += 1                                   # not in the sheet's font table yet: add it
    sheet.set('FontIdCount', n); sheet.set(f'Size{n}', size, after=f'FONTNAME{n-1}'); sheet.set(f'FontName{n}', name, after=f'SIZE{n}')
    return n


def patch(path, title, dry=False):
    fs, recs = load(path)
    want = dict(COMMON, Title=title)
    changes = []
    params = {r.get('NAME'): r for r in recs if r.get('RECORD') == '41' and r.get('OWNERINDEX') is None}
    proto = params['Title']
    for name, val in want.items():
        r = params.get(name)
        if r is None:
            r = proto.copy(); r.set('Name', name); r.set('Text', val); r.set('IndexInSheet', -1); r.set('UniqueID', uid())
            recs.append(r); changes.append(f'+ {name} = {val}')
        elif r.get('TEXT') != val:
            changes.append(f'  {name}: {r.get("TEXT")} -> {val}'); r.set('Text', val)
    sheet = next(r for r in recs if r.get('RECORD') == '31')
    for r in recs:
        if r.get('RECORD') != '4': continue
        t = r.get('TEXT')
        if t in LABELS:
            changes.append(f'  label {t} -> {LABELS[t]}'); r.set('Text', LABELS[t])
        if t in SMALL:
            f = font_id(sheet, *SMALL[t])
            if f and r.get('FONTID') != str(f):
                changes.append(f'  label {t} font {r.get("FONTID")} -> {f}'); r.set('FontID', f)
    if changes and not dry:
        write_cfb(path, {'FileHeader': stream_from(recs), 'Storage': fs['Storage'], 'Additional': fs['Additional']})
    return changes


if __name__ == '__main__':
    dry = '--dry' in sys.argv
    for f, title in SHEETS.items():
        ch = patch(os.path.join(HW, f), title, dry)
        print(f'{f}: {len(ch)} change(s)' + (' (dry run)' if dry else ''))
        for c in ch: print('   ', c)
