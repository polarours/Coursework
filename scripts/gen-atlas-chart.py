#!/usr/bin/env python3
"""Generate the star chart behind the cover.

Each university is a constellation; one star per capstone, its magnitude
proportional to the number of lines in the reference solution. Fourteen
constellations, thirty-four stars. Positions are derived from a seeded RNG so
the chart is identical on every build.

Run: python3 scripts/gen-atlas-chart.py
"""
import math
import pathlib
import random
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROBLEMS = ROOT / "problems"
OUT = ROOT / "book" / "assets" / "atlas-chart.svg"

EXTS = {".py", ".go", ".h", ".hpp", ".cpp", ".cc", ".java", ".js", ".c"}

LABELS = {
    "mit": "MIT", "stanford": "Stanford", "berkeley": "Berkeley", "cmu": "CMU",
    "princeton": "Princeton", "gatech": "GEORGIA TECH", "cornell": "Cornell",
    "umd": "UMD", "amirkabir": "Amirkabir", "fordham": "Fordham",
    "uci": "UC Irvine", "ccny": "CCNY", "clemson": "Clemson", "ucsc": "UC Santa Cruz",
}


def loc(d: pathlib.Path) -> int:
    sol = d / "solution"
    n = 0
    if sol.exists():
        for p in sol.rglob("*"):
            if p.is_file() and p.suffix in EXTS:
                n += len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
    if n == 0:
        for p in d.glob("*"):
            if p.is_file() and p.suffix in EXTS:
                n += len(p.read_text(encoding="utf-8", errors="ignore").splitlines())
    return n


def build(with_labels: bool) -> str:
    groups: dict[str, list[tuple[str, int]]] = {}
    for f in sorted(PROBLEMS.glob("*/README.md")):
        t = f.read_text(encoding="utf-8", errors="ignore")
        m = re.search(r"universities/([a-z]+)\.html", t)
        slug = m.group(1) if m else "other"
        groups.setdefault(slug, []).append((f.parent.name, loc(f.parent)))

    W, H = 1440, 860
    cx0, cy0 = W / 2, H / 2
    rx, ry = 505, 320

    rng = random.Random(1987)
    slugs = sorted(groups)
    n = len(slugs)

    stars = []   # (x, y, r, name)
    lines = []
    labels = []

    for i, slug in enumerate(slugs):
        a = -math.pi / 2 + i * 2 * math.pi / n + rng.uniform(-0.05, 0.05)
        gx = cx0 + rx * math.cos(a) + rng.uniform(-20, 20)
        gy = cy0 + ry * math.sin(a) + rng.uniform(-16, 16)
        items = groups[slug]
        spread = 18 + 11 * math.sqrt(len(items)) * 1.6
        pts = []
        for j, (name, lines_of_code) in enumerate(items):
            ang = j * (2 * math.pi / len(items)) + rng.uniform(-0.35, 0.35)
            dist = spread * (0.35 + 0.65 * rng.random())
            x = gx + dist * math.cos(ang)
            y = gy + dist * math.sin(ang)
            r = 2.3 + 3.9 * math.sqrt(max(lines_of_code, 1) / 300)
            r = min(r, 7.2)
            pts.append((x, y))
            stars.append((x, y, r, name))
        for p in pts[1:]:
            lines.append((pts[0], p))
        if len(pts) > 2:
            lines.append((pts[1], pts[-1]))
        lx = cx0 + (rx + 78) * math.cos(a)
        ly = cy0 + (ry + 66) * math.sin(a) + (6 if math.sin(a) > 0 else 0)
        labels.append((lx, ly, LABELS.get(slug, slug.upper())))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
        f'aria-label="A star chart of 34 capstone projects grouped into 14 university constellations">',
        '<defs>',
        '<radialGradient id="glow" cx="50%" cy="50%" r="50%">',
        '<stop offset="0" stop-color="#3ee0c8" stop-opacity="0.55"/>',
        '<stop offset="1" stop-color="#3ee0c8" stop-opacity="0"/>',
        '</radialGradient>',
        '</defs>',
        # faint polar rings give the plate its chart-paper feel
        '<g fill="none" stroke="#5b7a9d" stroke-opacity="0.28" stroke-width="1">',
        f'<ellipse cx="{cx0}" cy="{cy0}" rx="{rx}" ry="{ry}"/>',
        f'<ellipse cx="{cx0}" cy="{cy0}" rx="{rx*0.62:.0f}" ry="{ry*0.62:.0f}" stroke-dasharray="2 6"/>',
        '</g>',
    ]

    # constellation lines
    parts.append('<g stroke="#3ee0c8" stroke-opacity="0.55" stroke-width="1.1">')
    for (x1, y1), (x2, y2) in lines:
        parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>')
    parts.append('</g>')

    # stars — a soft teal halo then the star itself
    for x, y, r, name in stars:
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r*3:.1f}" fill="url(#glow)" opacity="{0.16 + r/70:.2f}">'
            f'<title>{name}</title></circle>'
        )
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="#f4f9ff" opacity="1">'
            f'<title>{name}</title></circle>'
        )

    # university labels
    parts.append('<g font-family="JetBrains Mono, DejaVu Sans Mono, monospace" font-size="11" '
                 'letter-spacing="2.2" fill="#b3c7db" fill-opacity="0.95" text-anchor="middle" '
                 'paint-order="stroke" stroke="#0b1626" stroke-width="4" stroke-opacity="0.9">')
    for x, y, label in labels:
        parts.append(f'<text x="{x:.0f}" y="{y:.0f}">{label}</text>')
    parts.append('</g>')
    parts.append('</svg>')
    if not with_labels:
        # drop the label group (it is the last group appended)
        cut = next(i for i, p in enumerate(parts) if p.startswith('<g font-family="JetBrains'))
        parts = parts[:cut] + ['</svg>']
    return "\n".join(parts)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    svg = build(with_labels=True)
    OUT.write_text(svg, encoding="utf-8")
    narrow = OUT.with_name("atlas-chart-narrow.svg")
    narrow.write_text(build(with_labels=False), encoding="utf-8")
    print(f"wrote {OUT} and {narrow.name}: {svg.count('<circle')} circles, {svg.count('<line')} lines")


if __name__ == "__main__":
    main()
