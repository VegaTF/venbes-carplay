"""Image generators for the redesigned UI (glass panels, round dock buttons, hero tiles, dots).

Everything is drawn 4x larger and reduced, so edges are smooth. Colours and sizes come from theme.py.
"""
import os
from PIL import Image, ImageDraw, ImageFont

import svgicons
import theme

SS = 4


def font(bold, size):
    return ImageFont.truetype('C:/Windows/Fonts/' + ('msyhbd.ttc' if bold else 'msyh.ttc'), size)


def rounded_mask(w, h, r):
    m = Image.new('L', (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], r * SS, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def ring_mask(w, h, r, width):
    outer = Image.new('L', (w * SS, h * SS), 0)
    d = ImageDraw.Draw(outer)
    d.rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], r * SS, fill=255)
    d.rounded_rectangle([width * SS, width * SS, (w - width) * SS - 1, (h - width) * SS - 1], max(0, (r - width)) * SS, fill=0)
    return outer.resize((w, h), Image.LANCZOS)


def vertical_gradient(w, h, top, bottom):
    img = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(4)))
    return img


def diagonal_gradient(w, h, stops):
    """Gradient along the top-left to bottom-right diagonal; stops = [(t, (r,g,b,a)), ...]."""
    img = Image.new('RGBA', (w, h))
    px = img.load()
    span = w + h
    for y in range(h):
        for x in range(w):
            t = (x + y) / span
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    k = (t - t0) / (t1 - t0)
                    px[x, y] = tuple(round(c0[i] + (c1[i] - c0[i]) * k) for i in range(4))
                    break
    return img


def with_mask(img, mask):
    out = Image.new('RGBA', img.size, (0, 0, 0, 0))
    alpha = img.split()[3]
    from PIL import ImageChops
    out.paste(img, (0, 0))
    out.putalpha(ImageChops.multiply(alpha, mask))
    return out


def glass(w, h, r, fill_top, fill_bottom, line=theme.LINE_ALPHA, edge=theme.EDGE_ALPHA, tint=(255, 255, 255)):
    base = vertical_gradient(w, h, tint + (fill_top,), tint + (fill_bottom,))
    img = with_mask(base, rounded_mask(w, h, r))
    hairline = Image.new('RGBA', (w, h), tint + (line,))
    img.alpha_composite(with_mask(hairline, ring_mask(w, h, r, 1)))
    top = Image.new('RGBA', (w, h), (255, 255, 255, 0))
    td = ImageDraw.Draw(top)
    td.line([(r, 1), (w - r, 1)], fill=(255, 255, 255, edge), width=1)
    img.alpha_composite(top)
    return img


def paste_center(img, icon, cx, cy):
    img.alpha_composite(icon, (round(cx - icon.width / 2), round(cy - icon.height / 2)))


def transparent(w, h):
    return Image.new('RGBA', (w, h), (0, 0, 0, 0))


