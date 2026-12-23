"""Word shaping, paragraph breaking, table cells and archive redactions."""
from itertools import groupby
import re
from dataclasses import dataclass
from functools import lru_cache

import uharfbuzz as hb
from typeset import cell as emit, flow, tex
from examples import compact
from pagination import column_shift, species_x


@dataclass
class Char:
    text: str
    font: str
    gid: int
    x: float
    end: float
    size: float
    y: float


@dataclass
class Word:
    text: str
    tex: str
    width: float


def label(chars):
    return ''.join(c.text for c in chars)


def rows(page, names):
    lines = {}
    obstacles = []
    for span in page.get_texttrace():
        font = span['font']
        if font not in names:
            if not font.startswith(('CM', 'ShasvinOrbit')):
                raise ValueError(f'Unclassified font {font}')
            obstacles.extend(c[3] for c in span['chars'])
            continue
        if span['dir'] != (1, 0) or span['type'] or any(span['color']):
            raise ValueError('Expected horizontal black text')
        for code, gid, (x, y), box in span['chars']:
            line = lines.setdefault(round(y, 1), [])
            if gid < 0:
                line[-1].text += chr(code)
            else:
                line.append(Char(chr(code), font, gid, x, box[2], span['size'], y))
    for path in page.get_drawings():
        obstacles.append(path['rect'])
    return [sorted(line, key=lambda c: c.x) for _, line in sorted(lines.items())], obstacles


def gap(a, b):
    return b.x-a.end


def split(chars, threshold):
    start = 0
    for i, (a, b) in enumerate(zip(chars, chars[1:]), 1):
        if gap(a, b) > threshold*a.size:
            yield chars[start:i]
            start = i
    yield chars[start:]


@lru_cache(maxsize=4096)
def shape(font, text):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf)
    result = []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        if not info.codepoint or pos.x_offset or pos.y_offset:
            raise ValueError(f'Unsupported shaping in {text}')
        result.append((info.codepoint, pos.x_advance/font.face.upem))
    return result


def word(chars, names, script):
    cursor = 0
    for (font, size), run in groupby(chars, lambda c: (c.font, c.size)):
        part = list(run)
        if font.startswith('Charis'):
            cursor += max(c.end for c in part)-part[0].x
            continue
        for letters, segment in groupby(part, lambda c: bool(re.fullmatch("[a-zA-Z’']+", c.text))):
            if letters:
                cursor += size*.88*sum(w for _,w in shape(script,label(segment)))
            else:
                cursor += .88*sum(c.end-c.x for c in segment)
    return Word(label(chars), tex(chars), cursor)


# Only join confirmed discretionary English line breaks. Retain the hyphen
# in compound words and identifiers (e.g. off-world, V-shaped and AR-29G).
JOINS = set("""bureau normative substantially phonology conducted standards distribution
pronunciation pronounced something preceding preverbal characterized specialized
determiners concepts balancing fundamentally organization husbandry questioned
permanent remains insuliformis sufficiently carapace making carapaces topography
anything aggregation different dependent generations calendars distinguish""".split())


def paragraph_words(lines):
    pieces = []
    for line in lines:
        current = list(split(line, .13))
        if pieces and pieces[-1][-1].text == '-':
            combined = label(pieces[-1][:-1]+current[0]).lower().strip('.,;:()')
            if combined in JOINS:
                pieces[-1].pop()
            pieces[-1].extend(current.pop(0))
        pieces.extend(current)
    return pieces


def paragraph(words, lines, space, shift=0):
    """Minimize bad spacing over all word breaks within a block's vertical budget."""
    widths = [540-line[0].x for line in lines]
    options = []
    for factor in (1, .98, .96, .94, .92, .9, .88, .85, .8):
        states = {0: (0, [])}
        for idx, width in enumerate(widths):
            best = {}
            for start, (cost, path) in states.items():
                used = 0
                for end in range(start, len(words)):
                    used += words[end].width
                    n = end-start
                    slack = width/factor-used
                    if slack < n*space*.63:
                        break
                    done = end+1 == len(words)
                    if done:
                        penalty = max(0, .22-(used+n*space)/width)*8
                    else:
                        ratio = slack/max(1,n)/space
                        penalty = (ratio-1)**2 + max(0, ratio-1.6)**2*4
                    total = cost+penalty
                    if end+1 not in best or total < best[end+1][0]:
                        best[end+1] = total, path+[end+1]
            if len(words) in best:
                score, breaks = best[len(words)]
                options.append((score + (len(lines)-len(breaks))*.65, breaks))
            states = best
        if options:
            _, breaks = min(options)
            start = 0
            # Close up a shorter paragraph before the next prose block.
            for idx, (line, end) in enumerate(zip(lines, breaks)):
                x = line[0].x
                yield emit(words[start:end], x, line[0].y-shift, 540-x, space,
                           justify=end<len(words), factor=factor)
                start = end
            return
    raise ValueError(f'Paragraph cannot fit near {lines[0][0].y}')


