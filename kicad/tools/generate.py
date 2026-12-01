#!/usr/bin/env python3
"""Regenerate the single-sheet KiCad 7 project using the installed symbol libraries."""
import json
import re
import uuid
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHARE = Path("/usr/share/kicad")
NAME = "quiz-buzzer"
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "urn:quiz-buzzer:kicad:schematic")
SHEET = str(uuid.uuid5(NAMESPACE, "sheet"))
DIP = "Package_DIP:DIP-14_W7.62mm"
AXIAL = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
DISC = "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
RADIAL = "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm"
symbols = {}
items = []


@cache
def library(name):
    return (SHARE / "symbols" / f"{name}.kicad_sym").read_text()


def definition(lib, name):
    match = re.search(r'^  \(symbol "' + re.escape(name) + r'".*?^  \)$',
                      library(lib), re.M | re.S)
    if not match:
        raise ValueError(f"Missing library symbol {lib}:{name}")
    return match[0]


def embed(lib_id):
    if lib_id in symbols:
        return symbols[lib_id]
    lib, name = lib_id.split(":")
    body = definition(lib, name)
    parent = re.search(r'\(extends "([^"]+)"\)', body)
    if parent:
        # KiCad caches the resolved symbol, including the original gate graphics.
        base = definition(lib, parent[1])
        prop_re = r'^    \(property "([^"]+)"[^\n]*\n.*?^    \)\n'
        props = dict((m[1], m[0]) for m in re.finditer(prop_re, base, re.M | re.S))
        props.update((m[1], m[0]) for m in re.finditer(prop_re, body, re.M | re.S))
        base_head, graphics = base.split('    (symbol "', 1)
        head = base_head[:base_head.index("    (property")]
        body = head + "".join(props.values()) + '    (symbol "' + graphics
        body = body.replace('(symbol "' + parent[1], '(symbol "' + name)
    body = body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)
    symbols[lib_id] = body
    return body


def pins(body, unit):
    for sub in re.finditer(r'^    \(symbol "[^"\n]*_(\d+)_(\d+)"(.*?)^    \)$',
                           body, re.M | re.S):
        if int(sub[1]) not in (0, unit) or int(sub[2]) not in (0, 1):
            continue
        for pin in re.finditer(r'\(pin \w+ \w+ \(at ([\d.-]+) ([\d.-]+) (\d+)\).*?'
                               r'\(number "(\d+)"', sub[3], re.S):
            yield int(pin[4]), float(pin[1]), float(pin[2]), int(pin[3])


def uid(key):
    return str(uuid.uuid5(NAMESPACE, key))


def point(x, y):
    return f"{x:.4f} {y:.4f}"


def snap(x):
    return round(x / 1.27) * 1.27


def wire(a, b):
    items.append(f'(wire (pts (xy {point(*a)}) (xy {point(*b)})) '
                 f'(stroke (width 0) (type default)) (uuid {uid(f"wire {a} {b}")}))')


def stub(net, x, y, angle, key):
    if net is None:
        items.append(f'(no_connect (at {point(x,y)}) (uuid {uid("NC "+key)}))')
        return
    dx, dy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[angle]
    length = 3.81 if dy else max(7.62, snap(len(net) * 1.27 + 2.54))
    end = (x + length * dx, y + length * dy)
    wire((x, y), end)
    rotation, align = (180, "right") if dx == 1 else (0, "left")
    items.append(f'(label "{net}" (at {point(*end)} {rotation}) '
                 f'(effects (font (size 1.27 1.27)) (justify {align} bottom)) '
                 f'(uuid {uid("label "+key)}))')


