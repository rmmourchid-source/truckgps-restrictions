#!/usr/bin/env python3
"""
Converts the official DGT fixed-radar list (DATEX II XML) into a small JSON
file for TruckGPS: radars/es.json

Source: DGT National Access Point, "Radares fijos DGT"
https://nap.dgt.es/datex2/dgt/PredefinedLocationsPublication/radares/content.xml
Licence: Creative Commons Attribution (source: DGT). Not Catalonia / Basque Country.

usage: python3 dgt_radars.py content.xml radars/es.json
"""
import json
import re
import sys

P = r"(?:\w+:)?"  # namespace prefix (e.g. "_0:"), optional


def coords(block):
    m = re.search(rf"<{P}latitude>\s*([-\d.]+)\s*</{P}latitude>\s*<{P}longitude>\s*([-\d.]+)\s*</{P}longitude>", block)
    return (round(float(m.group(1)), 6), round(float(m.group(2)), 6)) if m else None


def tag(block, name):
    m = re.search(rf"<{P}{name}>\s*([^<]*?)\s*</{P}{name}>", block)
    return m.group(1) if m else ""


def main(src, dst):
    xml = open(src, encoding="utf-8").read()
    published = tag(xml, "publicationTime")
    starts = [m.start() for m in re.finditer(rf"<{P}predefinedLocation id=\"", xml)]
    fixed, sections = [], []
    for i, pos in enumerate(starts):
        block = xml[pos: starts[i + 1] if i + 1 < len(starts) else len(xml)]
        ident = re.match(rf"<{P}predefinedLocation id=\"([^\"]*)\"", block).group(1)
        road = tag(block, "roadNumber")
        direction = tag(block, "directionRelative")[:1]  # p / n / ""
        if re.search(rf"<{P}from\b", block) and re.search(rf"<{P}to\b", block):
            a = coords(block[re.search(rf"<{P}from\b", block).start():])
            b = coords(block[re.search(rf"<{P}to\b", block).start():])
            if a and b:
                sections.append([a[0], a[1], b[0], b[1], road, direction])
        else:
            c = coords(block)
            if c:
                fixed.append([c[0], c[1], road, direction])
    out = {
        "source": "DGT (Dirección General de Tráfico), CC BY",
        "published": published,
        "fixed": fixed,
        "sections": sections,
    }
    if len(fixed) < 100:
        sys.exit(f"only {len(fixed)} fixed radars found, refusing to write")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(fixed)} fixed radars, {len(sections)} sections, published {published}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
