#!/usr/bin/env python3
"""Export the schematic using KiCad and compare every physical pin with DESIGN.md."""
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def expand(term):
    if re.fullmatch(r"[A-Z]+\d+\.\d+", term):
        return [term]
    if match := re.fullmatch(r"C(\d+)–C(\d+) ([+−]) side", term):
        pin = 1 if match[3] == "+" else 2
        return [f"C{i}.{pin}" for i in range(int(match[1]), int(match[2]) + 1)]
    if match := re.fullmatch(r"(D\d+) (anode|cathode)", term):
        return [f"{match[1]}.{2 if match[2] == 'anode' else 1}"]
    raise ValueError(f"Unrecognized DESIGN.md connection {term!r}")


def main():
    spec = (ROOT / "DESIGN.md").read_text()
    table = spec.split("| Net | Connections |\n|---|---|\n", 1)[1].split("\n\n", 1)[0]
    expected = {}
    for row in table.splitlines():
        name, terms = [s.strip() for s in row.strip("|").split("|")]
        if name in expected:
            raise ValueError(f"Duplicate net {name}")
        expected[name] = Counter(p for term in terms.split(", ") for p in expand(term))
    unused = re.search(r"Unused outputs \(([^)]+)\)", spec)[1]
    expected_nc = Counter(unused.split(", "))

    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "quiz-buzzer.xml"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
                        "-o", str(xml), str(ROOT / "quiz-buzzer.kicad_sch")], check=True)
        root = ET.parse(xml).getroot()
    components = {c.get("ref"): c for c in root.findall("./components/comp")}
    actual = {}
    actual_nc = Counter()
    for net in root.findall("./nets/net"):
        name = net.attrib["name"].removeprefix("/")
        nodes = net.findall("node")
        pins = Counter(n.attrib["ref"] + "." + n.attrib["pin"] for n in nodes)
        if name.startswith("unconnected-"):
            if len(nodes) != 1 or nodes[0].get("pintype") != "output+no_connect":
                raise ValueError(f"Expected a single flagged output on {name}: {pins}")
            actual_nc.update(pins)
        else:
            if name in actual:
                raise ValueError(f"Duplicate exported net {name}")
            actual[name] = pins
    problems = []
    for name in sorted(actual.keys() | expected.keys()):
        want = expected.get(name, Counter())
        have = actual.get(name, Counter())
        if want != have or name not in expected or name not in actual:
            problems.append(f"{name}: missing {dict(want-have)}, extra {dict(have-want)}")
    if actual_nc != expected_nc:
        problems.append(f"No-connects: expected {dict(expected_nc)}, found {dict(actual_nc)}")
    all_pins = expected_nc.copy()
    for pins in expected.values():
        all_pins.update(pins)
    if any(count != 1 for count in all_pins.values()):
        problems.append("A physical pin occurs more than once in the specification")
    refs = {p.split(".")[0] for p in all_pins}
    if refs != components.keys():
        problems.append(f"Component mismatch: {sorted(refs ^ components.keys())}")
    for ref, comp in components.items():
        if not comp.findtext("footprint"):
            problems.append(f"{ref}: missing footprint")
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"PASS: {len(actual)} exact nets; {sum(all_pins.values())-actual_nc.total()} "
          f"connected pins; {actual_nc.total()} isolated, flagged outputs; "
          f"{len(components)} components with footprints.")


if __name__ == "__main__":
    main()