def place(lib, ref, value, fp, x, y, nets=(), unit=1, fields=None):
    x, y = snap(x), snap(y)
    body = embed(lib)
    key = f"{ref}.{unit}"
    is_power = ref.startswith("#")
    if fields is None:
        fields = ((0, -6.35), (0, 6.35))
    data = re.search(r'\(property "Datasheet" "([^"]*)"', body)[1]
    # The LS gate supplies graphics only. Its LS-family datasheet is inappropriate.
    if value == "74HC08":
        data = "https://www.ti.com/lit/ds/symlink/sn74hc08.pdf"
    props = [("Reference", ref, fields[0], is_power), ("Value", value, fields[1], False),
             ("Footprint", fp, (0, 0), True), ("Datasheet", data, (0, 0), True)]
    records = []
    for name, content, (ox, oy), hidden in props:
        records.append(f'(property "{name}" {json.dumps(content, ensure_ascii=False)} '
                       f'(at {point(x+ox,y+oy)} 0) (effects (font (size 1.27 1.27))'
                       + (' hide' if hidden else '') + '))')
    for num, px, py, angle in pins(body, unit):
        records.append(f'(pin "{num}" (uuid {uid(f"{key}:{num}")}))')
        if not is_power:
            stub(nets[num-1], x+px, y-py, angle, f"{ref}:{num}")
    records.append(f'(instances (project "{NAME}" (path "/{SHEET}" '
                   f'(reference "{ref}") (unit {unit}))))')
    items.append(f'(symbol (lib_id "{lib}") (at {point(x,y)} 0) (unit {unit}) '
                 f'(in_bom yes) (on_board yes) (dnp no) (uuid {uid(key)})\n    '
                 + "\n    ".join(records) + ')')


def note(s, x, y, size, bold=False):
    weight = " bold" if bold else ""
    items.append(f'(text "{s}" (at {point(x,y)} 0) (effects (font (size {size} {size})'
                 f'{weight}) (justify left)) (uuid {uid("note "+s)}))')


def section(title, x, y, end):
    note(title, x, y, 2.1, True)
    items.append(f'(polyline (pts (xy {point(x,y+3)}) (xy {point(end,y+3)})) '
                 f'(stroke (width 0.25) (type default)) (fill (type none)) '
                 f'(uuid {uid("rule "+title)}))')


# Pin index is DIP pin number minus one. None denotes an unused output.
IC = {
    "U1": ("74HC14", ["L2", "nL2", "P1", "nP1", "L1", "nL1", "GND",
                     "CLK", "OSC", None, "GND", None, "GND", "+5V"]),
    "U2": ("74HC08", ["P1", "nL2", "S1", "P2", "nP1", "P2_NOT_P1", "GND",
                      "S2", "P2_NOT_P1", "nL1", "LED1_DRV", "L1", "CLK", "+5V"]),
    "U3": ("74HC08", ["L2", "CLK", "LED2_DRV", "GND", "GND", None, "GND",
                      None, "GND", "GND", None, "GND", "GND", "+5V"]),
    "U4": ("74HC02", ["L1", "RESET", "nQ1", "nQ1", "S1", "L1", "GND",
                      "RESET", "nQ2", "L2", "S2", "L2", "nQ2", "+5V"])
}


def gate(ref, unit, x, y, fields=None):
    value, nets = IC[ref]
    part = value
    if value == "74HC08" and '\n  (symbol "74HC08"' not in library("74xx"):
        part = "74LS08"
    place("74xx:" + part, ref, value, DIP, x, y, nets, unit, fields)


def vertical(part, ref, value, fp, x, y, top, bottom):
    place("Device:"+part, ref, value, fp, x, y, [top, bottom],
          fields=((8.0, -1.5), (8.0, 1.5)))


