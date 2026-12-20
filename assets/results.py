"""Build the two fallback glyphs for browsers without an emoji font."""

from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

shapes = {
    ".notdef": [],
    "check": [
        [
            (40, 700),
            (40, -20),
            (110, -90),
            (890, -90),
            (960, -20),
            (960, 700),
            (890, 770),
            (110, 770),
        ],
        [(160, 310), (265, 410), (430, 245), (745, 590), (850, 490), (435, 40)],
    ],
    "cross": [
        [
            (495, 465),
            (220, 740),
            (90, 610),
            (365, 335),
            (90, 60),
            (220, -70),
            (495, 205),
            (770, -70),
            (900, 60),
            (625, 335),
            (900, 610),
            (770, 740),
        ],
    ],
}
glyphs = {}
for name, contours in shapes.items():
    pen = TTGlyphPen(None)
    for start, *points in contours:
        pen.moveTo(start)
        for point in points:
            pen.lineTo(point)
        pen.closePath()
    glyphs[name] = pen.glyph()

font = FontBuilder(1000, isTTF=True)
font.setupGlyphOrder(list(glyphs))
font.setupCharacterMap({0x2705: "check", 0x274C: "cross"})
font.setupGlyf(glyphs)
font.setupHorizontalMetrics(
    {name: (1000, getattr(g, "xMin", 0)) for name, g in glyphs.items()}
)
font.setupHorizontalHeader(ascent=840, descent=-160)
font.setupNameTable({"familyName": "Rotation Results", "styleName": "Regular"})
font.setupOS2(sTypoAscender=840, sTypoDescender=-160, usWinAscent=840, usWinDescent=160)
font.setupPost()
font.font.flavor = "woff2"
font.font.recalcTimestamp = False
font.font["head"].created = font.font["head"].modified = 3900000000
font.save(Path(__file__).resolve().parents[1] / "docs/assets/results.woff2")
