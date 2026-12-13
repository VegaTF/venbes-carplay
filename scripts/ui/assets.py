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
    """Opaque pill 52x44 centred in a 64x56 touch image. Opaque because the bar also floats over the CarPlay
    video, where a translucent fill shows up washed out."""
    img = transparent(theme.NAV_W, theme.BAR_H)
    fill = theme.ACCENT_2 if pressed else theme.SURFACE
    pill = with_mask(Image.new('RGBA', (52, 44), fill + (255,)), rounded_mask(52, 44, 14))
    pill.alpha_composite(with_mask(Image.new('RGBA', (52, 44), (255, 255, 255, 46)), ring_mask(52, 44, 14, 1)))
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
    """APP_W x APP_H touch image: a glass square centred at the top, the label is a separate text element."""
    img = transparent(theme.APP_W, theme.APP_H)
    side = theme.APP_H
    sq = glass(side, side, 34, 18 if pressed else 8, 12 if pressed else 4, line=30 if pressed else 26)
    if pressed:
        sq.alpha_composite(with_mask(Image.new('RGBA', (side, side), theme.ACCENT + (60,)), rounded_mask(side, side, 34)))
    img.alpha_composite(sq, ((theme.APP_W - side) // 2, 0))
    paste_center(img, svgicons.draw_icon(icon, 60), theme.APP_W / 2, side / 2)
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


def icon_only(icon, size, pressed=False, box=None):
    """Bare icon; with box, centred on a transparent canvas of that size so the image matches its widget."""
    glyph = svgicons.draw_icon(icon, size, color=theme.TEXT + (255 if not pressed else 150,))
    if not box:
        return glyph
    img = transparent(box, box)
    paste_center(img, glyph, box / 2, box / 2)
    return img


def dialog_button(w, h):
    img = glass(w, h, 20, 34, 20, line=50)
    return img


def wallpaper(w=1024, h=600):
    """Default wallpaper: near-black with a soft accent glow, dithered so the panel shows no banding."""
    import numpy as np
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    base = np.array(theme.WALL_TOP, np.float32) * (1 - y[..., None] / h) + np.array(theme.WALL_BOTTOM, np.float32) * (y[..., None] / h)
    glow = np.exp(-(((x - w * 0.78) / (w * 0.55)) ** 2 + ((y + h * 0.15) / (h * 0.75)) ** 2))[..., None]
    rgb = base + glow * np.array(theme.ACCENT, np.float32) * 0.22
    rgb += np.random.default_rng(7).uniform(-1.2, 1.2, rgb.shape)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), 'RGB')


def wallpaper_thumb(img, w=200, h=118):
    thumb = img.resize((w, h), Image.LANCZOS).convert('RGBA')
    out = with_mask(thumb, rounded_mask(w, h, 16))
    out.alpha_composite(with_mask(Image.new('RGBA', (w, h), (255, 255, 255, 60)), ring_mask(w, h, 16, 1)))
    return out


WALLPAPERS = (
    # (top colour, bottom colour, glow colour, glow strength, glow centre as fractions of the frame)
    ((11, 14, 20), (4, 5, 8), theme.ACCENT, 0.22, (0.78, -0.15)),
    ((8, 14, 30), (3, 5, 12), (30, 90, 200), 0.30, (0.20, 0.10)),
    ((6, 16, 20), (3, 6, 9), (20, 150, 160), 0.20, (0.85, 0.95)),
    ((6, 6, 8), (0, 0, 0), theme.ACCENT, 0.08, (0.50, -0.30)),
    ((18, 18, 20), (7, 7, 9), (255, 255, 255), 0.05, (0.50, 0.00)),
)


