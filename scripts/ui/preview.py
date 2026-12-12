"""Render head-unit layouts (appres JSON + PNG) to an image on the PC.

Usage:
  python -I scripts/ui/preview.py APPRES_DIR OUT.png layout[,layout...] [--page N] [--lang English|Spanish]
                                  [--dot-index N] [--checked name,name] [--hide name,name]

Layouts are drawn in the order given (later ones on top), all at 0,0, so the usual home is
`headbar/headbar.json,desktop/desktop.json`. A slidepage draws page N (default 0) inside its own rectangle;
a horizontal listview of page dots draws one item per entry of its `layouts` list.
This is a approximation of the device renderer: text uses Microsoft YaHei at the real size (20 px),
images are drawn at natural size and clipped to the widget rectangle (as the device does), and widget states (checked, pressed) are chosen by the caller.
"""
import argparse
import json
import os
import sys
from PIL import Image, ImageDraw, ImageFont

SCREEN = (800, 480)
FONT_PATH = 'C:/Windows/Fonts/msyh.ttc'
TEXT_SIZE = 20


def rect(pos):
    x, y, w, h = (int(v) for v in pos.split(','))
    return x, y, w, h


def load_lang(appres, lang):
    path = os.path.join(appres, 'lang', 'lang.bin')
    if not os.path.exists(path):
        return {}
    rows = open(path, 'rb').read().decode('utf-8', errors='replace').split('\r\n')
    header = rows[0].split('\t')
    column = header.index(lang) if lang in header else 3
    table = {}
    for row in rows[1:]:
        cells = row.split('\t')
        if len(cells) > column:
            table[cells[0]] = cells[column].strip('"')
    return table


