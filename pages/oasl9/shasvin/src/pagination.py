"""Recompose the grammar's examples, floating table and adjoining prose.

These breaks are an editorial layout profile, in PDF points from the top.
The numbers refer to the English PDF, including its cover. We only apply
them when the corresponding headings/examples still occupy those bands.
"""
import re

# (input PDF page, top, bottom, destination page, vertical translation).
# Ranges can be translated with slightly tighter leading via a 6th field.
BANDS = [
    (14, 0, 735, 14, 0),
    (15, 0, 240, 14, 495),
    (15, 240, 586, 15, -182),
    (16, 0, 253, 15, 350),
    (15, 586, 680, 15, 24),
    (15, 680, 735, 16, -615),
    (16, 253, 735, 16, -136),
    (18, 0, 230, 18, -22, .946),
    (18, 230, 735, 18, -55),
    (19, 0, 135, 18, 598),
    (19, 135, 735, 19, -65),
    (21, 0, 735, 21, 0),
    (22, 0, 242, 21, 506, .92),
    (22, 242, 735, 22, -180, .955),
    (23, 0, 310, 22, 425),
    (23, 310, 735, 23, -249),
    (24, 0, 362, 23, 374, .982),
    (24, 362, 735, 24, -285, .93),
    (25, 0, 470, 24, 311, .89),
    (25, 470, 735, 25, -374),
]
ANCHORS = {
    15: [(110, '(11)'), (266, '4.2'), (595, '[1]'), (699, 'These suffixes')],
    16: [(238, 'Table 11'), (272, '4.3')],
    19: [(150, '(24)')],
    22: [(110, '(31)'), (264, '5.3.3')],
    23: [(84, '5.3.4'), (333, '5.4')],
    24: [(84, '5.4.2'), (370, 'one is dropped')],
    25: [(84, 'Perfective'), (483, '(43)')],
}
MATRIX = re.compile(rb'1 0 0 1 ([-.\d]+) ([-.\d]+) (Tm|cm)')


def parts(page):
    """Read the TeX subset used on these pages. Never discard unknown paint."""
    font = None
    lines = iter(page.read_contents().splitlines())
    for line in lines:
        if line.startswith(b'/F') and line.endswith(b' Tf'):
            font = line
        elif line == b'q':
            block = [line]
            for item in lines:
                block.append(item)
                if item == b'Q':
                    break
            yield b'\n'.join(block)
        elif line.endswith(b'TJ') and MATRIX.match(line) and font:
            yield b'BT\n'+font+b'\n'+line+b'\nET'
        elif line not in (b'BT', b'ET', b'0 g 0 G', b''):
            raise ValueError(f'Unrecognized grammar page operator {line[:50]}')


