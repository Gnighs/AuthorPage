"""Reconstruct the archive as LuaLaTeX, validate, and optionally install."""
import sys
sys.dont_write_bytecode = True
import argparse
import tempfile, shutil, subprocess
from typeset import HEADER
import re
from pathlib import Path

import pymupdf as pdf
import uharfbuzz as hb

from layout import layout, adjust_bars, page_rows
from pagination import compose

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / 'assets/fonts/shasvin_script_for_english.ttf'
FACE = hb.Face(FONT.read_bytes())
SCRIPT = hb.Font(FACE)
# LuaTeX uses Identity-H glyph IDs for Latin Modern, literal strings for some math.
OPS = re.compile(rb'/([\w]+) [\d.]+ Tf|\[([<>A-Fa-f0-9.\s+-]+)\]TJ')


def strip_latin(page, fonts, count):
    selected = None

    def replace(match):
        nonlocal selected, count
        if match[1]:
            selected = match[1].decode()
        elif selected in fonts:
            count -= sum(len(chunk) // 4 for chunk in re.findall(rb'<(.*?)>', match[2], re.S))
            return b'[]TJ'
        return match[0]

    stream = OPS.sub(replace, page.read_contents())
    if count:
        raise ValueError(f'Unsupported text operators ({count} unmatched glyphs)')
    return stream


def reconstruct(source,work,index):
    doc=pdf.open(source)
    doc.grammar=compose(doc,source)
    planned,_=page_rows(doc)
    doc.regular={chr(c):gid for p in doc for s in p.get_texttrace()
                 if s['font']=='LMRoman12-Regular' for c,gid,_,_ in s['chars']
                 if chr(c) in '0123456789.'}
    pages=[]
    for page in doc:
        if page.rect != pdf.Rect(0,0,612,792) or page.rotation:
            raise ValueError('Expected portrait US Letter')
        names,lines,obstacles,count=planned[page.number]
        body='\n'.join(layout(page,names,SCRIPT,lines,obstacles))
        stream=adjust_bars(strip_latin(page,names.values(),count))
        page.set_contents(page.get_contents()[0])
        doc.update_stream(page.get_contents()[0],stream)
        pages.append(r'\noindent\begin{picture}(612,792)'+ '\n'+
                     rf'\put(0,0){{\includegraphics[page={page.number+1},width=612bp]{{base{index}.pdf}}}}'+
                     '\n'+body+'\n'+r'\end{picture}')
    doc.save(work/f'base{index}.pdf',garbage=4,deflate=True)
    return pages


def build(work, sources, fonts):
    shutil.copy(FONT,work)
    for style in ('Regular','Bold'):
        shutil.copy(fonts/f'CharisSIL-{style}.ttf',work)
    pages=[]
    bounds=[]
    for i,source in enumerate(sources):
        start=len(pages)
        pages.extend(reconstruct(source,work,i))
        bounds.append((start,len(pages)-1))
    (work/'archive.tex').write_text(HEADER+'\n\\clearpage\n'.join(pages)+'\n\\end{document}\n')
    result=subprocess.run(['lualatex','-no-shell-escape','-halt-on-error','-interaction=nonstopmode','archive.tex'],
                          cwd=work,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    log=result.stdout.decode(errors='replace')
    if result.returncode:
        raise RuntimeError(log[-1200:])
    issues=[l for l in log.splitlines() if 'Missing character' in l or 'Overfull' in l]
    print('warnings',len(issues),issues[:8])
    combined=pdf.open(work/'archive.pdf')
    if len(combined)!=len(pages):
        raise ValueError(f'Expected {len(pages)} pages, got {len(combined)}')
    for i,(start,end) in enumerate(bounds):
        out=pdf.open()
        out.insert_pdf(combined,from_page=start,to_page=end)
        out.save(work/f'{i}.pdf',garbage=4,deflate=True)
    return issues


def run(fonts,install=False):
    from check import check
    sources=sorted(p for p in (ROOT/'documents').rglob('*.pdf')
                   if not p.stem.endswith('_shasvin'))
    if not sources:
        raise ValueError('No English documents found')
    with tempfile.TemporaryDirectory(prefix='oasl9-tex-') as directory:
        work=Path(directory)
        issues=build(work,sources,fonts)
        if issues:
            raise ValueError('Resolve LuaLaTeX warnings before installation')
        for i,source in enumerate(sources):
            check(source,work/f'{i}.pdf')
        if install:
            for i,source in enumerate(sources):
                target=source.with_name(source.stem+'_shasvin.pdf')
                with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as sibling:
                    pending=Path(sibling.name)
                try:
                    shutil.copyfile(work/f'{i}.pdf',pending)
                    pending.chmod(0o644)
                    pending.replace(target)
                finally:
                    pending.unlink(missing_ok=True)
                print(target)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--charis',type=Path,default=Path('/usr/share/fonts/truetype/charis'))
    parser.add_argument('--install',action='store_true',help='Replace siblings after validation')
    opts=parser.parse_args()
    run(opts.charis,opts.install)
