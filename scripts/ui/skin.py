"""Rule-based restyle of the stock UI images: same size and shape, new dark-glass look.

Rules, per image (RGBA):
  * photos and artwork (opaque and colourful) are left alone;
  * glyphs (white, green call icons, red hang-up icons) are kept;
  * everything else is a surface: it becomes translucent white glass with a 1 px hairline of the same outline;
    names ending in sel/push/press/focus get an accent tint instead;
  * images that are only decorative orange/yellow glyphs (frequency digits) become white;
  * toggles (on/off) and sliders (sl_bg/sl_sel/sl_p) are redrawn.
Layout positions are not touched, so nothing bound to code moves.
"""
import os
import numpy as np
from PIL import Image, ImageFilter

import assets
import theme

ACTIVE_WORDS = ('sel', 'push', 'press', 'focus', 'active', 'down')
SKIP_FOLDERS = ('desktop', 'headbar', 'pullmenu')
# media screens draw their buttons as opaque dark tiles with a cyan glow: the photo test would keep them
BUTTON_FOLDERS = ('music', 'bt', 'explorer', 'videoin', 'movie', 'photo', 'audio')
ARTWORK = ('icon', 'album', 'artist', 'title')


def hsv(arr):
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    mx, mn = arr[..., :3].max(-1), arr[..., :3].min(-1)
    d = mx - mn + 1e-6
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-6), mx, mn


def is_active(stem):
    return any(word in stem for word in ACTIVE_WORDS)


def toggle(on):
    w, h = 88, 37
    img = assets.transparent(w, h)
    # opaque in both states: the engine may stack the on and off images, so neither may show through
    pill = Image.new('RGBA', (w, h), theme.ACCENT_2 + (255,) if on else (58, 63, 72, 255))
    img.alpha_composite(assets.with_mask(pill, assets.rounded_mask(w, h, h // 2)))
    knob = assets.with_mask(Image.new('RGBA', (31, 31), (255, 255, 255, 255)), assets.rounded_mask(31, 31, 15))
    img.alpha_composite(knob, (w - 34 if on else 3, 3))
    return img


def slider_part(kind, w, h):
    if kind == 'bg':
        img = assets.transparent(w, h)
        t = min(h, 8)
        img.alpha_composite(assets.with_mask(Image.new('RGBA', (w, t), (255, 255, 255, 46)), assets.rounded_mask(w, t, t // 2)), (0, (h - t) // 2))
        return img
    if kind == 'sel':
        img = assets.transparent(w, h)
        t = min(h, 8 if h < 14 else 14)
        img.alpha_composite(assets.with_mask(Image.new('RGBA', (w, t), theme.ACCENT + (255,)), assets.rounded_mask(w, t, t // 2)), (0, (h - t) // 2))
        return img
    d = min(w, h)
    img = assets.transparent(w, h)
    img.alpha_composite(assets.with_mask(Image.new('RGBA', (d, d), (255, 255, 255, 255)), assets.rounded_mask(d, d, d // 2)), ((w - d) // 2, (h - d) // 2))
    return img


def skin_image(im, stem, force=False):
    w, h = im.size
    if min(w, h) < 6:
        return None
    arr = np.asarray(im.convert('RGBA')).astype(float) / 255
    a = arr[..., 3]
    opaque = a > 0.05
    if not opaque.any():
        return None
    hue, sat, val, mn = hsv(arr)
    lum = arr[..., :3].mean(-1)
    solid = (a > 0.95).mean()
    if not force and solid > 0.9 and lum[opaque].std() > 0.15 and w * h > 3000:
        return None  # photo or artwork
    white = mn > 0.78
    green = (hue > 80) & (hue < 170) & (sat > 0.45) & (val > 0.45)
    red = ((hue < 22) | (hue > 340)) & (sat > 0.55) & (val > 0.5)
    warm = (hue >= 22) & (hue < 70) & (sat > 0.5) & (val > 0.55)
    glyph = (white | green | red) & (a > 0.3)
    surface_share = ((~glyph) & opaque & ~warm).sum() / opaque.sum()
    if surface_share < 0.2:
        if warm.sum() / opaque.sum() > 0.3:
            out = arr.copy()
            # solid warm shapes (digits, glyphs) turn white; a faint warm glow (selected tabs) turns accent blue
            colour = theme.TEXT if a[opaque].mean() > 0.5 else theme.ACCENT
            out[..., :3] = np.where(warm[..., None], np.array(colour) / 255, arr[..., :3])
            return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGBA')
        return None
    mask = a.copy()
    if (a > 0.99).mean() > 0.97 and w >= 80 and h >= 30:
        mask = mask * np.asarray(assets.rounded_mask(w, h, min(24, h // 4 + 4))).astype(float) / 255
    mask_img = Image.fromarray((mask * 255).astype(np.uint8), 'L')
    edge = np.asarray(mask_img).astype(float) - np.asarray(mask_img.filter(ImageFilter.MinFilter(3))).astype(float)
    active = is_active(stem)
    ys = np.linspace(0, 1, h)[:, None]
    base_alpha = (0.34 - 0.12 * ys) if active else (0.14 - 0.08 * ys)
    out = np.zeros((h, w, 4))
    tint = np.array(theme.ACCENT if active else (255, 255, 255)) / 255
    out[..., :3] = tint
    out[..., 3] = mask * base_alpha
    hair = np.clip(edge / 255, 0, 1) * (0.85 if active else 0.22)
    out[..., 3] = np.clip(out[..., 3] + hair * (1 - out[..., 3]), 0, 1)
    out[..., :3] = np.where(hair[..., None] > 0.05, tint, out[..., :3])
    result = Image.fromarray((out * 255).astype(np.uint8), 'RGBA')
    glyph_layer = arr.copy()
    glyph_layer[..., 3] = a * glyph
    result.alpha_composite(Image.fromarray((glyph_layer * 255).astype(np.uint8), 'RGBA'))
    return result


def skin_folder(appres, folder):
    root = os.path.join(appres, 'img', folder)
    changed = 0
    for name in sorted(os.listdir(root)):
        if not name.endswith('.png'):
            continue
        path = os.path.join(root, name)
        stem = name[:-4].lower()
        if stem.startswith('small_bg'):
            continue  # wallpaper thumbnails are redrawn from the wallpapers
        im = Image.open(path).convert('RGBA')
        w, h = im.size
        if stem in ('on', 'off') and (w, h) == (88, 37):
            new = toggle(stem == 'on')
        elif stem in ('sl_bg', 'sld_bg', 'slid_bg'):
            new = slider_part('bg', w, h)
        elif stem in ('sl_sel', 'sld_sel'):
            new = slider_part('sel', w, h)
        elif stem in ('sl_p', 'slid_flag', 'sld_point'):
            new = slider_part('knob', w, h)
        else:
            new = skin_image(im, stem, force=folder in BUTTON_FOLDERS and stem not in ARTWORK)
        if new is not None:
            new.save(path)
            changed += 1
    return changed


def skin_all(appres):
    total = 0
    for folder in sorted(os.listdir(os.path.join(appres, 'img'))):
        if folder in SKIP_FOLDERS or not os.path.isdir(os.path.join(appres, 'img', folder)):
            continue
        total += skin_folder(appres, folder)
    return total
