"""Generate LuaLaTeX from styled English runs and reconstructed blocks."""
import re
from itertools import groupby

HEADER = r"""\documentclass[12pt,letterpaper]{article}
\usepackage[margin=0pt]{geometry}
\usepackage{fontspec,graphicx}
\newfontfamily\script{shasvin_script_for_english.ttf}[Renderer=HarfBuzz,Scale=.88,
 BoldFont=shasvin_script_for_english.ttf,BoldFeatures={FakeBold=2},
 ItalicFont=shasvin_script_for_english.ttf,ItalicFeatures={FakeSlant=.14},
 BoldItalicFont=shasvin_script_for_english.ttf,BoldItalicFeatures={FakeBold=2,FakeSlant=.14}]
\newfontfamily\ipa{CharisSIL-Regular.ttf}[BoldFont=CharisSIL-Bold.ttf]
\newfontfamily\romanface{lmroman12-regular.otf}[Scale=.88]
\pagestyle{empty}
\setlength{\unitlength}{1bp}
\parindent=0pt
\hyphenpenalty=10000
\emergencystretch=3em
\newcommand{\cellbox}[2]{\setbox0=\hbox{#2}\ifdim\wd0>#1bp\resizebox{#1bp}{!}{\box0}\else\box0\fi}
\newcommand{\flow}[6]{\setbox0=\vtop{\hsize=#1bp\baselineskip=#2bp
\lineskiplimit=-100pt\hangindent=#3bp\hangafter=-1\script\noindent #5\par\global\count255=\prevgraf}%
\ifnum\count255>#4 #6\else\box0\fi}
\begin{document}
"""

def escape(raw):
    return ''.join(r'\char%d{}'%ord(c) if c in r'\{}~^_%$&#' else c for c in raw)


def tex(chars):
    parts=[]
    for (font,size),run in groupby(chars,lambda c:(c.font,round(c.size,3))):
        raw=''.join(c.text for c in run)
        start=rf'{{\fontsize{{{size}bp}}{{{size}bp}}'
        bold=r'\bfseries' if 'Bold' in font else ''
        italic=r'\itshape' if 'Italic' in font else ''
        if font.startswith('Charis'):
            parts.append(start+r'\ipa'+bold+' '+escape(raw)+'}')
        else:
            for chunk in re.findall("[A-Za-z’']+|[^A-Za-z’']+",raw):
                face=r'\script'+bold+italic if re.match("[A-Za-z’']",chunk) else r'\romanface'
                parts.append(start+face+' '+escape(chunk)+'}')
    return ''.join(parts)


def cell(words,x,y,width,space,align='left',justify=False,factor=1):
    if width<=0:
        raise ValueError('Invalid cell width')
    natural=sum(w.width for w in words)
    if justify and len(words)>1:
        space=min(space*1.65,max(space*.62,(width-natural)/(len(words)-1)))
    content=(rf'\kern {space:.4f}bp ').join(w.tex for w in words)
    if factor<1:
        content=rf'\scalebox{{{factor:.5f}}}{{{content}}}'
    anchor={'left':'l','center':'c','right':'r'}[align]
    return (rf'\put({x:.4f},{792-y:.4f}){{\makebox[{width:.4f}bp][{anchor}]'
            rf'{{\cellbox{{{width:.4f}}}{{{content}}}}}}}')


def flow(words,lines,shift,fallback):
    if len(lines)<2:
        return fallback
    x=min(row[0].x for row in lines)
    y=lines[0][0].y-shift
    indent=lines[0][0].x-x
    leading=lines[1][0].y-lines[0][0].y
    if indent<0 or lines[1][0].x>x+.1:
        return fallback
    body=' '.join(w.tex for w in words)
    # TeX breaks the paragraph first. Use the measured row plan if it overflows.
    return [rf'\def\fittext{{\flow{{{540-x:.4f}}}{{{leading:.4f}}}{{{indent:.4f}}}{{{len(fallback)}}}{{{body}}}{{}}}}'
            rf'\setbox2=\hbox{{\fittext}}\ifdim\wd2>0pt\put({x:.4f},{792-y:.4f}){{\box2}}\else '
            + '\n'.join(fallback)+r'\fi'] + ['']*(len(fallback)-1)