class Renderer:
    def __init__(self, appres, lang, page, dot_index, checked, hidden, texts):
        self.appres, self.page, self.dot_index = appres, page, dot_index
        self.checked, self.hidden = set(checked), set(hidden)
        self.lang = load_lang(appres, lang)
        self.texts = texts
        self.font = ImageFont.truetype(FONT_PATH, TEXT_SIZE)
        self.canvas = Image.new('RGBA', SCREEN, (7, 9, 13, 255))
        wall = os.path.join(appres, 'img/setting/bg0.jpg')
        if os.path.exists(wall):
            # assumption: the wallpaper is scaled to the panel (not verified on the device)
            self.canvas.paste(Image.open(wall).convert('RGBA').resize(SCREEN, Image.LANCZOS))
        self.cache = {}
        self.mismatches = set()

    def image(self, rel):
        if rel not in self.cache:
            path = os.path.join(self.appres, rel)
            self.cache[rel] = Image.open(path).convert('RGBA') if os.path.exists(path) else None
            if self.cache[rel] is None:
                print('missing image', rel, file=sys.stderr)
        return self.cache[rel]

    def blit(self, rel, box):
        img = self.image(rel)
        if img is None:
            return
        x, y, w, h = box
        if img.size != (w, h):
            # the device draws images at natural size, clipped to the widget box
            self.mismatches.add('%s %dx%d in %dx%d box' % (rel, img.size[0], img.size[1], w, h))
            img = img.crop((0, 0, min(w, img.size[0]), min(h, img.size[1])))
        self.canvas.alpha_composite(img, (x, y)) if x >= 0 and y >= 0 else self.canvas.paste(img, (x, y), img)

    def text(self, el, box):
        key = el.get('txtkey')
        value = self.texts.get(el.get('name')) or (self.lang.get(key, key) if key else el.get('text', ''))
        if not value:
            return
        x, y, w, h = box
        pad = [int(v) for v in el.get('textpad', '0,0,0,0').split(',')]
        align = el.get('textalign', 'center|vcenter')
        draw = ImageDraw.Draw(self.canvas)
        tw = draw.textlength(value, font=self.font)
        tx = x + pad[0] if 'left' in align else x + w - pad[2] - tw if 'right' in align else x + (w - tw) / 2
        color = el.get('textcolor', '#ffffff').lstrip('#')[-6:]
        draw.text((tx, y + h / 2 + pad[1] / 2), value, font=self.font, fill='#' + color, anchor='lm')

    def draw_layout(self, rel, origin=(0, 0)):
        path = os.path.join(self.appres, 'layout', rel)
        data = json.load(open(path, encoding='utf-8'))
        for key, el in data.items():
            if key == 'attribute' or not isinstance(el, dict):
                continue
            name = el.get('name', '')
            if el.get('visible', 1) == 0 or name in self.hidden or 'pos' not in el:
                continue
            x, y, w, h = rect(el['pos'])
            box = (x + origin[0], y + origin[1], w, h)
            kind = key.split('-')[0]
            if kind == 'slidepage':
                pages = el['layouts'].split('|')
                self.draw_layout(pages[min(self.page, len(pages) - 1)].replace('layout/', ''), (box[0], box[1]))
                continue
            if kind == 'tabhost' and el.get('layout'):
                self.draw_layout(el['layout'].replace('layout/', ''), (box[0], box[1]))
                continue
            if kind == 'listview' and 'layouts' in el:
                items = el['layouts'].split('|')
                step = int(el.get("rowspace", 0))
                for i, item in enumerate(items):
                    sub = json.load(open(os.path.join(self.appres, item), encoding='utf-8'))
                    for sk, se in sub.items():
                        if sk == 'attribute':
                            continue
                        sw, sh = rect(se['pos'])[2:]
                        img = (se.get('checkedimg') or se.get('bgimage')) if i == self.dot_index else se.get('bgimage')
                        if not img:
                            continue
                        self.blit(img, (box[0] + i * (sw + step), box[1] + (box[3] - sh) // 2, sw, sh))
                continue
            if el.get('bgcolor') and el.get('bgalpha', 255) != 0:
                ImageDraw.Draw(self.canvas).rectangle([box[0], box[1], box[0] + w, box[1] + h], fill='#' + el['bgcolor'].lstrip('#')[-6:])
            if kind in ('backgd', 'check', 'label') and (el.get('bgimage') or el.get('checkedimg')):
                img = el.get('checkedimg') if name in self.checked and el.get('checkedimg') else el.get('bgimage')
                if img:
                    self.blit(img, box)
            elif kind == 'button' and el.get('imgnor'):
                self.blit(el['imgnor'], box)
            elif kind == 'imgview' and el.get('imgurl'):
                self.blit(el['imgurl'], box)
            elif kind == 'slider':
                value = el.get('value', 50) / el.get('max', 100)
                track = self.image(el['bgimage'])
                if track:
                    self.canvas.alpha_composite(track.resize((w, track.height)), (box[0], box[1] + (h - track.height) // 2))
                fill = self.image(el.get('indicatorimg', ''))
                if fill:
                    part = fill.resize((w, fill.height)).crop((0, 0, int(w * value), fill.height))
                    self.canvas.alpha_composite(part, (box[0], box[1] + (h - fill.height) // 2))
                knob = self.image(el['knobimg'])
                if knob:
                    self.canvas.alpha_composite(knob, (max(box[0] + int(w * value) - knob.width // 2, 0), box[1] + (h - knob.height) // 2))
            if kind in ('label', 'button') and (el.get('txtkey') or el.get('text') or name in self.texts):
                self.text(el, box)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('appres')
    parser.add_argument('out')
    parser.add_argument('layouts')
    parser.add_argument('--page', type=int, default=0)
    parser.add_argument('--lang', default='English')
    parser.add_argument('--dot-index', type=int, default=0)
    parser.add_argument('--checked', default='')
    parser.add_argument('--hide', default='')
    parser.add_argument('--set', action='append', default=[], help='name=text for labels the code fills in')
    args = parser.parse_args()
    renderer = Renderer(args.appres, args.lang, args.page, args.dot_index,
                        [n for n in args.checked.split(',') if n], [n for n in args.hide.split(',') if n], dict(v.split('=', 1) for v in args.set))
    for layout in args.layouts.split(','):
        name, _, at = layout.partition('@')
        renderer.draw_layout(name, tuple(int(v) for v in at.split(':')) if at else (0, 0))
    renderer.canvas.convert('RGB').save(args.out)
    for line in sorted(renderer.mismatches):
        print('size mismatch:', line, file=sys.stderr)


if __name__ == '__main__':
    main()