def nav_button(icon, pressed):
    """Glass pill 52x44 centred in a 64x56 touch image."""
    img = transparent(theme.NAV_W, theme.BAR_H)
    pill = glass(52, 44, 14, 40 if pressed else 18, 28 if pressed else 10)
    if pressed:
        pill.alpha_composite(Image.new('RGBA', (52, 44), theme.ACCENT + (70,)))
    img.alpha_composite(pill, ((theme.NAV_W - 52) // 2, (theme.BAR_H - 44) // 2))
    paste_center(img, svgicons.draw_icon(icon, 28), theme.NAV_W / 2, theme.BAR_H / 2)
    return img


def dock_button(icon, pressed, active=False):
    img = transparent(64, 64)
    if active:
        disc = Image.new('RGBA', (64, 64), theme.ACCENT_2 + (255,))
    else:
        disc = glass(64, 64, 32, 28 if pressed else 10, 18 if pressed else 4, line=36 if pressed else 26)
    img.alpha_composite(with_mask(disc, rounded_mask(64, 64, 32)))
    paste_center(img, svgicons.draw_icon(icon, 30), 32, 32)
    return img


def title_text(img, text, x, y, size):
    d = ImageDraw.Draw(img)
    d.text((x, y), text, font=font(True, size), fill=theme.TEXT + (255,))


def hero(pressed, icon='i-cpl', title='Apple CarPlay'):
    w, h = theme.HERO_W, theme.HERO_H
    lift = 14 if pressed else 0
    base = diagonal_gradient(w, h, [(0, tuple(min(255, c + lift) for c in theme.HERO_A) + (255,)), (.55, tuple(min(255, c + lift) for c in theme.HERO_B) + (255,)), (1, tuple(min(255, c + lift) for c in theme.HERO_C) + (255,))])
    img = with_mask(base, rounded_mask(w, h, theme.TILE_R))
    edge = Image.new('RGBA', (w, h), (255, 255, 255, 56))
    img.alpha_composite(with_mask(edge, ring_mask(w, h, theme.TILE_R, 1)))
    badge = with_mask(Image.new('RGBA', (112, 112), (255, 255, 255, 46)), rounded_mask(112, 112, 32))
    badge.alpha_composite(with_mask(Image.new('RGBA', (112, 112), (255, 255, 255, 72)), ring_mask(112, 112, 32, 1)))
    img.alpha_composite(badge, (32, 32))
    paste_center(img, svgicons.draw_icon(icon, 68, stroke=1.8), 32 + 56, 32 + 56)
    title_text(img, title, 32, 150, 46)
    return img


def side_tile(pressed, icon='i-aa', title='Android Auto'):
    w, h = theme.SIDE_W, theme.HERO_H
    img = glass(w, h, theme.TILE_R, 34 if pressed else 16, 22 if pressed else 7)
    badge = glass(112, 112, 32, 34, 20)
    img.alpha_composite(badge, (32, 32))
    paste_center(img, svgicons.draw_icon(icon, 68, stroke=1.8), 32 + 56, 32 + 56)
    title_text(img, title, 32, 166, 30)
    return img


def app_tile(icon, pressed):
    """140x124 touch image: 92x92 glass square at the top, the label is a separate text element."""
    img = transparent(theme.APP_W, theme.APP_H)
    sq = glass(92, 92, 26, 18 if pressed else 8, 12 if pressed else 4, line=30 if pressed else 26)
    if pressed:
        sq.alpha_composite(with_mask(Image.new('RGBA', (92, 92), theme.ACCENT + (60,)), rounded_mask(92, 92, 26)))
    img.alpha_composite(sq, ((theme.APP_W - 92) // 2, 0))
    paste_center(img, svgicons.draw_icon(icon, 46), theme.APP_W / 2, 46)
    return img


def dot(focus):
    img = transparent(36, 8)
    if focus:
        img.alpha_composite(with_mask(Image.new('RGBA', (26, 8), theme.ACCENT + (255,)), rounded_mask(26, 8, 4)), (5, 0))
    else:
        img.alpha_composite(with_mask(Image.new('RGBA', (8, 8), (255, 255, 255, 96)), rounded_mask(8, 8, 4)), (14, 0))
    return img


def status_ring(connected):
    img = transparent(24, 24)
    img.alpha_composite(with_mask(Image.new('RGBA', (24, 24), (255, 255, 255, 235 if connected else 150)), ring_mask(24, 24, 12, 3)))
    if connected:
        img.alpha_composite(with_mask(Image.new('RGBA', (24, 24), (255, 255, 255, 255)), rounded_mask(24, 24, 12)).crop((0, 0, 24, 24)).resize((12, 12), Image.LANCZOS), (6, 6))
    return img


def save(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)


def scrim(w, h, alpha=158, top=theme.BAR_H):
    """Dimming layer that leaves the header bar (the first `top` px) untouched."""
    img = transparent(w, h)
    img.paste(Image.new('RGBA', (w, h - top), (3, 5, 8, alpha)), (0, top))
    return img


def pull_background():
    """Whole-screen image: dimmed scrim with the opaque pull-down panel from the bar down to PULL_BOTTOM."""
    w, h = theme.SCREEN_W, theme.SCREEN_H
    img = scrim(w, h)
    top, bottom = theme.BAR_H, theme.PULL_BOTTOM
    panel = vertical_gradient(w, bottom - top, (15, 20, 28, 255), (15, 20, 28, 255))
    panel = with_mask(panel, rounded_mask(w, bottom - top + 40, 32).crop((0, 20, w, bottom - top + 20)))
    img.paste(panel, (0, top))
    line = Image.new('RGBA', (w, 1), (255, 255, 255, 40))
    img.alpha_composite(line, (40, bottom - 1))
    return img


def sheet(w, h):
    """Opaque dark glass panel (nothing may show through it)."""
    base = with_mask(vertical_gradient(w, h, (26, 33, 45, 255), (15, 20, 28, 255)), rounded_mask(w, h, 32))
    base.alpha_composite(with_mask(Image.new('RGBA', (w, h), (255, 255, 255, 40)), ring_mask(w, h, 32, 1)))
    ImageDraw.Draw(base).line([(32, 1), (w - 32, 1)], fill=(255, 255, 255, 56), width=1)
    return base


def slider_track(w):
    img = transparent(w, 14)
    img.alpha_composite(with_mask(Image.new('RGBA', (w, 14), (255, 255, 255, 46)), rounded_mask(w, 14, 7)))
    return img


def slider_fill(w):
    img = transparent(w, 40)
    img.alpha_composite(with_mask(Image.new('RGBA', (w, 14), theme.ACCENT + (255,)), rounded_mask(w, 14, 7)), (0, 13))
    return img


def slider_knob():
    img = transparent(40, 40)
    shadow = with_mask(Image.new('RGBA', (34, 34), (0, 0, 0, 110)), rounded_mask(34, 34, 17))
    img.alpha_composite(shadow, (3, 5))
    img.alpha_composite(with_mask(Image.new('RGBA', (34, 34), (255, 255, 255, 255)), rounded_mask(34, 34, 17)), (3, 2))
    return img


def icon_only(icon, size, pressed=False):
    return svgicons.draw_icon(icon, size, color=theme.TEXT + (255 if not pressed else 150,))


def dialog_button(w, h):
    img = glass(w, h, 20, 34, 20, line=50)
    return img
