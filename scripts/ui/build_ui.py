"""Build the redesigned UI (group 1: header bar, home, dock) into a copy of the ROOTFS tree.

Usage: python -B -I scripts/ui/build_ui.py [--base work/pack/g_tree] [--out work/pack/ui_tree]

The stock layouts are read from the base tree and edited by element name, so no firmware text is stored in this repo.
After building, check the result with scripts/ui/preview.py and pack it with `dump_tool pack OUT image.bin`.
"""
import argparse
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assets
import skin
import theme

APPRES = 'gpt.bin.out/2_ROOTFS.bin.out/appres'
OFFSCREEN = '900,0,1,1'

# Home app grid, in the order the owner asked for: (button name, icon, text key, image stem)
APPS = [
    ('btnSetting', 'i-gear', 'home_home_set_common', 'app_settings'),
    ('btnAudio', 'i-source', 'home_home_audio_output', 'app_audio'),
    ('btnBt', 'i-bt', 'home_home_bluetooth', 'app_bt'),
    ('btnUsb', 'i-usb', 'home_home_usb', 'app_usb'),
    ('btnSd', 'i-sd', 'home_home_sd', 'app_sd'),
    ('btnCanlendar', 'i-cal', 'home_home_calendar', 'app_calendar'),
    ('btnCal', 'i-calc', 'home_home_calculator', 'app_calc'),
    ('btnTime', 'i-clock', 'home_home_time_date', 'app_time'),
]
# Desktop pages: hero page, then two app pages (the status code needs at least three)
PAGES = (1, 2, 3)
# Dock, left to right: (button name, icon, text key for its label)
DOCK = [
    ('btnBright', 'i-sun', 'ui_dock_brightness'),
    ('btnVolume', 'i-vol', 'ui_dock_volume'),
    ('btnLink', 'i-cast', 'ui_dock_link'),
    ('btnSetting', 'i-gear', 'ui_dock_settings'),
]


