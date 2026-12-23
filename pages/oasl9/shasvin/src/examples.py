"""Rejoin wrapped interlinear examples. Each column has a form, IPA and gloss."""
import re

# First example number -> baseline for the rejoined row in the grammar profile.
BASELINES = {11: 600, 14: 243, 17: 373, 19: 109, 31: 616, 33: 391, 40: 526}


def compact(lines, start, words, emit):
    """Recognize TeX continuations and fit complete columns inside each example."""
    first = lines[start]
    if first[0].text != '(':
        return
    anchors = []
    for i, c in enumerate(first):
        if c.text == '(':
            match = re.match(r'^\((\d+)\)', ''.join(t.text for t in first[i:i+5]))
            if match:
                anchors.append((c.x, int(match[1])))
    if not anchors or anchors[0][1] not in BASELINES:
        return
    baseline = BASELINES[anchors[0][1]]
    if abs(baseline-first[0].y) > 80:
        return
    end = start+3
    # Some examples finish on the fourth row while neighbors wrap once.
    if lines[end][0].text == '‘':
        end += 1
    if end+3 >= len(lines) or lines[end+3][0].text != '‘':
        return
    stop = end+4
    result = []
    for (left, number), right in zip(anchors, [x-7 for x, _ in anchors[1:]]+[540]):
        group = [[c for c in line if left <= c.x < right+1] for line in lines[start:stop]]
        num = group[0][:len(str(number))+2]
        group[0] = group[0][len(num):]
        if not group[0]:
            raise ValueError(f'Check example {number} label')
        columns = []
        for offset in (0, end-start):
            forms, ipa, gloss = group[offset:offset+3]
            if not forms:
                continue
            # The gloss baselines preserve column boundaries even for short forms.
            cuts = [0] + [i for i in range(1,len(gloss))
                          if gloss[i].x-gloss[i-1].end > 7]
            edges = [gloss[i].x-6 for i in cuts[1:]]
            for lo, hi in zip([left]+edges, edges+[right+1]):
                cells = [words([c for c in row if lo <= c.x < hi]) for row in (forms, ipa, gloss)]
                if not all(cells):
                    raise ValueError(f'Check example {number} column {lo}')
                size = max(sum(w.width for w in cell)+4.5*(len(cell)-1)+(4 if j else 0)
                           for j, cell in enumerate(cells))
                columns.append((cells, size))
        x = left+29
        result.append(emit(words(num),left,baseline,24,4))
        available = right-x
        total = sum(size for _, size in columns)
        gutter = min(9, max(3, (available-total)/max(1,len(columns)-1)))
        factor = min(1, (available-gutter*(len(columns)-1))/total)
        if factor < .79:
            raise ValueError(f'Insufficient room for example {number}')
        for cells, size in columns:
            for j, cell in enumerate(cells):
                indent = 4*factor if j else 0
                result.append(emit(cell,x+indent,baseline+j*17.85,size*factor-indent,4.5,
                                   factor=factor))
            x += size*factor+gutter
        translation = group[-1] or group[3]
        result.append(emit(words(translation),left+29,baseline+53.55,available,4.5))
    return stop, result