def compose(doc, source):
    doc.title_key = source.stem
    # Only adjust the known cover rule. Leave different cover designs alone.
    page = doc[0]
    data = page.read_contents()
    for before, after in [(b'235.803 474.141', b'235.803 468.20'),
                          (b'235.803 457.926', b'235.803 454.95'),
                          (b'95.401 463.977', b'95.401 461.96')]:
        data = data.replace(before+b' cm\n0 0 ', after+b' cm\n0 0 ')
    doc.update_stream(page.get_contents()[0], data)
    if source.stem == 'Tanayu_Monograph':
        tanayu_table(doc)
    if source.stem != 'Shasvin_Reference_Grammar':
        return False
    if len(doc) != 25:
        raise ValueError('Review grammar break profile for new pagination')
    for num, anchors in ANCHORS.items():
        spans = [s for b in doc[num-1].get_text('dict')['blocks']
                 for line in b.get('lines', []) for s in line['spans']]
        for y, start in anchors:
            if not any(abs(s['origin'][1]-y) < 1 and start in s['text'] for s in spans):
                raise ValueError(f'Update grammar break profile near {num}: {start}')

    output = {band[3]: [] for band in BANDS}
    resources = {num: {} for num in output}
    for num in output:
        page = doc[num-1]
        fonts = {f[4]: f[0] for f in page.get_fonts()}
        for part in parts(page):
            match = MATRIX.search(part)
            y = 792-float(match[2])
            dest, new = num, y
            if y < 735:
                band, = [b for b in BANDS if b[0] == num and b[1] <= y < b[2]]
                _, top, _, dest, dy, *scale = band
                new = top + dy + (y-top)*(scale[0] if scale else 1)
                if not 68 <= new <= 723:
                    raise ValueError(f'Check page break {num} at {y}: {new}')
            for key, xref in fonts.items():
                if resources[dest].setdefault(key, xref) != xref:
                    raise ValueError('Incompatible font resources')
            item = part[:match.start(2)] + f'{792-new:.4f}'.encode() + part[match.end(2):]
            if num == 16 and dest == 15 and y < 230:
                # Narrow table 11. Move math with its own column. LuaTeX can
                # combine multiple columns in a TJ, so move prose in layout.py.
                new -= 12 - (y-72)*.045
                x = float(match[1])
                if match[3] == b'cm':
                    x = 150
                    item = item.replace(b'388.189 0 l', b'312 0 l')
                elif b'[(>' in part or b'[(1)' in part or b'[(2)' in part:
                    x += column_shift(x)
                item = MATRIX.sub(f'1 0 0 1 {x:.4f} {792-new:.4f} '.encode()+match[3], item)
            output[dest].append((new, item))

    for num, items in output.items():
        page = doc[num-1]
        res = int(doc.xref_get_key(page.xref, 'Resources')[1].split()[0])
        for key, xref in resources[num].items():
            doc.xref_set_key(res, 'Font/'+key, f'{xref} 0 R')
        doc.update_stream(page.get_contents()[0], b'\n'.join(
            item for _, item in sorted(items, key=lambda pair: pair[0])))
    # Both affected contents entries move one printed page earlier.
    page = doc[2]
    data = page.read_contents()
    digits = {chr(c): f"{g:04X}" for s in page.get_texttrace()
              for c, g, (x, y), _ in s["chars"] if x > 525}
    def encoded(n):
        return "".join(digits[c] for c in str(n)).encode()

    for baseline, old, new in [(614, 22, 21), (650.7, 23, 22)]:
        changed = False
        def change(m):
            if abs(792-float(m[1])-baseline) > .5:
                return m[0]
            nonlocal changed
            expected = encoded(old)
            if m[2] != expected:
                raise ValueError('Check contents font and page numbers')
            changed = True
            return m[0].replace(expected, encoded(new))
        data = re.sub(rb'1 0 0 1 529\.091 ([.\d]+) Tm \[<([0-9A-F]+)>\]TJ', change, data)
        if not changed:
            raise ValueError("Check contents row positions")
    doc.update_stream(page.get_contents()[0], data)
    return True


def column_shift(x):
    if x < 190:
        return 38
    if x < 303:
        return 8
    return -2


def tanayu_table(doc):
    """Fit the three-column species table and its two rows of archive fills."""
    if len(doc) < 5:
        return
    page = doc[4]
    data = page.read_contents()
    if b'322.981 0 l S' not in data or 'Common Name' not in page.get_text():
        return
    doc.species_table = True
    # TeX stores all rule origins separately from their line lengths.
    def place(match):
        x, y = float(match[1]), 792-float(match[2])
        if match[3] != b'cm':
            return match[0]
        if 336 < y < 420:
            if x < 147:
                x = 161
            else:
                x = species_x(x)
            y += 8
        elif 250 < y < 325:
            y += 9
        elif 108 < y < 181:
            y += 7
        return f'1 0 0 1 {x:.4f} {792-y:.4f} cm'.encode()
    data = MATRIX.sub(place, data).replace(b'322.981 0 l S', b'290 0 l S')
    # Preserve the column starts, with padding to the next cell and the rule.
    def fit(match):
        x = float(match[1])
        edge = 254 if x < 250 else 339 if x < 330 else 445
        w = min(edge-x, float(match[2]))
        return match[0].replace(match[2]+b' 20.423', f'{w:.3f} 20.423'.encode())
    data = re.sub(rb'1 0 0 1 ([\d.]+) [\d.]+ cm\n0 0 ([\d.]+) 20.423 re f', fit, data)
    doc.update_stream(page.get_contents()[0], data)


def species_x(x):
    return x + (16.5 if x < 260 else -2.6 if x < 360 else -12.8)