class Tree:
    def __init__(self, root):
        self.root = os.path.join(root, APPRES)

    def path(self, rel):
        return os.path.join(self.root, rel)

    def layout(self, rel):
        with open(self.path('layout/' + rel), encoding='utf-8') as f:
            return json.load(f)

    def write_layout(self, rel, data):
        with open(self.path('layout/' + rel), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def image_size(self, rel):
        from PIL import Image
        with Image.open(self.path(rel)) as im:
            return im.size


def find(data, name):
    return [(k, v) for k, v in data.items() if isinstance(v, dict) and v.get('name') == name]


def place(data, name, pos, **props):
    hits = find(data, name)
    if not hits:
        raise KeyError(name)
    for _, el in hits:
        el['pos'] = pos
        el.update(props)


def hide(data, name):
    for _, el in find(data, name):
        el['pos'] = OFFSCREEN
        el['visible'] = 0


def next_key(data, kind):
    n = max([int(k.split('-')[1]) for k in data if k.startswith(kind + '-')] + [0])
    return '%s-%03d' % (kind, n + 1)


def add(data, kind, name, pos, **props):
    el = {'name': name, 'pos': pos}
    el.update(props)
    data[next_key(data, kind)] = el


def label(data, name, pos, key, align='center|vcenter', color=None):
    props = {'bgalpha': 0, 'txtkey': key, 'longmode': 1, 'textpad': '0,0,0,0', 'textalign': align}
    if color:
        props['textcolor'] = color
    add(data, 'label', name, pos, **props)


def build_headbar(tree):
    img = tree.path('img/headbar')
    stock = [f for f in os.listdir(img) if f.endswith('.png')]
    for f in stock:
        w, h = tree.image_size('img/headbar/' + f)
        assets.save(assets.transparent(w, h), os.path.join(img, f))
    for stem, icon in (('back', 'i-back'), ('home', 'i-home')):
        assets.save(assets.nav_button(icon, False), os.path.join(img, stem + '.png'))
        assets.save(assets.nav_button(icon, True), os.path.join(img, stem + '_sel.png'))
    assets.save(assets.transparent(theme.SCREEN_W, theme.BAR_H), os.path.join(img, 'bg.png'))

    data = tree.layout('headbar/headbar.json')
    data['attribute']['pos'] = '0,0,%d,%d' % (theme.SCREEN_W, theme.BAR_H)
    place(data, 'backgd_1', '0,0,%d,%d' % (theme.SCREEN_W, theme.BAR_H))
    # top right: in landscape CarPlay keeps its own sidebar on the left, and the bar floats over it
    place(data, 'btn_return', '%d,0,%d,%d' % (theme.SCREEN_W - 16 - 2 * theme.NAV_W, theme.NAV_W, theme.BAR_H))
    place(data, 'btn_home', '%d,0,%d,%d' % (theme.SCREEN_W - 16 - theme.NAV_W, theme.NAV_W, theme.BAR_H))
    # no RTC battery: the clock is wrong after every power cut, so the owner chose not to show it (2026-12-13)
    hide(data, 'label_date_time')
    hide(data, 'label_week_day')
    for key, el in data.items():
        name = el.get('name', '') if isinstance(el, dict) else ''
        # btn_bright is an invisible touch area: over CarPlay a tap there toggled day/night mode
        if name.startswith(('imgview_', 'backgd_')) and name != 'backgd_1' or name in ('btn_vol', 'btn_bright'):
            hide(data, name)
    tree.write_layout('headbar/headbar.json', data)


def slider_parts(tree, folder, width):
    img = tree.path('img/' + folder)
    assets.save(assets.slider_track(width), os.path.join(img, 'sl_bg.png' if folder == 'dialog' else 'sld_bg.png'))
    assets.save(assets.slider_fill(width), os.path.join(img, 'sl_sel.png'))
    assets.save(assets.slider_knob(), os.path.join(img, 'sl_p.png'))


def build_link(tree):
    """Phone-link page and the overlay shown over CarPlay (its stock layout was drawn for a 1024x600 panel)."""
    img = tree.path('img/link')
    for stem, icon in (('cpl', 'i-cpl'), ('ios', 'i-cast'), ('aoa', 'i-aa'), ('adr', 'i-cast')):
        assets.save(assets.phone_tile(icon, 99, 173), os.path.join(img, stem + '.png'))
    assets.save(assets.dialog_button(121, 48), os.path.join(img, 'btn_switch.png'))

    w, h = theme.SCREEN_W, theme.SCREEN_H
    side, gap, top = 136, 40, 96
    left = (w - 3 * side - 2 * gap) // 2
    assets.save(assets.scrim(w, h, alpha=200, top=0), os.path.join(img, 'bg.png'))
    for stem, icon in (('return', 'i-home'), ('close_screen', 'i-screen'), ('speak', 'i-vol'), ('mute', 'i-mute')):
        assets.save(assets.action_tile(icon, side), os.path.join(img, stem + '.png'))
        if stem in ('return', 'close_screen'):
            assets.save(assets.action_tile(icon, side, pressed=True), os.path.join(img, stem + '_sel.png'))
    bar_w, bar_h, bar_y = 600, 72, top + side + 56
    assets.save(assets.sheet(bar_w, bar_h), os.path.join(img, 'vol_bg.png'))
    for stem, icon in (('left_speak', 'i-vol'), ('left_mute', 'i-mute')):
        assets.save(assets.icon_only(icon, 30, box=bar_h), os.path.join(img, stem + '.png'))
    track_w = bar_w - bar_h - 84
    assets.save(assets.bar_track(track_w, 26), os.path.join(img, 'slid_bg.png'))
    assets.save(assets.knob(26), os.path.join(img, 'slid_flag.png'))

    data = tree.layout('link/link_dlg.json')
    data['attribute']['pos'] = '0,0,%d,%d' % (w, h)
    bar_x = (w - bar_w) // 2
    place(data, 'backgd_2', '0,0,%d,%d' % (w, h))
    place(data, 'btnBgd', '0,0,%d,%d' % (w, h))
    hide(data, 'lblTime')
    place(data, 'btnReturn', '%d,%d,%d,%d' % (left, top, side, side))
    place(data, 'btnClose', '%d,%d,%d,%d' % (left + side + gap, top, side, side))
    place(data, 'bgdMute', '%d,%d,%d,%d' % (left + 2 * (side + gap), top, side, side))
    place(data, 'btnMute', '%d,%d,%d,%d' % (left + 2 * (side + gap), top, side, side))
    place(data, 'bgdVolume', '%d,%d,%d,%d' % (bar_x, bar_y, bar_w, bar_h))
    place(data, 'bgdSpk', '%d,%d,%d,%d' % (bar_x, bar_y, bar_h, bar_h))
    place(data, 'sldVolume', '%d,%d,%d,26' % (bar_x + bar_h, bar_y + (bar_h - 26) // 2, track_w))
    place(data, 'lblVolume', '%d,%d,64,40' % (bar_x + bar_w - 76, bar_y + (bar_h - 40) // 2))
    tree.write_layout('link/link_dlg.json', data)


def build_bt_extras(tree):
    """Bluetooth music placeholder cover and the call-type badge, which the generic skin pass leaves stock."""
    img = tree.path('img/bt')
    cover = assets.transparent(160, 160)
    disc = assets.glass(148, 148, 74, 26, 10, line=44)
    cover.alpha_composite(disc, (6, 6))
    assets.paste_center(cover, assets.svgicons.draw_icon('i-bt', 56), 80, 80)
    assets.save(cover, os.path.join(img, 'icon.png'))
    badge = assets.dialog_button(179, 49)
    assets.paste_center(badge, assets.svgicons.draw_icon('i-phone', 24), 28, 24)
    assets.save(badge, os.path.join(img, 'call_type.png'))


def build_pullmenu(tree):
    img = tree.path('img/pullmenu')
    assets.save(assets.pull_background(), os.path.join(img, 'bgd.png'))
    shortcuts = [('btnTft', 'lblTft', 'i-screen', 'tft', 'ui_pull_screen_off'), ('btnBt', 'lblBt', 'i-bt', 'bt', 'dialog_bt_label'),
                 ('btnWallpaper', 'lblWallpaper', 'i-image', 'wallpaper', 'dialog_wallpaper'),
                 ('btnMute', 'lblMUte', 'i-mute', 'mute', 'setting_set_mute'), ('btnAudio', 'lblAudio', 'i-source', 'audio', 'dialog_audio')]
    for _, _, icon, stem, _ in shortcuts:
        assets.save(assets.dock_button(icon, False), os.path.join(img, stem + '.png'))
        assets.save(assets.dock_button(icon, True), os.path.join(img, stem + '_sel.png'))
    assets.save(assets.dock_button('i-sun', False, active=True), os.path.join(img, 'bright_bg.png'))
    slider_parts(tree, 'pullmenu', 576)
    for stem, icon in (('prev', 'i-prev'), ('next', 'i-next'), ('pause', 'i-pause'), ('play', 'i-play')):
        size = 28 if stem in ('prev', 'next') else 30
        for suffix, pressed in (('', False), ('_sel', True)):
            assets.save(assets.icon_only(icon, size, pressed, box=56), os.path.join(img, stem + suffix + '.png'))
    for stem, icon in (('play', 'i-play'), ('pause', 'i-pause')):
        assets.save(assets.dock_button(icon, False), os.path.join(img, stem + '.png'))

    data = tree.layout('pullmenu.json')
    place(data, 'backgd_1', '0,0,%d,%d' % (theme.SCREEN_W, theme.SCREEN_H))
    for i, (btn, lbl, icon, stem, key) in enumerate(shortcuts):
        cx = 100 + 150 * i
        place(data, btn, '%d,72,64,64' % (cx - 32), imgnor='img/pullmenu/%s.png' % stem, imgpush='img/pullmenu/%s_sel.png' % stem)
        place(data, lbl, '%d,140,140,28' % (cx - 70), textalign='center|vcenter', textpad='0,0,0,0', txtkey=key)
    place(data, 'bgdBright', '24,192,64,64')
    place(data, 'sldBright', '112,204,576,40')
    place(data, 'lblBright', '700,204,76,40', textalign='right|vcenter', textpad='0,0,0,0')
    place(data, 'lblDevice', '24,296,190,40', textalign='left|vcenter', textpad='0,0,0,0')
    place(data, 'lblFilename', '222,296,320,40', textalign='left|vcenter', textpad='0,0,0,0')
    place(data, 'btnPrev', '552,288,56,56', imgnor='img/pullmenu/prev.png')
    place(data, 'btnPlay', '628,284,64,64', imgnor='img/pullmenu/play.png')
    place(data, 'btnPause', '628,284,64,64', imgnor='img/pullmenu/pause.png')
    place(data, 'btnNext', '712,288,56,56', imgnor='img/pullmenu/next.png')
    tree.write_layout('pullmenu.json', data)


def build_dialogs(tree):
    img = tree.path('img/dialog')
    for stem, icon, active in (('btn_bright', 'i-sun', True), ('btn_night', 'i-moon', True), ('btn_volume', 'i-vol', True), ('btn_volume_no', 'i-mute', False)):
        assets.save(assets.dock_button(icon, False, active=active), os.path.join(img, stem + '.png'))
    assets.save(assets.sheet(theme.SHEET[2], theme.SHEET[3]), os.path.join(img, 'vol_bg.png'))
    assets.save(assets.scrim(theme.SCREEN_W, theme.SCREEN_H, 158), os.path.join(img, 'scrim.png'))
    slider_parts(tree, 'dialog', 540)
    x, y, w, h = theme.SHEET
    for rel, icon_name, slider, value_label, button in (('dialog/bright_dlg.json', 'bgdBright', 'sldBright', 'lblBright', 'btnBright'),
                                                       ('dialog/volume_dlg.json', 'bgdVolume', 'sldVolume', 'lblVolume', 'btnVolume')):
        data = tree.layout(rel)
        add_first = {'name': 'scrim', 'pos': '0,0,%d,%d' % (theme.SCREEN_W, theme.SCREEN_H), 'bgalpha': 0, 'bgimage': 'img/dialog/scrim.png'}
        rebuilt = {'attribute': data['attribute'], 'backgd-900': add_first}
        rebuilt.update({k: v for k, v in data.items() if k != 'attribute'})
        data = rebuilt
        place(data, 'backgd_1', '%d,%d,%d,%d' % (x, y, w, h), osdalpha=255)
        place(data, icon_name, '%d,%d,64,64' % (x + 20, y + (h - 64) // 2))
        place(data, button, '%d,%d,104,%d' % (x, y, h))
        place(data, slider, '%d,%d,540,40' % (x + 108, y + (h - 40) // 2))
        place(data, value_label, '%d,%d,72,40' % (x + 108 + 540 + 8, y + (h - 40) // 2), textalign='right|vcenter')
        tree.write_layout(rel, data)


def build_notices(tree):
    """Warnings and confirmation boxes: same sizes and positions as the stock layouts, new look only."""
    img = tree.path('img/dialog')
    for stem, (w, h) in (('fun_dlg_bg', (395, 238)), ('tips_bg', (441, 71))):
        assets.save(assets.sheet(w, h), os.path.join(img, stem + '.png'))
    assets.save(assets.dialog_button(101, 50), os.path.join(img, 'fun_btn.png'))


def repitch(data, top_old, top_new, rows, sx, pitch_old=40, pitch_new=64):
    """Re-space row-structured content: rows of pitch_old px become pitch_new px, x and widths scaled by sx."""
    for key, el in data.items():
        if key == 'attribute' or not isinstance(el, dict) or 'pos' not in el:
            continue
        x, y, w, h = (int(v) for v in el['pos'].split(','))
        x, w = round(x * sx), round(w * sx)
        band = y - top_old
        if 0 <= band < rows * pitch_old:
            row, offset = divmod(band, pitch_old)
            if h >= pitch_old - 8:
                y, h = top_new + row * pitch_new, pitch_new
            else:
                y = top_new + row * pitch_new + (pitch_new - h) // 2
        el['pos'] = '%d,%d,%d,%d' % (x, y, w, h)
        if h == pitch_new:
            for attr in ('imgnor', 'imgpush', 'bgimage', 'checkedimg'):
                if el.get(attr) in ROW_IMAGES:
                    el[attr] = ROW_IMAGES[el[attr]]


# stock 40 px row images and their 64 px replacements, drawn at the settings content width
ROW_IMAGES = {'img/setting/item.png': 'img/setting/row.png', 'img/setting/item_sel.png': 'img/setting/row_sel.png'}


SETTINGS_CONTENT = (272, 60, 512, 408)
SETTINGS_TABS = (16, 60, 248, 408)


def use_row_images(tree, width):
    """Point every settings row of the new 64 px height at the row images drawn for it."""
    for rel in [r for r in layout_files(tree) if r.startswith('setting/')]:
        try:
            page = tree.layout(rel)
        except ValueError:
            continue
        changed = False
        for key, el in page.items():
            if key == 'attribute' or not isinstance(el, dict) or 'pos' not in el:
                continue
            w, h = (int(v) for v in el['pos'].split(',')[2:])
            if h == 64 and w == width:
                for attr in ('imgnor', 'imgpush', 'bgimage', 'checkedimg'):
                    if el.get(attr) in ROW_IMAGES:
                        el[attr], changed = ROW_IMAGES[el[attr]], True
        if changed:
            tree.write_layout(rel, page)


def build_wallpaper(tree):
    # all five wallpapers stay dark so the glass UI reads on any of them; bg0 is the factory default
    for i in range(len(assets.WALLPAPERS)):
        wall = assets.wallpaper_variant(i)
        wall.save(tree.path('img/setting/bg%d.jpg' % i), quality=92, subsampling=0, progressive=False, optimize=False)
        assets.save(assets.wallpaper_thumb(wall, *THUMB), tree.path('img/setting/small_bg%d.png' % i))
    page = tree.layout('setting/wallpaper.json')
    page['attribute']['pos'] = '0,0,%d,%d' % SETTINGS_CONTENT[2:]
    gap = 14
    left = (SETTINGS_CONTENT[2] - 3 * THUMB[0] - 2 * gap) // 2
    place(page, 'label_2', '20,8,400,40', textalign='left|vcenter', textpad='0,0,0,0')
    place(page, 'ctnWallpaper', '%d,56,%d,%d' % (left, 3 * THUMB[0] + 2 * gap, 2 * THUMB[1] + gap))
    for i in range(len(assets.WALLPAPERS)):
        col, row = i % 3, i // 3
        place(page, 'btnBgd%d' % i, '%d,%d,%d,%d' % (left + col * (THUMB[0] + gap), 56 + row * (THUMB[1] + gap), THUMB[0], THUMB[1]))
    tree.write_layout('setting/wallpaper.json', page)


AUDIO_SOURCES = (('speak', 'i-vol'), ('phone', 'i-cpl'), ('fm', 'i-cast'), ('aux', 'i-source'))
AUDIO_PICTURES = {'speak': 'i-vol', 'phone': 'i-cpl', 'auxin': 'i-source'}


def build_audio(tree):
    """Output tabs (the code swaps tab_<x>.png for tab_<x>_sel.png on selection) and the big picture of each page."""
    img = tree.path('img/audio')
    for stem, icon in AUDIO_SOURCES:
        for suffix, active in (('', False), ('_sel', True)):
            assets.save(assets.audio_tab(icon, active), os.path.join(img, 'tab_%s%s.png' % (stem, suffix)))
    for stem, icon in AUDIO_PICTURES.items():
        assets.save(assets.source_picture(icon), os.path.join(img, stem + '.png'))


THUMB = (152, 90)
# white logo on transparent background; kept out of the repo
LOGO = os.environ.get('UI_LOGO', 'work/ui/logo.png')
BOOT_FRAMES = 5  # sys_config.fex [mixture_para] startup_ani_total_frame


def build_boot_logo(tree):
    """stalogo0..N.bin are JPEG frames that mixture.mod shows at boot, one every startup_ani_inter_time ms."""
    from PIL import Image
    if not os.path.exists(LOGO):
        print('boot logo skipped: %s not found' % LOGO)
        return
    logo = Image.open(LOGO).convert('RGBA')
    res = os.path.join(os.path.dirname(tree.root), 'res')
    for i in range(BOOT_FRAMES):
        frame = assets.boot_frame(logo, (i + 1) / BOOT_FRAMES)
        frame.save(os.path.join(res, 'stalogo%d.bin' % i), 'JPEG', quality=90, subsampling=0, progressive=False, optimize=False)


def build_connecting(tree):
    """Phone-connecting overlay: same look as the boot screen (wallpaper and logo) with the spinner in place of the bar."""
    from PIL import Image
    if not os.path.exists(LOGO):
        print('connecting screen skipped: %s not found' % LOGO)
        return
    logo = Image.open(LOGO).convert('RGBA')
    assets.save(assets.boot_frame(logo, 0, bar=False).convert('RGBA'), tree.path('img/link/connecting_bg.png'))
    data = tree.layout('link/connect_dlg.json')
    place(data, 'backgd_2', '0,0,%d,%d' % (theme.SCREEN_W, theme.SCREEN_H), bgimage='img/link/connecting_bg.png', osdalpha=255)
    place(data, 'spinner_1', '%d,300,40,40' % (theme.SCREEN_W // 2 - 20), arcolor='#1F2A38', indicolor='#0A84FF')
    place(data, 'lblConnecting', '%d,352,224,50' % (theme.SCREEN_W // 2 - 112))
    tree.write_layout('link/connect_dlg.json', data)


def build_settings(tree):
    img = tree.path('img/setting')
    cx, cy, cw, ch = SETTINGS_CONTENT
    tx, ty, tw, th = SETTINGS_TABS
    assets.save(assets.glass(cw, ch, 28, 34, 20, line=44, edge=56), os.path.join(img, 'content_bg.png'))
    assets.save(assets.transparent(tw, th), os.path.join(img, 'tab_bg.png'))
    # light pill: the code paints the selected tab text #0055ff (hard-coded in leopard.mod), which needs a light ground
    sel = assets.with_mask(Image_new(tw, 44, theme.TEXT, 245), assets.rounded_mask(tw, 44, 16))
    assets.save(sel, os.path.join(img, 'chk_sel.png'))

    row = assets.transparent(cw, 64)
    row.alpha_composite(Image_new(cw - 40, 1, (255, 255, 255), 30), (20, 63))
    assets.save(row, os.path.join(img, 'row.png'))
    row_sel = assets.with_mask(Image_new(cw - 16, 56, theme.ACCENT, 70), assets.rounded_mask(cw - 16, 56, 16))
    pressed = assets.transparent(cw, 64)
    pressed.alpha_composite(row_sel, (8, 4))
    assets.save(pressed, os.path.join(img, 'row_sel.png'))

    data = tree.layout('setting/setting.json')
    place(data, 'setting_content', '%d,%d,%d,%d' % SETTINGS_CONTENT)
    place(data, 'setting_bar', '%d,%d,%d,%d' % SETTINGS_TABS)
    tree.write_layout('setting/setting.json', data)

    bar = tree.layout('setting/setting_bar.json')
    bar['attribute']['pos'] = '0,0,%d,%d' % (tw, th)
    place(bar, 'backgd_1', '0,0,%d,%d' % (tw, th))
    tabs = [('check_2', 'lblGeneral', 0), ('check_4', 'lblFactory', 48), ('check_6', 'lblDisplay', 108), ('check_8', 'lblWallpaper', 156),
            ('check_10', 'lblStandby', 204), ('check_12', 'lblLang', 264), ('check_14', 'lblTime', 312), ('check_16', 'lblInfo', 360)]
    for check, lbl, y in tabs:
        place(bar, check, '0,%d,%d,44' % (y, tw))
        place(bar, lbl, '20,%d,%d,44' % (y, tw - 28), textalign='left|vcenter', textpad='0,0,0,0')
    for name in ('label_18', 'label_19', 'label_20'):
        if find(bar, name):
            hide(bar, name)
    tree.write_layout('setting/setting_bar.json', bar)

    sx = cw / 523
    for rel, top_old, top_new, rows in (('setting/general.json', 4, 6, 5), ('setting/info.json', 60, 60, 5), ('setting/display.json', 45, 56, 4)):
        page = tree.layout(rel)
        page['attribute']['pos'] = '0,0,%d,%d' % (cw, ch)
        repitch(page, top_old, top_new, rows, sx)
        tree.write_layout(rel, page)
    page = tree.layout('setting/display.json')
    for slider in ('sldBright', 'sldContrast', 'sldHue', 'sldSaturation'):
        el = find(page, slider)[0][1]
        x, y, _, h = (int(v) for v in el['pos'].split(','))
        el['pos'] = '%d,%d,%d,%d' % (148, y, tree.image_size(el['bgimage'])[0], h)
    # labels and values keep a 20 px inset from the card edge
    for label in ('label_3', 'label_4', 'label_5', 'label_6'):
        el = find(page, label)[0][1]
        y, h = (int(v) for v in el['pos'].split(',')[1::2])
        place(page, label, '20,%d,124,%d' % (y, h), textalign='left|vcenter', textpad='0,0,0,0')
    for value in ('lblBright', 'lblContrast', 'lblHue', 'lblSaturation'):
        el = find(page, value)[0][1]
        y, h = (int(v) for v in el['pos'].split(',')[1::2])
        place(page, value, '%d,%d,48,%d' % (cw - 68, y, h), textalign='right|vcenter', textpad='0,0,0,0')
    place(page, 'label_2', '20,8,400,40', textalign='left|vcenter', textpad='0,0,0,0')
    # the display driver ignores hue (owner checked: the slider never changes the picture), so its row goes
    for name in ('backgd_4', 'label_5', 'sldHue', 'lblHue'):
        hide(page, name)
    for name in ('backgd_3', 'label_6', 'sldSaturation', 'lblSaturation'):
        x, y, w, h = (int(v) for v in find(page, name)[0][1]['pos'].split(','))
        place(page, name, '%d,%d,%d,%d' % (x, y - 64, w, h))
    assets.save(assets.dialog_button(150, 56), os.path.join(img, 'default_btn.png'))
    place(page, 'btnDefault', '%d,262,150,56' % ((cw - 150) // 2))
    place(page, 'label_7', '%d,262,150,56' % ((cw - 150) // 2))
    tree.write_layout('setting/display.json', page)
    page = tree.layout('setting/time.json')
    page['attribute']['pos'] = '0,0,%d,%d' % (cw, ch)
    columns = (('rollerYear', 'label_2', 62, 96), ('rollerMonth', 'label_3', 172, 60), ('rollerDay', 'label_4', 240, 60),
               ('rollerHour', 'label_5', 326, 60), ('rollerMinute', 'label_6', 394, 60))
    for roller, label, x, w in columns:
        place(page, roller, '%d,96,%d,147' % (x, w))
        place(page, label, '%d,42,%d,36' % (x - 10, w + 20), textalign='center|vcenter')
    # the roller shows 3 rows (visiblecnt) about 38 px apart and the selected one is the middle row; photos of
    # 2026-12-13 put the row centres at about 105, 145 and 183 px of the page, so the band is fitted to 145
    left, top, height = 52, 82, 126
    width = columns[-1][2] + columns[-1][3] + 12 - left
    picker = assets.glass(width, height, 18, 16, 8)
    band = assets.with_mask(Image_new(width - 12, 40, theme.ACCENT, 90), assets.rounded_mask(width - 12, 40, 12))
    picker.alpha_composite(band, (6, 145 - top - 20))
    assets.save(picker, os.path.join(img, 'time_bg.png'))
    assets.save(assets.transparent(width, height), os.path.join(img, 'time_bg1.png'))
    place(page, 'backgd_1', '%d,%d,%d,%d' % (left, top, width, height))
    place(page, 'bgdCover', '%d,%d,%d,%d' % (left, top, width, height))
    place(page, 'btnFormat', '0,284,%d,64' % cw)
    place(page, 'label_13', '20,284,360,64')
    place(page, 'lblBtnFormat', '%d,284,80,64' % (cw - 100))
    tree.write_layout('setting/time.json', page)
    page = tree.layout('setting/standby.json')
    page['attribute']['pos'] = '0,0,%d,%d' % (cw, ch)
    for name, y in (('label_1', 8), ('btnOnoff', 56), ('label_4', 56), ('lblOnoff', 56), ('btnCount', 120), ('label_7', 120), ('lblCount', 120),
                    ('label_9', 204), ('btnView', 248), ('label_11', 248)):
        x, _, w, h = (int(v) for v in find(page, name)[0][1]['pos'].split(','))
        place(page, name, '%d,%d,%d,%d' % (round(x * sx), y, round(w * sx), 64 if name.startswith(('btn', 'lbl', 'label_4', 'label_7', 'label_11')) else 40))
    tree.write_layout('setting/standby.json', page)


def Image_new(w, h, rgb, alpha=255):
    from PIL import Image
    return Image.new('RGBA', (w, h), rgb + (alpha,))


def build_desktop(tree):
    img = tree.path('img/desktop')
    for f in ('btn_audio', 'btn_phone', 'btn_fmtx', 'btn_aux', 'btn_volume_no'):
        for suffix in ('.png', '_sel.png'):
            path = os.path.join(img, f + suffix)
            if os.path.exists(path):
                w, h = tree.image_size('img/desktop/' + f + suffix)
                assets.save(assets.transparent(w, h), path)
    for stem, icon in (('btn_bright', 'i-sun'), ('btn_volume', 'i-vol'), ('btn_mute', 'i-mute'),
                       ('btn_night', 'i-moon'), ('btn_set', 'i-gear'), ('btn_link', 'i-cast')):
        assets.save(assets.dock_button(icon, False), os.path.join(img, stem + '.png'))
        assets.save(assets.dock_button(icon, True), os.path.join(img, stem + '_sel.png'))
    assets.save(assets.hero(False), os.path.join(img, 'cpl.png'))
    assets.save(assets.hero(True), os.path.join(img, 'cpl_sel.png'))
    assets.save(assets.side_tile(False), os.path.join(img, 'aoa.png'))
    assets.save(assets.side_tile(True), os.path.join(img, 'aoa_sel.png'))
    for _, icon, _, stem in APPS:
        assets.save(assets.app_tile(icon, False), os.path.join(img, stem + '.png'))
        assets.save(assets.app_tile(icon, True), os.path.join(img, stem + '_sel.png'))
    assets.save(assets.dot(True), os.path.join(img, 'dot_focus.png'))
    assets.save(assets.dot(False), os.path.join(img, 'dot_unfocus.png'))
    assets.save(assets.status_ring(False), os.path.join(img, 'discon.png'))
    assets.save(assets.status_ring(True), os.path.join(img, 'connect.png'))

    data = tree.layout('desktop/desktop.json')
    page_rect = '0,%d,%d,%d' % (theme.PAGE_Y, theme.SCREEN_W, theme.PAGE_H)
    place(data, 'slidepageDesktop', page_rect,
          layouts='|'.join('layout/desktop/desktop_page%d.json' % n for n in PAGES))
    dots_w = len(PAGES) * 36 + (len(PAGES) - 1) * 4 + 8
    place(data, 'desktopHor', '%d,%d,%d,8' % ((theme.SCREEN_W - dots_w) // 2, theme.BAR_H // 2 - 4, dots_w),
          rowspace=4, layouts='|'.join(['layout/desktop/list_item_hor.json'] * len(PAGES)))

    slots = {}
    for i, (name, icon, key) in enumerate(DOCK):
        cx = theme.DOCK_CENTERS[i]
        slots[name] = '%d,%d,64,64' % (cx - 32, theme.DOCK_Y)
    place(data, 'btnBright', slots['btnBright'], imgnor='img/desktop/btn_bright.png', imgpush='img/desktop/btn_bright_sel.png')
    place(data, 'btnNight', slots['btnBright'])
    place(data, 'btnVolume', slots['btnVolume'], imgnor='img/desktop/btn_volume.png', imgpush='img/desktop/btn_volume_sel.png')
    place(data, 'btnMute', slots['btnVolume'])
    place(data, 'btnSetting', slots['btnSetting'])
    add(data, 'button', 'btnLink', slots['btnLink'], bgalpha=0, clickeffect=1,
        imgnor='img/desktop/btn_link.png', imgpush='img/desktop/btn_link_sel.png')
    for name in ('btnAudio', 'btnPhone', 'btnFmtx', 'btnAux'):
        hide(data, name)
    for i, (name, icon, key) in enumerate(DOCK):
        label(data, 'lblDock%d' % i, '%d,%d,140,28' % (theme.DOCK_CENTERS[i] - 70, theme.DOCK_Y + 68), key)
    tree.write_layout('desktop/desktop.json', data)

    hero_x, side_x = 24, 496
    top = 12
    status_y = top + 222

    page1 = tree.layout('desktop/desktop_page1.json')
    page1['attribute']['pos'] = '0,0,%d,%d' % (theme.SCREEN_W, theme.PAGE_H)
    place(page1, 'btnCpl', '%d,%d,%d,%d' % (hero_x, top, theme.HERO_W, theme.HERO_H), imgpush='img/desktop/cpl_sel.png')
    place(page1, 'btnAoa', '%d,%d,%d,%d' % (side_x, top, theme.SIDE_W, theme.HERO_H), imgpush='img/desktop/aoa_sel.png')
    for name in ('btnLink', 'label_1', 'label_2', 'label_3', 'bgdLinkCon', 'lblLinkCon'):
        hide(page1, name)
    place(page1, 'bgdCplCon', '%d,%d,24,24' % (hero_x + 30, status_y + 2))
    place(page1, 'lblCplCon', '%d,%d,330,28' % (hero_x + 62, status_y), textalign='left|vcenter', textpad='0,0,0,0', textcolor='#ffffff')
    place(page1, 'bgdAoaCon', '%d,%d,24,24' % (side_x + 30, status_y + 2))
    place(page1, 'lblAoaCon', '%d,%d,200,28' % (side_x + 62, status_y), textalign='left|vcenter', textpad='0,0,0,0', textcolor='#ffa9b1bd')
    for key in [k for k, v in page1.items() if isinstance(v, dict) and v.get('name') == 'btnLink']:
        del page1[key]
    tree.write_layout('desktop/desktop_page1.json', page1)

    # The desktop code reads its status widgets with slidepage getView(0), getView(1) and getView(2) and does not
    # check for a missing page, so the slidepage needs three pages and each status widget stays in its stock page.
    stock_pages = [tree.layout('desktop/desktop_page%d.json' % n) for n in (2, 3, 4)]
    sources, kinds = {}, {}
    for src in stock_pages:
        for k, v in src.items():
            if isinstance(v, dict) and v.get('name'):
                sources.setdefault(v['name'], v)
                kinds.setdefault(v['name'], k.split('-')[0])
    status_by_page = {2: ('bgdFmOnoff', 'lblFmtx', 'bgdBtCon', 'lblBtCon', 'bgdUsbCon', 'lblUsbCon'),
                      3: ('bgdSdCon', 'lblSdCon')}
    row_top = (theme.PAGE_H - theme.APP_H - 4 - 28) // 2
    for page_no, apps in ((2, APPS[:4]), (3, APPS[4:])):
        page = {'attribute': dict(stock_pages[0]['attribute'], pos='0,0,%d,%d' % (theme.SCREEN_W, theme.PAGE_H))}
        for i, (name, icon, key, stem) in enumerate(apps):
            cx = theme.DOCK_CENTERS[i]
            stock = {a: b for a, b in sources[name].items() if a in ('clickeffect', 'actlayout')}
            el = {'name': name, 'pos': '%d,%d,%d,%d' % (cx - theme.APP_W // 2, row_top, theme.APP_W, theme.APP_H),
                  'bgalpha': 0, 'imgnor': 'img/desktop/%s.png' % stem, 'imgpush': 'img/desktop/%s_sel.png' % stem}
            el.update(stock)
            page['button-%03d' % (i + 1)] = el
            page['label-%03d' % (i + 1)] = {'name': 'lblApp%d' % APPS.index((name, icon, key, stem)),
                                             'pos': '%d,%d,168,28' % (cx - 84, row_top + theme.APP_H + 4), 'bgalpha': 0,
                                             'txtkey': key, 'longmode': 1, 'textpad': '0,0,0,0', 'textalign': 'center|vcenter'}
        for n, name in enumerate(status_by_page[page_no]):
            page['%s-%03d' % (kinds[name], 20 + n)] = dict(sources[name], pos=OFFSCREEN, visible=0)
        tree.write_layout('desktop/desktop_page%d.json' % page_no, page)

    item = tree.layout('desktop/list_item_hor.json')
    item['attribute']['pos'] = '0,0,36,8'
    for k, v in item.items():
        if k != 'attribute':
            v['pos'] = '0,0,36,8'
    tree.write_layout('desktop/list_item_hor.json', item)


# Texts: key -> {language column: text}. Languages not listed fall back to English.
TEXTS = {
    'ui_dock_brightness': {'English': 'Brightness', 'Spanish': 'Brillo'},
    'ui_dock_volume': {'English': 'Volume', 'Spanish': 'Volumen'},
    'ui_dock_link': {'English': 'Link', 'Spanish': 'Link'},
    'ui_dock_settings': {'English': 'Settings', 'Spanish': 'Ajustes'},
    'home_home_set_common': {'English': 'Settings', 'Spanish': 'Ajustes'},
    'home_home_sd': {'English': 'SD card', 'Spanish': 'Tarjeta SD'},
    'ui_pull_screen_off': {'English': 'Screen off', 'Spanish': 'Apagar pantalla'},
    'dialog_bt_label': {'English': 'Bluetooth', 'Spanish': 'Bluetooth'},
    'dialog_wallpaper': {'English': 'Wallpaper', 'Spanish': 'Fondo'},
    'setting_set_mute': {'English': 'Mute', 'Spanish': 'Silencio'},
    'dialog_audio': {'English': 'Audio', 'Spanish': 'Audio'},
}

def T(en, es):
    return {'English': en, 'Spanish': es}


TEXTS.update({
    # settings tabs and pages
    'setting_set_basic_config': T('General', 'General'),
    'setting_set_factory': T('Factory', 'Fábrica'),
    'setting_set_display': T('Display', 'Pantalla'),
    'setting_set_wallpapers': T('Wallpaper', 'Fondo'),
    'setting_set_screensaver': T('Screensaver', 'Salvapantallas'),
    'setting_set_common_language_title': T('Language', 'Idioma'),
    'setting_set_time_date': T('Time & date', 'Hora y fecha'),
    'setting_set_info': T('Information', 'Información'),
    'setting_set_in_speaker': T('Built-in speaker', 'Altavoz integrado'),
    'setting_set_rev_mute': T('Mute in reverse', 'Silencio en marcha atrás'),
    'setting_set_driving_video': T('Video while driving', 'Vídeo en marcha'),
    'setting_set_restore': T('Restore settings', 'Restaurar ajustes'),
    'setting_set_factory_restore': T('Restore factory settings?', '¿Restaurar los ajustes de fábrica?'),
    'setting_set_touch_cal': T('Touch calibration', 'Calibrar pantalla táctil'),
    'setting_set_if_touch_cal': T('Calibrate the touch screen?', '¿Calibrar la pantalla táctil?'),
    'setting_set_input_password': T('Enter password:', 'Introduce la contraseña:'),
    'setting_set_enter_password': T('Please enter the password', 'Introduce la contraseña'),
    'setting_set_set_display': T('Display settings', 'Ajustes de pantalla'),
    'setting_set_bright': T('Brightness', 'Brillo'),
    'setting_set_contrast': T('Contrast', 'Contraste'),
    'setting_set_hue': T('Hue', 'Tono'),
    'setting_set_saturation': T('Saturation', 'Saturación'),
    'setting_set_default': T('Reset', 'Restablecer'),
    'setting_set_choose_wallpaper': T('Choose a wallpaper', 'Elige un fondo'),
    'setting_set_set_screensaver': T('Screensaver settings', 'Ajustes del salvapantallas'),
    'setting_set_standby': T('Screensaver', 'Salvapantallas'),
    'setting_set_duration': T('Duration', 'Duración'),
    'setting_set_standby_preview': T('Preview', 'Vista previa'),
    'setting_set_preview': T('Preview screensaver', 'Ver salvapantallas'),
    'setting_set_show_lang': T('Language', 'Idioma'),
    'setting_set_time_format': T('24-hour clock', 'Reloj de 24 horas'),
    'setting_set_version': T('Version', 'Versión'),
    'setting_set_year': T('Year', 'Año'),
    'setting_set_month': T('Month', 'Mes'),
    'setting_set_day': T('Day', 'Día'),
    'setting_set_hour': T('Hour', 'Hora'),
    'setting_set_minute': T('Minute', 'Minuto'),
    'setting_set_time_ok': T('OK', 'Aceptar'),
    'setting_set_time_reset': T('Reset', 'Restablecer'),
    'setting_set_on': T('On', 'Sí'),
    'setting_set_off': T('Off', 'No'),
    'setting_set_save': T('Save', 'Guardar'),
    'setting_set_mic': T('Microphone', 'Micrófono'),
    'setting_set_touch_learn': T('Touch learning', 'Aprendizaje táctil'),
    'setting_set_interface': T('Interface', 'Interfaz'),
    'setting_set_mic_gain': T('Mic', 'Micrófono'),
    'setting_set_radio_gain': T('Radio', 'Radio'),
    'setting_set_dvd_gain': T('DVD', 'DVD'),
    'setting_set_media_gain': T('Media', 'Multimedia'),
    'setting_set_bt_music_gain': T('BT music', 'Música BT'),
    'setting_set_aux_gain': T('AUX', 'AUX'),
    'setting_set_ipod_gain': T('iPod', 'iPod'),
    'setting_set_ringtone_gain': T('Ringtone', 'Tono'),
    'setting_set_gps_gain': T('GPS', 'GPS'),
    'setting_set_bt_call_gain': T('BT call', 'Llamada BT'),
    'setting_set_prev': T('Previous', 'Anterior'),
    'setting_set_play': T('Play', 'Reproducir'),
    'setting_set_next': T('Next', 'Siguiente'),
    'setting_set_mute': T('Mute', 'Silencio'),
    'setting_set_return': T('Back', 'Atrás'),
    'setting_set_save_ok': T('Saved', 'Guardado'),
    # dialogs
    'dialog_dialog_ok': T('OK', 'Aceptar'),
    'dialog_dialog_yes': T('Yes', 'Sí'),
    'dialog_dialog_no': T('No', 'No'),
    'dialog_dialog_cancel': T('Cancel', 'Cancelar'),
    'dialog_dialog_retry': T('Retry', 'Reintentar'),
    'dialog_dialog_tips': T('Notice', 'Aviso'),
    'dialog_dialog_fw_update': T('Update the firmware?', '¿Actualizar el firmware?'),
    'dialog_dialog_mcu_update': T('Update the MCU?', '¿Actualizar la MCU?'),
    'dialog_dialog_bt_discon': T('Bluetooth disconnected', 'Bluetooth desconectado'),
    # home
    'home_home_carplay': T('Apple CarPlay', 'Apple CarPlay'),
    'home_home_auto': T('Android Auto', 'Android Auto'),
    'home_home_link': T('Link', 'Link'),
    'home_home_audio_output': T('Audio output', 'Salida de audio'),
    'home_home_usb': T('USB', 'USB'),
    'home_home_calendar': T('Calendar', 'Calendario'),
    'home_home_calculator': T('Calculator', 'Calculadora'),
    'home_home_time_date': T('Time & date', 'Hora y fecha'),
    'home_home_no_usb_device': T('No USB device', 'Sin dispositivo USB'),
    'home_home_loading': T('Loading, please wait…', 'Cargando, espera un momento…'),
    # connection steps
    'link_cpl_step': T('Wireless CarPlay: connection steps', 'CarPlay inalámbrico: pasos de conexión'),
    'link_cpl_step1': T("1. Connect the iPhone to this unit's Bluetooth.", '1. Conecta el iPhone al Bluetooth de esta unidad.'),
    'link_cpl_step2': T("2. When the 'Connect to CarPlay' notice appears on the iPhone, accept it.", '2. Cuando el iPhone muestre el aviso «Conectar a CarPlay», acéptalo.'),
    'link_aoa_step': T('Wireless Android Auto: connection steps', 'Android Auto inalámbrico: pasos de conexión'),
    'link_aoa_step1': T("1. Connect the phone to this unit's Bluetooth.", '1. Conecta el móvil al Bluetooth de esta unidad.'),
    'link_aoa_step2': T('2. Make sure the Android Auto app and its components are installed and up to date.', '2. Comprueba que la app Android Auto y sus componentes están instalados y actualizados.'),
    'link_connecting': T('Connecting…', 'Conectando…'),
    'link_wired_mode': T('Wired mode: connect your phone with a USB cable.', 'Modo con cable: conecta el móvil con un cable USB.'),
})

# Remaining screens: rewrite the machine-translated Spanish (and the broken English) that the user can see.
TEXTS.update({
    # Bluetooth
    'bt_bt_no_connection': T('Not connected', 'Sin conexión'),
    'bt_bt_connection': T('Connected', 'Conectado'),
    'bt_bt_play': T('Play', 'Reproducir'),
    'bt_bt_call_in': T('Incoming', 'Entrante'),
    'bt_bt_call_out': T('Calling', 'Llamando'),
    'bt_bt_speaking': T('In call', 'En llamada'),
    'bt_bt_mute': T('Mute', 'Silenciar'),
    'bt_bt_mute_off': T('Unmute', 'Activar sonido'),
    'bt_bt_get_book': T('Get contacts', 'Descargar contactos'),
    'bt_bt_book_in': T('Importing contacts', 'Importando contactos'),
    'bt_bt_book_clear': T('Clear contacts', 'Borrar contactos'),
    'bt_bt_get_record': T('Get call log', 'Descargar llamadas'),
    'bt_bt_record_in': T('Importing call log', 'Importando llamadas'),
    'bt_bt_record_clear': T('Clear call log', 'Borrar llamadas'),
    'bt_bt_book_delete': T('Delete the contacts?', '¿Borrar los contactos?'),
    'bt_bt_record_delete': T('Delete the call log?', '¿Borrar el registro de llamadas?'),
    'bt_bt_dialed': T('Dialed', 'Realizadas'),
    'bt_bt_received': T('Received', 'Recibidas'),
    'bt_bt_missed': T('Missed', 'Perdidas'),
    'bt_bt_password': T('PIN', 'PIN'),
    'bt_bt_dial': T('Keypad', 'Teclado'),
    'bt_bt_book': T('Contacts', 'Contactos'),
    'bt_bt_record': T('Recents', 'Recientes'),
    'bt_bt_music': T('Music', 'Música'),
    'bt_bt_setting': T('Settings', 'Ajustes'),
    'bt_bt_auto_answer': T('Auto answer', 'Respuesta automática'),
    'bt_bt_no_support_song': T('Unknown song', 'Canción desconocida'),
    'bt_bt_no_support_artist': T('Unknown artist', 'Artista desconocido'),
    'bt_bt_no_support_album': T('Unknown album', 'Álbum desconocido'),
    'bt_bt_search_for_contact': T('Search contacts', 'Buscar contactos'),
    'bt_bt_search': T('Search', 'Buscar'),
    # equalizer and audio
    'eq_eq_classic': T('Classical', 'Clásica'),
    'eq_eq_rock': T('Rock', 'Rock'),
    'eq_eq_soft': T('Soft', 'Suave'),
    'eq_eq_user': T('Custom', 'Personal'),
    'eq_eq_loudness': T('Loudness', 'Sonoridad'),
    'eq_eq_balance': T('Balance', 'Balance'),
    'eq_eq_default': T('Reset', 'Restablecer'),
    'eq_eq_bal': T('Balance', 'Balance'),
    'eq_eq_fad': T('Fader', 'Fader'),
    'eq_eq_loudness_on': T('Loudness on', 'Sonoridad activada'),
    'eq_eq_loudness_off': T('Loudness off', 'Sonoridad desactivada'),
    'audio_audio_bas': T('Bass', 'Graves'),
    'audio_audio_tre': T('Treble', 'Agudos'),
    'audio_audio_bal': T('Fader', 'Fader'),
    'audio_audio_fad': T('Balance', 'Balance'),
    'audio_audio_loud': T('Loudness', 'Sonoridad'),
    'audio_audio_eq_off': T('Custom', 'Personal'),
    'audio_audio_eq_class': T('Classical', 'Clásica'),
    'audio_audio_loud_on': T('Loudness on', 'Sonoridad activada'),
    'audio_audio_loud_off': T('Loudness off', 'Sonoridad desactivada'),
    'audio_audio_reset': T('Reset', 'Restablecer'),
    'audio_audio_speaker': T('Sound plays through the speaker', 'El sonido sale por el altavoz'),
    'audio_audio_carplay_auto': T("Connect your phone to the car's Bluetooth", 'Conecta el móvil al Bluetooth del coche'),
    'audio_audio_aux': T("Sound plays through the car's AUX input", 'El sonido sale por la entrada AUX del coche'),
    'control_control_volume': T('Volume', 'Volumen'),
    'control_control_bt_volume': T('Bluetooth volume', 'Volumen Bluetooth'),
    'control_control_back_light': T('Brightness', 'Brillo'),
    'control_control_mute': T('Mute', 'Silencio'),
    'control_control_no_storage': T('No storage', 'Sin almacenamiento'),
    'control_control_no_files': T('No files', 'Sin archivos'),
    'control_control_no_video_files': T('No videos', 'Sin vídeos'),
    'control_control_no_audio_files': T('No music', 'Sin música'),
    'control_control_no_photo_files': T('No photos', 'Sin fotos'),
    'control_control_sd_insert': T('SD card inserted', 'Tarjeta SD insertada'),
    'control_control_usb_insert': T('USB drive inserted', 'USB insertado'),
    # music player
    'music_music_play_one': T('Play once', 'Reproducir una vez'),
    'music_music_sequential_play': T('In order', 'En orden'),
    'music_music_repeat_single': T('Repeat one', 'Repetir una'),
    'music_music_repeat_all': T('Repeat all', 'Repetir todo'),
    'music_music_repeat_folder': T('Repeat folder', 'Repetir carpeta'),
    'music_music_repeat_off': T('Repeat off', 'Sin repetir'),
    'music_music_random_play': T('Shuffle', 'Aleatorio'),
    'music_music_eq_normal': T('EQ: Normal', 'EQ: Normal'),
    'music_music_eq_classic': T('EQ: Classical', 'EQ: Clásica'),
    'music_music_eq_jazz': T('EQ: Jazz', 'EQ: Jazz'),
    'music_music_eq_rock': T('EQ: Rock', 'EQ: Rock'),
    'music_music_eq_pop': T('EQ: Pop', 'EQ: Pop'),
    'music_music_play_previous': T('Previous', 'Anterior'),
    'music_music_play_pause': T('Play / pause', 'Reproducir / pausa'),
    'music_music_stop': T('Stop', 'Detener'),
    'music_music_play_forward': T('Fast forward', 'Avanzar'),
    'music_music_play_backward': T('Rewind', 'Retroceder'),
    'music_music_title': T('Music', 'Música'),
    # photos (visible menus)
    'photo_photo_title': T('Photos', 'Fotos'),
    'photo_confirm_bg_set': T('Set as wallpaper?', '¿Usar como fondo?'),
    'photo_photo_bg_saved': T('Saved as wallpaper.', 'Guardada como fondo.'),
    'photo_photo_on': T('On', 'Sí'),
    'photo_photo_off': T('Off', 'No'),
    'photo_photo_rotate': T('Rotate', 'Girar'),
    'photo_photo_slideshow': T('Slideshow', 'Presentación'),
    'photo_photo_set_bg': T('Wallpaper', 'Fondo'),
    'photo_photo_background': T('Set as wallpaper', 'Usar como fondo'),
    'photo_photo_return': T('Back', 'Volver'),
    'photo_photo_music': T('Music', 'Música'),
    'photo_photo_zoom': T('Zoom', 'Zoom'),
    'photo_photo_slide_effict': T('Transition', 'Transición'),
    'photo_photo_info': T('Info', 'Información'),
    'photo_photo_play': T('Play', 'Reproducir'),
    'photo_photo_speed': T('Speed', 'Velocidad'),
    'photo_photo_fast': T('Fast', 'Rápida'),
    'photo_photo_middle': T('Medium', 'Media'),
    'photo_photo_slow': T('Slow', 'Lenta'),
    'photo_photo_pplay': T('Play', 'Reproducir'),
    'photo_photo_ppause': T('Stop', 'Detener'),
    # explorer
    'explorer_explr_title': T('Files', 'Archivos'),
    'explorer_explr_explorer': T('Files', 'Archivos'),
    'explorer_explr_movie': T('Videos', 'Vídeos'),
    'explorer_explr_sd': T('SD card', 'Tarjeta SD'),
    'explorer_explr_usb': T('USB', 'USB'),
    'explorer_explr_folder': T('Folder', 'Carpeta'),
    'explorer_explr_backtoup': T('Up one level', 'Subir un nivel'),
    'explorer_explr_delete_confirm': T('Delete this file?', '¿Borrar este archivo?'),
    'explorer_explr_music_media': T('Music', 'Música'),
    'explorer_explr_movie_media': T('Videos', 'Vídeos'),
    'explorer_explr_photo_media': T('Photos', 'Fotos'),
    'explorer_explr_delete_hint': T('Deleting…', 'Borrando…'),
    'explorer_explr_delete_failed': T("Couldn't delete the file.", 'No se pudo borrar el archivo.'),
    'explorer_explr_fw_update_confirm': T('Update the firmware?', '¿Actualizar el firmware?'),
    'explorer_explr_null_disk': T('No drive', 'Sin unidad'),
    'explorer_explr_folder_empty': T('Empty folder', 'Carpeta vacía'),
    'explorer_explr_null_file': T('No files', 'Sin archivos'),
    # system messages
    'init_update_success': T('Update complete. Restart the unit.', 'Actualización completada. Reinicia la pantalla.'),
    'init_update_fail': T('Update failed. Restart the unit.', 'La actualización ha fallado. Reinicia la pantalla.'),
    'init_usb_connecting': T('Connecting USB device…', 'Conectando el dispositivo USB…'),
    'init_power_off': T('Shutting down…', 'Apagando…'),
    'init_update_orchid': T('Updating the media library…', 'Actualizando la biblioteca…'),
    'init_low_power': T('Low power', 'Alimentación insuficiente'),
    'init_fw_update': T('Updating firmware…', 'Actualizando el firmware…'),
    'init_adjust_finish': T('Calibration complete', 'Calibración completada'),
    'init_start': T('Starting…', 'Iniciando…'),
    'init_bt_music': T('Bluetooth music', 'Música Bluetooth'),
    'init_wcpl': T('Wireless CarPlay', 'CarPlay inalámbrico'),
    'init_aoa': T('Android Auto', 'Android Auto'),
    'init_waoa': T('Wireless Android Auto', 'Android Auto inalámbrico'),
    'init_ios_mir': T('iPhone mirroring', 'Duplicar iPhone'),
    'init_airplay': T('iPhone mirroring', 'Duplicar iPhone'),
    'init_android': T('Android mirroring', 'Duplicar Android'),
    'init_wadr': T('Wireless link', 'Conexión inalámbrica'),
    'init_menu': T('Menu', 'Menú'),
    # home messages
    'home_home_bt': T('Bluetooth', 'Bluetooth'),
    'home_home_music': T('Music', 'Música'),
    'home_home_photo': T('Photos', 'Fotos'),
    'home_home_movie': T('Videos', 'Vídeos'),
    'home_home_fm': T('Radio', 'Radio'),
    'home_home_explorer': T('Files', 'Archivos'),
    'home_home_null_disk': T('No drive', 'Sin unidad'),
    'home_home_not_support': T('Not supported', 'No compatible'),
    'home_home_restore': T('Restore factory settings', 'Restablecer valores de fábrica'),
    'home_home_book': T('Contacts', 'Contactos'),
    'home_home_record': T('Recents', 'Recientes'),
    'home_adr_no_con_tips': T('Connect your Android phone', 'Conecta tu móvil Android'),
    'home_ios_no_con_tips': T('Connect your iPhone', 'Conecta tu iPhone'),
    'home_no_con_tips': T('Connect your phone', 'Conecta tu móvil'),
    'home_home_bt_connection': T('Bluetooth connected', 'Bluetooth conectado'),
    'home_home_bt_no_connection': T('Bluetooth not connected', 'Bluetooth sin conectar'),
    'home_connecting_tips': T('Getting ready to connect…', 'Preparando la conexión…'),
    'home_home_cp_confirm': T('Connect to CarPlay?', '¿Conectar a CarPlay?'),
    'home_home_aa_confirm': T('Connect to Android Auto?', '¿Conectar a Android Auto?'),
    'home_home_phone_linked': T('Disconnect Phonelink first.', 'Desconecta primero Phonelink.'),
    'dialog_dialog_carplay_con_onoff': T('CarPlay is connected. Switching will disconnect it for a moment. Continue?', 'CarPlay está conectado. Al cambiar se desconectará un momento. ¿Continuar?'),
    'dialog_begin_reverse': T('Reversing', 'Marcha atrás'),
    'dialog_stop_reverse': T('Reversing ended', 'Fin de marcha atrás'),
    'aux_in_video': T('Back', 'Volver'),
    'aux_in_no_signal': T('No video signal', 'Sin señal de vídeo'),
    # calendar
    'calendar_calendar_date': T('Date', 'Fecha'),
    'calendar_calendar_time': T('Time', 'Hora'),
    'calendar_calendar_alarm': T('Alarm', 'Alarma'),
    'calendar_calendar_wednesday': T('Wed', 'Mié'),
    'calendar_calendar_friday': T('Fri', 'Vie'),
    'calendar_calendar_saturday': T('Sat', 'Sáb'),
    'calendar_cld_sunday': T('Sun', 'Dom'),
    'calendar_cld_monday': T('Mon', 'Lun'),
    'calendar_cld_tuesday': T('Tue', 'Mar'),
    'calendar_cld_wednesday': T('Wed', 'Mié'),
    'calendar_cld_thursday': T('Thu', 'Jue'),
    'calendar_cld_friday': T('Fri', 'Vie'),
    'calendar_cld_saturday': T('Sat', 'Sáb'),
    # phone link page and mirroring help
    'link_carplay': T('CarPlay', 'CarPlay'),
    'link_mirror': T('Mirroring', 'Duplicar'),
    'link_auto_conn': T('Start automatically', 'Abrir al conectar'),
    'link_nothing': T('Off', 'No'),
    'link_wifi_chan': T('Wi-Fi channel', 'Canal Wi-Fi'),
    'link_wireless': T('Wireless mode', 'Modo inalámbrico'),
    'link_ios_step': T('If the iPhone is on another Wi-Fi network, disconnect it first.', 'Si el iPhone está en otra red Wi-Fi, desconéctalo primero.'),
    'link_ios_step1': T("1. Join this unit's Wi-Fi network:", '1. Conéctate a la red Wi-Fi de esta pantalla:'),
    'link_ios_step2': T('2. Wi-Fi password:', '2. Contraseña de la red:'),
    'link_ios_step3': T('3. In Control Center, open Screen Mirroring and choose CAR.', '3. En el Centro de control, abre Duplicar pantalla y elige CAR.'),
    'link_adr_qrcode': T('Scan the QR code, install the app and allow it to show over other apps.', 'Escanea el código QR, instala la app y permite que se muestre sobre otras apps.'),
    'link_adr_step1': T('1. Open the HI-LINK app and join this Wi-Fi network:', '1. Abre la app HI-LINK y conéctate a esta red Wi-Fi:'),
    'link_adr_step2': T('2. Wi-Fi password:', '2. Contraseña de la red:'),
    'link_adr_step3': T('3. Tap Start when the floating window appears.', '3. Pulsa Iniciar cuando aparezca la ventana flotante.'),
})



def update_lang(tree):
    """Set or append rows of lang.bin (tab-separated, one column per language, CRLF lines, UTF-8)."""
    path = tree.path('lang/lang.bin')
    raw = open(path, 'rb').read().decode('utf-8')
    lines = raw.split('\r\n')
    header = lines[0].split('\t')
    index = {line.split('\t')[0]: i for i, line in enumerate(lines)}
    for key, texts in TEXTS.items():
        row = [texts.get(col, texts['English']) for col in header[1:]]
        if key in index:
            cells = lines[index[key]].split('\t')
            for col, text in texts.items():
                cells[header.index(col)] = text
            lines[index[key]] = '\t'.join(cells)
        else:
            lines.insert(len(lines) - 1 if lines[-1] == '' else len(lines), '\t'.join([key] + row))
    open(path, 'wb').write('\r\n'.join(lines).encode('utf-8'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base', default='work/pack/g_tree')
    parser.add_argument('--out', default='work/pack/ui_tree')
    args = parser.parse_args()
    if os.path.exists(args.out):
        shutil.rmtree(args.out)
    shutil.copytree(args.base, args.out)
    tree = Tree(args.out)
    print('restyled', skin.skin_all(tree.root), 'images')
    build_headbar(tree)
    build_desktop(tree)
    build_link(tree)
    build_bt_extras(tree)
    build_connecting(tree)
    build_pullmenu(tree)
    build_dialogs(tree)
    build_notices(tree)
    build_settings(tree)
    use_row_images(tree, SETTINGS_CONTENT[2])
    build_wallpaper(tree)
    build_audio(tree)
    build_boot_logo(tree)
    update_lang(tree)
    check_layouts(Tree(args.base), tree)
    check_desktop_pages(tree)
    hide_screensaver_clock(tree)
    add_settings_hook(tree)
    print('built', tree.root)


def hide_screensaver_clock(tree):
    """The screensaver only shows the clock; without it the screen just goes dark until touched."""
    data = tree.layout('standby.json')
    hide(data, 'lblTime')
    hide(data, 'backgd_1')
    tree.write_layout('standby.json', data)


def add_settings_hook(tree):
    """applets.axf with the boot hook that re-applies the saved Display settings (scripts/build_applets_hook.py)."""
    import importlib.util
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build_applets_hook.py')
    spec = importlib.util.spec_from_file_location('build_applets_hook', path)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    applets = os.path.join(os.path.dirname(tree.root), 'apps', 'applets.axf')
    hook.main(applets, applets)


# Status widgets the desktop code reads through slidepage getView(index) without a null check (leopard.mod).
STATUS_PAGES = {0: ('bgdCplCon', 'lblCplCon', 'bgdAoaCon', 'lblAoaCon', 'bgdLinkCon', 'lblLinkCon'),
                1: ('bgdFmOnoff', 'lblFmtx', 'bgdBtCon', 'lblBtCon', 'bgdUsbCon', 'lblUsbCon'),
                2: ('bgdSdCon', 'lblSdCon')}


def check_desktop_pages(tree):
    """A missing page or status widget hangs the unit at boot, so refuse to build one."""
    slide = find(tree.layout('desktop/desktop.json'), 'slidepageDesktop')[0][1]
    pages = [p.replace('layout/', '', 1) for p in slide['layouts'].split('|')]
    for index, names in STATUS_PAGES.items():
        if index >= len(pages):
            raise SystemExit('desktop needs page %d for %s' % (index, names))
        page = tree.layout(pages[index])
        missing = [n for n in names if not find(page, n)]
        if missing:
            raise SystemExit('desktop page %d (%s) lacks %s' % (index, pages[index], missing))


def layout_files(tree):
    base = os.path.join(tree.root, 'layout')
    for folder, _, files in os.walk(base):
        for name in files:
            if name.endswith('.json'):
                yield os.path.relpath(os.path.join(folder, name), base).replace(os.sep, '/')


def check_layouts(stock, built):
    """Refuse widget types the stock firmware never uses: the engine picks the widget class from the key prefix."""
    def kinds(tree):
        found = set()
        for rel in layout_files(tree):
            try:
                found.update(k.split('-')[0] for k in tree.layout(rel) if k != 'attribute')
            except ValueError:
                pass
        return found
    unknown = kinds(built) - kinds(stock)
    if unknown:
        raise SystemExit('unknown widget types in layouts: %s' % sorted(unknown))
    # the device draws images at natural size clipped to the box: report boxes that do not match their image
    for rel in layout_files(built):
        try:
            mine, theirs = built.layout(rel), stock.layout(rel)
        except ValueError:
            continue
        if mine == theirs:
            continue
        for key, el in mine.items():
            if key == 'attribute' or not isinstance(el, dict) or 'pos' not in el or el.get('visible') == 0:
                continue
            slider = key.startswith('slider')
            box = tuple(int(v) for v in el['pos'].split(',')[2:])
            for attr in ('imgnor', 'imgpush', 'bgimage', 'checkedimg'):
                path = el.get(attr)
                size = built.image_size(path) if path and os.path.exists(built.path(path)) else None
                # a slider centres its track vertically, so only its width has to match
                if size and (size[0] != box[0] if slider else size != box):
                    print('size mismatch: %s %s %s %s in box %s' % (rel, el.get('name'), attr, size, box))


if __name__ == '__main__':
    main()