def wallpaper_variant(index, w=1024, h=600):
    import numpy as np
    top, bottom, glow_rgb, strength, (gx, gy) = WALLPAPERS[index]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (y / h)[..., None]
    rgb = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    glow = np.exp(-(((x - w * gx) / (w * 0.55)) ** 2 + ((y - h * gy) / (h * 0.75)) ** 2))[..., None]
    rgb += glow * np.array(glow_rgb, np.float32) * strength
    rgb += np.random.default_rng(7 + index).uniform(-1.2, 1.2, rgb.shape)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), 'RGB')


def boot_frame(logo, progress, w=800, h=480, bar=True):
    """Boot screen frame: wallpaper, centred logo and a loading bar filled to `progress` (0..1)."""
    img = wallpaper_variant(0, w, h).convert('RGBA')
    mark = logo.copy()
    mark.thumbnail((150, 150), Image.LANCZOS)
    img.alpha_composite(mark, ((w - mark.width) // 2, 200 - mark.height // 2))
    if not bar:
        return img.convert('RGB')
    bar_w, bar_h, bar_y = 220, 4, 320
    x0 = (w - bar_w) // 2
    img.alpha_composite(with_mask(Image.new('RGBA', (bar_w, bar_h), (255, 255, 255, 40)), rounded_mask(bar_w, bar_h, 2)), (x0, bar_y))
    fill = max(bar_h, int(bar_w * progress))
    img.alpha_composite(with_mask(Image.new('RGBA', (fill, bar_h), theme.ACCENT + (255,)), rounded_mask(fill, bar_h, 2)), (x0, bar_y))
    return img.convert('RGB')


def audio_tab(icon, active, w=200, h=78):
    """Tab of the audio output bar: icon on top, the layout puts the label in the lower 30 px."""
    img = transparent(w, h)
    if active:
        pill = with_mask(Image.new('RGBA', (w - 12, h - 8), theme.ACCENT_2 + (255,)), rounded_mask(w - 12, h - 8, 18))
    else:
        pill = glass(w - 12, h - 8, 18, 14, 6)
    img.alpha_composite(pill, (6, 4))
    paste_center(img, svgicons.draw_icon(icon, 26), w / 2, 25)
    return img


def source_picture(icon, w=800, h=480, cx=400, cy=200):
    """Full-page picture of an audio output: one large glass disc with the source icon."""
    img = transparent(w, h)
    d = 168
    disc = glass(d, d, d // 2, 22, 10, line=40)
    img.alpha_composite(disc, (cx - d // 2, cy - d // 2))
    paste_center(img, svgicons.draw_icon(icon, 84, stroke=1.6), cx, cy)
    return img


def action_tile(icon, side, pressed=False, active=False):
    """Square glass button with a centred icon; accent fill when pressed or when it shows an active state."""
    img = glass(side, side, side // 4, 30 if pressed else 16, 18 if pressed else 7, line=40)
    if pressed or active:
        img.alpha_composite(with_mask(Image.new('RGBA', (side, side), theme.ACCENT_2 + (255,)), rounded_mask(side, side, side // 4)))
    paste_center(img, svgicons.draw_icon(icon, side * 2 // 5), side / 2, side / 2)
    return img


def phone_tile(icon, w, h):
    """Tall glass card for a phone-link mode: icon in a glass badge, the label is a separate text element."""
    img = glass(w, h, 24, 18, 6)
    badge = glass(64, 64, 20, 30, 16)
    img.alpha_composite(badge, ((w - 64) // 2, (h - 64) // 2))
    paste_center(img, svgicons.draw_icon(icon, 36), w / 2, h / 2)
    return img


def bar_track(w, h, bar=8):
    """Slider track drawn inside a taller widget box: a thin rounded bar centred vertically."""
    img = transparent(w, h)
    img.alpha_composite(with_mask(Image.new('RGBA', (w, bar), (255, 255, 255, 56)), rounded_mask(w, bar, bar // 2)), (0, (h - bar) // 2))
    return img


def knob(side):
    img = transparent(side, side)
    img.alpha_composite(with_mask(Image.new('RGBA', (side, side), (255, 255, 255, 255)), rounded_mask(side, side, side // 2)))
    return img
