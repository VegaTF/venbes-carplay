"""Draw the 24-grid line icons of scripts/ui/icons.svg with Pillow (no extra dependencies).

Only the SVG subset the icon set uses is supported: path (M L H V A h v l a z), circle and rect (with rx).
Icons are drawn as 2-unit round-capped strokes on a supersampled canvas, then reduced for smooth edges.
"""
import math
import os
import re
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
NS = '{http://www.w3.org/2000/svg}'
SUPER = 8
_symbols = None


def symbols():
    global _symbols
    if _symbols is None:
        root = ET.parse(os.path.join(HERE, 'icons.svg')).getroot()
        _symbols = {s.get('id'): list(s) for s in root.iter(NS + 'symbol')}
    return _symbols


def arc_points(x1, y1, rx, ry, large, sweep, x2, y2):
    """SVG endpoint arc (circular only, which is all the icons use) to a polyline."""
    if rx == 0:
        return [(x2, y2)]
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    lam = (dx * dx + dy * dy) / (rx * rx)
    if lam > 1:
        rx *= math.sqrt(lam)
    sq = max(0.0, (rx * rx * rx * rx - rx * rx * (dx * dx + dy * dy)) / (rx * rx * (dx * dx + dy * dy))) if (dx or dy) else 0
    coef = (-1 if large == sweep else 1) * math.sqrt(sq)
    cxp, cyp = coef * dy, -coef * dx
    cx, cy = cxp + (x1 + x2) / 2, cyp + (y1 + y2) / 2
    a1 = math.atan2(y1 - cy, x1 - cx)
    a2 = math.atan2(y2 - cy, x2 - cx)
    delta = a2 - a1
    if sweep and delta < 0:
        delta += 2 * math.pi
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    steps = max(8, int(abs(delta) * rx * 2))
    return [(cx + rx * math.cos(a1 + delta * i / steps), cy + rx * math.sin(a1 + delta * i / steps)) for i in range(1, steps + 1)]


def path_polylines(d):
    pos_i = 0
    number = re.compile(r'\s*,?\s*(-?(?:\d+\.?\d*|\.\d+))')
    flag = re.compile(r'\s*,?\s*([01])')

    def num():
        nonlocal pos_i
        m = number.match(d, pos_i)
        pos_i = m.end()
        return float(m.group(1))

    def bit():
        nonlocal pos_i
        m = flag.match(d, pos_i)
        pos_i = m.end()
        return int(m.group(1))

    lines, cur, pos, start, cmd = [], [], (0.0, 0.0), (0.0, 0.0), ''
    while True:
        m = re.compile(r'\s*,?\s*').match(d, pos_i)
        pos_i = m.end()
        if pos_i >= len(d):
            break
        if d[pos_i].isalpha():
            cmd = d[pos_i]
            pos_i += 1
            if cmd in 'zZ':
                if cur:
                    cur.append(start)
                    lines.append(cur)
                cur, pos = [], start
                continue
        if cmd in 'Mm':
            x, y = num(), num()
            pos = (x, y) if cmd == 'M' else (pos[0] + x, pos[1] + y)
            if cur:
                lines.append(cur)
            cur, start = [pos], pos
            cmd = 'L' if cmd == 'M' else 'l'
        elif cmd in 'Ll':
            x, y = num(), num()
            pos = (x, y) if cmd == 'L' else (pos[0] + x, pos[1] + y)
            cur.append(pos)
        elif cmd in 'Hh':
            x = num()
            pos = (x if cmd == 'H' else pos[0] + x, pos[1])
            cur.append(pos)
        elif cmd in 'Vv':
            y = num()
            pos = (pos[0], y if cmd == 'V' else pos[1] + y)
            cur.append(pos)
        elif cmd in 'Aa':
            rx, ry, _rot = num(), num(), num()
            large, sweep = bit(), bit()
            x, y = num(), num()
            end = (x, y) if cmd == 'A' else (pos[0] + x, pos[1] + y)
            cur.extend(arc_points(pos[0], pos[1], rx, ry, large, sweep, end[0], end[1]))
            pos = end
        else:
            raise ValueError('unsupported path command ' + cmd)
    if cur:
        lines.append(cur)
    return lines


def draw_icon(name, size, color=(255, 255, 255, 255), stroke=2.0):
    """Return an RGBA image of the icon at size x size px."""
    big = size * SUPER
    k = big / 24
    mask = Image.new('L', (big, big), 0)
    draw = ImageDraw.Draw(mask)
    width = max(1, round(stroke * k))

    def stroke_line(points):
        pts = [(x * k, y * k) for x, y in points]
        draw.line(pts, fill=255, width=width, joint='curve')
        for x, y in (pts[0], pts[-1]):
            draw.ellipse([x - width / 2, y - width / 2, x + width / 2, y + width / 2], fill=255)

    for el in symbols()[name]:
        tag = el.tag.replace(NS, '')
        if tag == 'path':
            for line in path_polylines(el.get('d')):
                stroke_line(line)
        elif tag == 'circle':
            cx, cy, r = float(el.get('cx')), float(el.get('cy')), float(el.get('r'))
            stroke_line([(cx + r * math.cos(t * math.pi / 32), cy + r * math.sin(t * math.pi / 32)) for t in range(65)])
        elif tag == 'rect':
            x, y, w, h = (float(el.get(a)) for a in 'x y width height'.split())
            r = min(float(el.get('rx', 0)), w / 2, h / 2)
            pts = [(x + r, y), (x + w - r, y)]
            pts += arc_points(x + w - r, y, r, r, 0, 1, x + w, y + r) if r else [(x + w, y)]
            pts += [(x + w, y + h - r)] + (arc_points(x + w, y + h - r, r, r, 0, 1, x + w - r, y + h) if r else [(x + w, y + h)])
            pts += [(x + r, y + h)] + (arc_points(x + r, y + h, r, r, 0, 1, x, y + h - r) if r else [(x, y + h)])
            pts += [(x, y + r)] + (arc_points(x, y + r, r, r, 0, 1, x + r, y) if r else [(x, y)])
            stroke_line(pts + [pts[0]])
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new('RGBA', (size, size), color[:3] + (0,))
    out.putalpha(mask.point(lambda v: v * color[3] // 255))
    return out