def draw():
    note("Two-player quiz buzzer", 18, 19, 4.3, True)
    note("5 V CMOS   /   First-press lockout and blinking winner indicators", 18, 26, 1.65)
    section("Player inputs and reset", 18, 36, 137)
    section("Input inversion", 147, 36, 266)
    section("Winner selection", 276, 36, 401)
    for i, (net, y) in enumerate(zip(("P1", "P2", "RESET"), (53, 75, 97)), 1):
        place("Switch:SW_Push", f"SW{i}", "Tactile push button",
              "Button_Switch_THT:SW_PUSH_6mm", 51, y, ["+5V", net])
        vertical("R", f"R{i}", "10 kΩ", AXIAL, 101, y, net, "GND")
        gate("U1", i, 206, y)
        gate("U2", i, 339, y)

    section("Winner latches", 18, 112, 137)
    section("Blink oscillator", 147, 112, 266)
    section("Winner indicators", 276, 112, 401)
    for unit, (x, y) in enumerate(((48, 134), (106, 134), (48, 159), (106, 159)), 1):
        gate("U4", unit, x, y)
    gate("U1", 4, 173, 145)
    vertical("R", "R4", "100 kΩ", AXIAL, 211, 145, "CLK", "OSC")
    vertical("C_Polarized", "C6", "4.7 µF", RADIAL, 246, 145, "OSC", "GND")
    note("Nominal blink rate: about 2.5 Hz", 147, 168, 1.45)
    note("Press RESET once after power-up.", 18, 171, 1.45)
    note("Near-simultaneous presses can latch both players.", 18, 175, 1.45)
    for i, (ref, unit, y, color) in enumerate(
            (("U2", 4, 134, "Red LED"), ("U3", 1, 159, "Blue LED")), 1):
        gate(ref, unit, 300, y)
        vertical("R", f"R{i+4}", "1 kΩ", AXIAL, 343, y, f"LED{i}_DRV", f"D{i}_A")
        place("Device:LED", f"D{i}", color, "LED_THT:LED_D5.0mm", 383, y,
              ["GND", f"D{i}_A"])

    section("Power input", 18, 184, 77)
    section("IC supply and decoupling", 85, 184, 266)
    section("Unused gates", 276, 184, 401)
    place("Connector:Conn_01x02_Pin", "J1", "2-pin header",
          "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
          27, 209, ["+5V", "GND"])
    vertical("C_Polarized", "C5", "10 µF", RADIAL, 58, 209, "+5V", "GND")
    for i, (net, x) in enumerate((("+5V", 34), ("GND", 63)), 1):
        # A local label joins each global power symbol and its source flag.
        x, y = snap(x), snap(238)
        ox = x - 12.7
        place("power:"+net, f"#PWR0{i}", net, "", ox, y,
              fields=((0, 0), (0, -4.5 if net == "+5V" else 4.5)))
        place("power:PWR_FLAG", f"#FLG0{i}", "PWR_FLAG", "", x, y,
              fields=((0, 0), (0, -4.5)))
        mid = (x-6.35, y)
        wire((ox, y), mid)
        wire(mid, (x, y))
        items.append(f'(label "{net}" (at {point(*mid)} 0) '
                     f'(effects (font (size 1.27 1.27)) (justify left bottom)) '
                     f'(uuid {uid("rail "+net)}))')
    for i, x in enumerate((98, 143, 188, 233), 1):
        gate(f"U{i}", 7 if i == 1 else 5, x, 219, ((-0.5,-23), (-0.5,-20)))
        vertical("C", f"C{i}", "100 nF", DISC, x+18, 219, "+5V", "GND")
    for unit, y in ((5, 207), (6, 231)):
        gate("U1", unit, 305, y)
    for unit, y in ((2, 201), (3, 222), (4, 243)):
        gate("U3", unit, 366, y)


def main():
    draw()
    title = '(title_block (title "Two-player quiz buzzer") (rev "1") (comment 1 "5 V  |  Through-hole 74HC logic"))'
    content = [f'(kicad_sch (version 20230121) (generator eeschema) (uuid {SHEET})',
               '(paper "A3")', title, '(lib_symbols', *symbols.values(), ')',
               *items, '(sheet_instances (path "/" (page "1")))', ')']
    (ROOT / f"{NAME}.kicad_sch").write_text("\n".join(content) + "\n")
    project = json.loads((SHARE / "template/kicad.kicad_pro").read_text())
    project["meta"]["filename"] = f"{NAME}.kicad_pro"
    project["sheets"] = [[SHEET, "Root"]]
    (ROOT / f"{NAME}.kicad_pro").write_text(json.dumps(project, indent=2) + "\n")


if __name__ == "__main__":
    main()
