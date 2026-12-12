"""Make the Save button of Setting factory > Microphone setting reachable on the 800x480 panel.

Usage: python -I scripts/patch_ui_mic.py <ROOTFS extract dir>   (edits appres/layout/setting/fty_menu2_1*.json in place)

The page is 524x430 but btnSave sits at y=450 (clipped), so the gains can never be committed. Rows shrink from 40 to 34 px
(10 rows fit in 355 px) and the button moves to y=372, inside the page. Refuses to run unless the original text matches.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / 'appres' / 'layout' / 'setting'

EDITS = {
    'fty_menu2_1.json': [
        ('"pos": "275,450,120,52"', '"pos": "200,372,120,44"'),
        ('"pos": "277,455,116,40"', '"pos": "202,376,116,36"'),
        ('"pos": "0,10,669,415"', '"pos": "0,5,669,355"'),
        ('"rowspace": 2', '"rowspace": 1'),
    ],
    'fty_menu2_1_list_item.json': [
        ('"pos": "0,0,524,40",\n        "inffect"', '"pos": "0,0,524,34",\n        "inffect"'),
        ('"name": "backgd_1",\n        "pos": "0,0,524,40"', '"name": "backgd_1",\n        "pos": "0,0,524,34"'),
        ('"pos": "456,0,60,40"', '"pos": "456,0,60,34"'),
        ('"pos": "124,8,307,22"', '"pos": "124,6,307,22"'),
        ('"pos": "6,0,105,40"', '"pos": "6,0,105,34"'),
    ],
}

for name, edits in EDITS.items():
    path = root / name
    raw = path.read_bytes()
    text = raw.decode('utf-8')
    crlf = '\r\n' in text
    text = text.replace('\r\n', '\n')
    for old, new in edits:
        assert text.count(old) == 1, f'{name}: expected exactly one match for {old!r}, found {text.count(old)}'
        text = text.replace(old, new)
        print(f'{name}: {old!r} -> {new!r}')
    path.write_bytes((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))