def layout(page, names, script, lines, obstacles):
    for line in lines:
        for c in line:
            if page.parent.grammar and page.number == 15 and 388 < c.y < 426:
                c.y -= 71
            if page.parent.grammar and page.number == 14 and 418 < c.y < 562:
                if c.y < 430:
                    # Do not destroy the source word boundaries in the header.
                    continue
                dx = column_shift(c.x)
                c.x += dx
                c.end += dx
            if getattr(page.parent, 'species_table', False) and page.number == 4:
                if 360 < c.y < 380:
                    dx = species_x(c.x)-c.x
                    c.x += dx
                    c.end += dx
                if c.y < 100:
                    c.y += 5
                elif c.y < 190:
                    c.y += 7
                elif c.y < 440:
                    c.y += 8
                elif c.y < 510:
                    c.y += 6
    # Bold section numbers in English use the regular numeral face in Shasvin.
    if 'LMRoman12-Regular' in names:
        for line in lines:
            for c in line:
                if c.text in page.parent.regular and 'Bold' in c.font:
                    c.font = 'LMRoman12-Regular'
                    c.gid = page.parent.regular[c.text]
    toc = any(label(line) == 'Contents' for line in lines)

    def words(chars):
        return [word(part, names, script) for part in split(chars, .13)]

    def occupied(line):
        y = line[0].y
        return [(l, r) for l, t, r, b in obstacles if t < y+1 and b > y-8]

    def prose(line):
        a = line[0]
        return (not toc and 71.9 <= a.x <= 91 and 11.8 < a.size < 12.1
                and a.font.startswith('LM') and 'Bold' not in a.font
                and not occupied(line) and not a.text.startswith(('(', '•'))
                and all(gap(c, d) < 14 for c, d in zip(line, line[1:]))
                and all(10.7 < c.size < 12.1 for c in line))

    shift = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        a = line[0]
        i += 1
        y = a.y
        space = .469*.88*a.size
        blocks = occupied(line)
        # Keep the header cells independent even when their new positions
        # are closer together than the original Latin Modern labels.
        if page.parent.grammar and page.number == 14 and 418 < y < 430:
            for lo, hi, x, width in [(100,190,150,55), (190,300,208,87),
                                     (300,405,304,94), (405,510,411,51)]:
                cell = [c for c in line if lo <= c.x < hi]
                yield emit(words(cell), x, y, width, space)
            continue
        if getattr(page.parent, 'species_table', False) and page.number == 4 and 350 < y < 365:
            for lo, hi, x, width in [(140,260,167,87), (260,360,265.6,80), (360,450,351,94)]:
                cell = [c for c in line if lo <= c.x < hi]
                yield emit(words(cell), x, y, width, space)
            continue
        if page.parent.grammar:
            joined = compact(lines, i-1, words, emit)
            if joined:
                i, parts = joined
                yield from parts
                continue
        if page.number == 0:
            # Keep a balanced subtitle break. Rewrap a long first line at the margin.
            if 200 < y < 320:
                y += 3
            if 320 < y < 500:
                y += 10 if page.parent.grammar else 4
                if page.parent.grammar and a.y > 380:
                    y += 5
            if 24 < a.size < 26 and i < len(lines) and abs(lines[i][0].size-a.size)<.1:
                second = lines[i]
                all_words = words(line)+words(second)
                first = words(line)
                k = len(first)
                if sum(w.width+space for w in first)-space > 360:
                    k = len(all_words)-1
                while k > 1 and sum(w.width+space for w in all_words[:k])-space > 468:
                    k -= 1
                if page.parent.grammar:
                    y += 6
                yield emit(all_words[:k], 72, y, 468, space, 'right')
                yield emit(all_words[k:], 72, second[0].y+(8 if page.parent.grammar else 5), 468, space, 'right')
                i += 1
            else:
                yield emit(words(line), 72, y, 468, space, 'right')
            continue

        if toc and len(line)>3 and line[-1].end > 538 and not blocks:
            # The rightmost page number is anchored separately from the leader.
            n = len(line)-1
            while n and gap(line[n-1], line[n]) < 2:
                n -= 1
            k = n
            while k and line[k-1].text == '.':
                k -= 1
            if n and k:
                title = words(line[:k])
                # Align title starts by nesting level, independent of digit count.
                level = 0 if a.x < 80 else 1 if a.x < 100 else 2
                start = 72+(0, 1.5, 3.8)[level]*a.size*.88
                indent = (1.5, 2.3, 3.2)[level]*a.size*.88
                title[0].width = max(title[0].width, indent-space)
                yield emit(title, start, y, 510-start, space)
                yield emit(words(line[n:]), 519, y, 21, space, 'right')
                if n>k:
                    x = min(510, start+sum(w.width+space for w in title))
                    dot = word([line[k]], names, script)
                    pitch = .739*a.size
                    count = max(1, int((527-x)/pitch))
                    yield emit([dot]*count, 527-count*pitch, y, count*pitch,
                               pitch-dot.width)
                continue

        # Lists and figure captions use hanging indents and tighter leading.
        bullet = a.text == '•' and a.x < 100 and not blocks and not toc
        caption = label(line).startswith('Figure') and a.x < 75 and not blocks
        if bullet or caption:
            group = [line]
            while i < len(lines):
                follow = lines[i]
                prev = group[-1]
                if (occupied(follow) or prev[-1].end < 535 or
                        abs(follow[0].x-(102 if bullet else 72)) > 1 or
                        not 13.9 < follow[0].y-prev[0].y < 18.8):
                    break
                group.append(follow)
                i += 1
            text = [word(part, names, script) for part in paragraph_words(group)]
            yield from paragraph(text, group, space)
            continue

        if prose(line):
            group = [line]
            while i < len(lines):
                follow = lines[i]
                prev = group[-1]
                if (not prose(follow) or abs(follow[0].x-72) > .3
                        or not 14.8 < follow[0].y-prev[0].y < 18.8
                        or prev[-1].end < 535 or label(follow).startswith('[')):
                    break
                group.append(follow)
                i += 1
            text = [word(part, names, script) for part in paragraph_words(group)]
            parts = list(paragraph(text, group, space, shift))
            yield from flow(text, group, shift, parts)
            if i < len(lines) and prose(lines[i]) and 15 < lines[i][0].y-group[-1][0].y < 19:
                shift += group[-1][0].y-group[len(parts)-1][0].y
            else:
                shift = 0
            continue

        if (a.x < 73 and a.size > 11.8 and not blocks and
                re.match(r'^\d+(?:\.\d+)*[A-Za-z]', label(line))):
            chunks = words(line)
            if len(chunks) > 1 and 'Bold' in line[-1].font:
                chunks[0].width += a.size*.47
                yield emit(chunks, 72, y, 468, space)
                continue

        if not blocks and abs(a.x+line[-1].end-612)<1 and all(
                gap(c, d)<12 for c, d in zip(line, line[1:])):
            yield emit(words(line), 72, y, 468, space, 'center')
            continue

        # Cells keep their original column origins. Share the gap on either side.
        # A math operator may occupy a gap narrower than an ordinary column.
        cells = []
        start = 0
        for j, (prev, curr) in enumerate(zip(line, line[1:]), 1):
            if (gap(prev, curr) > .68*prev.size or
                    any(prev.end-.15 <= l and r <= curr.x+.15 for l, r in blocks)):
                cells.append(line[start:j])
                start = j
        cells.append(line[start:])
        for index, cell in enumerate(cells):
            first, last = cell[0], cell[-1]
            l, r = first.x, last.end
            low = (cells[index-1][-1].end+l)/2+1 if index else 72
            high = (cells[index+1][0].x+r)/2-1 if index+1<len(cells) else 540
            for left, right in blocks:
                if right <= l+.1:
                    low = max(low, right+1)
                if left >= r-.1:
                    high = min(high, left-1)
            low, high = min(low, l), max(high, r)
            items = words(cell)
            spacing = .469*.88*first.size
            width = sum(w.width for w in items)+spacing*(len(items)-1)
            before_symbol = any(0 <= left-r < 3 for left, _ in blocks)
            if before_symbol and l < 100 and width > (r-l)*.65:
                yield emit(items, l, y, r-l, spacing, justify=True)
            elif r>538 and l>170 and index == len(cells)-1:
                yield emit(items, low, y, 540-low, spacing, 'right')
            else:
                x = max(low, min(l, high-width))
                if len(cell)<=3 and l>100 and r<530:
                    x = max(low, min((l+r-width)/2, high-width))
                yield emit(items, x, y, high-x, spacing)


