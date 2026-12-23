"""Audit staged editions against English PDFs. Requires Poppler."""
import argparse
from collections import Counter
from itertools import groupby
from pathlib import Path
import re
import subprocess

import pymupdf as pdf

from convert import ROOT, SCRIPT
from layout import JOINS, page_rows, shape, split
from pagination import compose


def inventory(doc):
    text = subprocess.check_output(['pdftotext', '-raw', '-', '-'], input=doc.tobytes()).decode()
    return [Counter(''.join(page.split())) for page in text.split('\f')[:-1]]


def bars(page):
    return [p['rect'] for p in page.get_drawings()
            if p['fill'] == (0.,)*3 and p['rect'].height > 3]


def check_art(a,b,label):
    old,new=bars(a),bars(b)
    if len(a.get_drawings())!=len(b.get_drawings()) or len(old)!=len(new):
        raise ValueError(f'{label}: graphics changed')
    if not new:
        return 0
    # Hide the vector layer in memory to check the lettering underneath.
    data,count=re.subn(rb'/Im[0-9]+ Do', b'', b.read_contents())
    if count!=1:
        raise ValueError(f'{label}: unexpected background')
    b.parent.update_stream(b.get_contents()[0],data)
    for original,rect in zip(old,new):
        if rect.x0<71.8 or rect.x1>540.2 or not (original+(-.2,-.2,.2,.2)).contains(rect):
            raise ValueError(f'{label}: blackout outside allowed bounds')
        pix=b.get_pixmap(matrix=pdf.Matrix(2,2),clip=rect,colorspace=pdf.csGRAY)
        if min(pix.samples)<200:
            raise ValueError(f'{label}: lettering overlaps blackout {rect}')
    return len(new)


def check_emphasis(lines, page, label):
    """Match the shaped glyphs, including bold italics, against source styles."""
    expected = Counter()
    for line in lines:
        for part in split(line, .13):
            for font, run in groupby(part, key=lambda c: c.font):
                if 'Italic' not in font:
                    continue
                text = ''.join(c.text for c in run)
                for token in re.findall("[a-zA-Z’']+", text):
                    expected.update((gid, 'Bold' in font) for gid, _ in shape(SCRIPT, token))
    actual=Counter()
    mode=False
    for line in page.read_contents().splitlines():
        if line.endswith(b' Tr'):
            mode=line.startswith(b'2 ')
        if b'0.14 1 ' in line and b' Tm ' in line:
            for chunk in re.findall(rb'<([0-9A-F]+)>',line):
                actual.update((int(chunk[i:i+4],16),mode) for i in range(0,len(chunk),4))
    if actual != expected:
        raise ValueError(f'{label}: italic or bold-italic glyphs changed')
    return sum(actual.values())


def check_spacing(page, label):
    """Catch overlapping script rows, including repositioned example groups."""
    boxes=[]
    for span in page.get_texttrace():
        if 'Orbit' not in span['font'] or span['type']:
            continue
        scale=span['size']/SCRIPT.face.upem
        for _,gid,(x,y),_ in span['chars']:
            if gid<0:
                continue
            ext=SCRIPT.get_glyph_extents(gid)
            top=ext.y_bearing*scale
            bottom=top+ext.height*scale
            left=x+ext.x_bearing*scale
            boxes.append((bottom-y,top-y,left,left+ext.width*scale,-y))
    active = []
    for bottom, top, left, right, baseline in sorted(boxes):
        active = [b for b in active if b[0] > bottom]
        for upper, lo, hi, base in active:
            common = min(hi, right)-max(lo, left)
            if abs(base-baseline) > .1 and common*(min(top,upper)-bottom) > 1:
                raise ValueError(f'{label}: overlapping script rows at {left:.1f}, {-baseline:.1f}')
        active.append((top, left, right, baseline))


def check(source, staged):
    original, output = pdf.open(source), pdf.open(staged)
    initial = sum(inventory(original), Counter())
    if compose(original, source):
        # 22 -> 21 and 23 -> 22 in the contents.
        initial.subtract('3')
        initial.update('1')
    before, after = inventory(original), inventory(output)
    if sum(before, Counter()) != initial:
        raise ValueError(f'{source}: lost text while moving sections')
    if len(original) != len(output) or len(before) != len(after) or len(after) != len(output):
        raise ValueError(f'{source}: unexpected page count')
    planned, changes = page_rows(original)
    for src, dst, phrase in changes:
        before[src-1].subtract(phrase)
        before[dst-1].update(phrase)
    total = italics = 0
    for a, b in zip(original, output):
        label = f'{source.name} p{a.number+1}'
        check_spacing(b, label)
        italics += check_emphasis(planned[a.number][1], b, label)
        expected, actual = before[a.number], after[a.number]
        text = a.get_text()
        if 'Contents' in text:
            expected['.'] = actual['.']
        joins = sum((x+y).lower() in JOINS for x, y in re.findall(r'([A-Za-z]+)-\s+([A-Za-z]+)', text))
        if 0 <= expected['-']-actual['-'] <= joins:
            expected['-'] = actual['-']
        if expected != actual:
            raise ValueError(f'{label}: missing {expected-actual}, added {actual-expected}')
        if a.rect!=b.rect:
            raise ValueError(f'{label}: paper size changed')
        pix = b.get_pixmap(matrix=pdf.Matrix(2, 2), colorspace=pdf.csGRAY)
        pixels = pix.samples
        for x in (0, 1084):
            if any(pixels[i:i+140] != b'\xff'*140 for i in range(x, len(pixels), pix.stride)):
                raise ValueError(f'{label}: ink beyond margin tolerance')
        total += check_art(a,b,label)
    print(f'{source.name}: checked {len(output)} pages, {total} black fills, {italics} italic glyphs')


