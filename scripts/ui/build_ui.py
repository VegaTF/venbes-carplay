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
    place(data, 'btn_return', '16,0,%d,%d' % (theme.NAV_W, theme.BAR_H))
    place(data, 'btn_home', '80,0,%d,%d' % (theme.NAV_W, theme.BAR_H))
    place(data, 'label_date_time', '440,8,276,40', textpad='0,0,0,0')
    place(data, 'label_week_day', '722,8,54,40', textpad='0,0,0,0', textalign='left|vcenter')
    for key, el in data.items():
        name = el.get('name', '') if isinstance(el, dict) else ''
        if name.startswith(('imgview_', 'backgd_')) and name != 'backgd_1' or name == 'btn_vol':
            hide(data, name)
    tree.write_layout('headbar/headbar.json', data)


def slider_parts(tree, folder, width):
    img = tree.path('img/' + folder)
    assets.save(assets.slider_track(width), os.path.join(img, 'sl_bg.png' if folder == 'dialog' else 'sld_bg.png'))
    assets.save(assets.slider_fill(width), os.path.join(img, 'sl_sel.png'))
    assets.save(assets.slider_knob(), os.path.join(img, 'sl_p.png'))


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
            assets.save(assets.icon_only(icon, size, pressed), os.path.join(img, stem + suffix + '.png'))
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
    assets.save(assets.sheet(752, 104), os.path.join(img, 'vol_bg.png'))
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
          layouts='layout/desktop/desktop_page1.json|layout/desktop/desktop_page2.json')
    dots_w = 2 * 36 + 4
    place(data, 'desktopHor', '%d,%d,%d,8' % ((theme.SCREEN_W - dots_w) // 2, theme.BAR_H // 2 - 4, dots_w),
          rowspace=4, layouts='layout/desktop/list_item_hor.json|layout/desktop/list_item_hor.json')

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

    page2 = tree.layout('desktop/desktop_page2.json')
    page3 = tree.layout('desktop/desktop_page3.json')
    page4 = tree.layout('desktop/desktop_page4.json')
    merged = {'attribute': dict(page2['attribute'], pos='0,0,%d,%d' % (theme.SCREEN_W, theme.PAGE_H))}
    sources = {}
    for src in (page2, page3, page4):
        for k, v in src.items():
            if isinstance(v, dict) and v.get('name'):
                sources.setdefault(v['name'], v)
    grid_left, col_w, row_h, grid_top = 48, 176, 149, 22
    for i, (name, icon, key, stem) in enumerate(APPS):
        col, row = i % 4, i // 4
        x = grid_left + col * col_w + (col_w - theme.APP_W) // 2
        y = grid_top + row * row_h
        stock = {a: b for a, b in sources[name].items() if a in ('clickeffect', 'actlayout')}
        el = {'name': name, 'pos': '%d,%d,%d,%d' % (x, y, theme.APP_W, theme.APP_H), 'bgalpha': 0,
              'imgnor': 'img/desktop/%s.png' % stem, 'imgpush': 'img/desktop/%s_sel.png' % stem}
        el.update(stock)
        merged['button-%03d' % (i + 1)] = el
    for i, (name, icon, key, stem) in enumerate(APPS):
        col, row = i % 4, i // 4
        x = grid_left + col * col_w + (col_w - 168) // 2
        y = grid_top + row * row_h + 98
        merged['label-%03d' % (i + 1)] = {'name': 'lblApp%d' % i, 'pos': '%d,%d,168,28' % (x, y), 'bgalpha': 0,
                                           'txtkey': key, 'longmode': 1, 'textpad': '0,0,0,0', 'textalign': 'center|vcenter'}
    # state widgets the code still writes to, kept out of sight
    for name in ('bgdFmOnoff', 'bgdBtCon', 'bgdUsbCon', 'bgdSdCon', 'lblFmtx', 'lblBtCon', 'lblUsbCon', 'lblSdCon'):
        merged['state-%s' % name] = dict(sources[name], pos=OFFSCREEN, visible=0)
    tree.write_layout('desktop/desktop_page2.json', merged)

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
    build_headbar(tree)
    build_desktop(tree)
    build_pullmenu(tree)
    build_dialogs(tree)
    build_notices(tree)
    update_lang(tree)
    print('built', tree.root)


if __name__ == '__main__':
    main()