def adjust_bars(stream):
    """Inset short TeX fills around their center. Keep illustration boxes intact."""
    def resize(match):
        w, h = map(float, match.groups())
        if h <= 3:
            return match[0]
        if h > 34:
            return match[0]
        if h < 14:
            dx, dy = 0, h*.06
        elif w > 150:
            dx, dy = 0, 1
            w *= .76
        else:
            dx = 0 if 35 < w < 100 and h < 21 else w*.06
            dy = 1 if w > 35 and h < 21 else min(4.5, (h-13)/2)
        return f'{dx:.3f} {dy:.3f} {w-2*dx:.3f} {h-2*dy:.3f} re f'.encode()
    return re.sub(rb'(?m)^0 0 ([\d.]+) ([\d.]+) re f$', resize, stream)


def page_rows(doc):
    """Plan breaks before rewriting any streams so both sides see original text."""
    pages = []
    for page in doc:
        names = {font.split('+')[-1]: key for _, _, _, font, key, enc in page.get_fonts()
                 if enc == 'Identity-H' and font.split('+')[-1].startswith(('LM','Charis'))}
        lines, obstacles = rows(page, names)
        pages.append((names, lines, obstacles, sum(map(len, lines))))

    # Short continuations at a page edge. Match the English words before moving
    # their glyph records, including style and punctuation. Never inject text.
    changes = []
    def move(src, dst, phrase, index=0, insert=None):
        if max(src,dst) > len(pages):
            return False
        source = pages[src-1][1]
        target = pages[dst-1][1]
        if len(source) < abs(index) or len(target)<2:
            return False
        line = source[index]
        if not label(line).startswith(phrase):
            return False
        chars = line[:len(phrase)]
        del line[:len(phrase)]
        if line:
            translate(line, 72, line[0].y)
        else:
            source.pop(index)
        if insert is None:
            dest = target[-2]
            translate(chars, dest[-1].end+4, dest[0].y)
            dest.extend(chars)
        else:
            pos, y = insert
            translate(chars,72,y)
            target.insert(pos,chars)
        changes.append((src,dst,phrase))
        return True

    if doc.title_key == 'Shasvin_Reference_Grammar':
        move(8,7,'remains')
        move(24,23,'oneisdropped')
    elif doc.title_key == 'Tanayu_Monograph':
        move(8,7,'marineecosystems.')
        move(14,13,'careful')
        if len(pages)>=10 and label(pages[8][1][-2]) == 'ratessubstantially.':
            # Leave "rates" on the preceding line and carry the final word.
            lines = pages[8][1]
            last = lines[-2]
            translate(last[:5],lines[-3][-1].end+4,lines[-3][0].y)
            lines[-3].extend(last[:5])
            del last[:5]
            move(9,10,'substantially.',-2,(3,252))
            for line in pages[9][1][4:]:
                if 255 < line[0].y < 500:
                    for c in line:
                        c.y += 22-(c.y-259)*.09
    elif doc.title_key == 'Kupina_Hala_Reference_Grammar' and len(pages)>=5:
        lines = pages[3][1]
        if label(lines[-2]) == 'toyâpeentities.' and label(lines[-3]).endswith('orefer'):
            for line in pages[4][1][:-1]:
                for c in line:
                    c.y += 17.33
            tail = lines[-3][-6:]
            del lines[-3][-6:]
            translate(tail,72,lines[-2][0].y)
            translate(lines[-2],tail[-1].end+4,tail[0].y)
            lines[-2][:0] = tail
            move(4,5,'orefertoyâpeentities.',-2,(0,84))
    return pages, changes


def translate(chars, x, y):
    dx = x-chars[0].x
    for c in chars:
        c.x += dx
        c.end += dx
        c.y = y
