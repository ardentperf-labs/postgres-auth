"""Regenerate the poster's scalable lettering with pip install 'fonttools[woff]'."""

from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

assets = Path(__file__).resolve().parents[1] / "docs/assets"


def lettering(text, face, weight, spacing, x, baseline, width, cap):
    font = instantiateVariableFont(TTFont(assets / f"{face}.woff2"), {"wght": weight})
    glyphs = font.getGlyphSet()
    names = [font.getBestCmap()[ord(c)] for c in text]
    advance = sum(glyphs[n].width + spacing for n in names) - spacing
    scale = width / advance
    path = SVGPathPen(glyphs, ntos=lambda n: f"{n:.1f}".removesuffix(".0"))
    for name in names:
        pen = TransformPen(
            path, (scale, 0, 0, -cap / font["OS/2"].sCapHeight, x, baseline)
        )
        glyphs[name].draw(pen)
        x += scale * (glyphs[name].width + spacing)
    return f'<path d="{path.getCommands()}"/>'


def svg(file, title, width, height, elements):
    (assets / file).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">\n'
        f"<title>{title}</title>\n" + "\n".join(elements) + "\n</svg>\n"
    )


def star(x, y, size):
    return f'<path transform="translate({x} {y}) scale({size})" d="M0-1Q.08-.1.78 0Q.08.1 0 1Q-.08.1-.78 0Q-.08-.1 0-1Z"/>'


svg(
    "title.svg",
    "A Field Guide to Postgres Auth",
    800,
    444,
    [
        lettering("A FIELD GUIDE TO", "dm-sans", 630, 180, 171, 43, 458, 26),
        '<path d="M10 30L115 28V32ZM790 30L685 28V32Z"/>',
        star(135, 30, 17),
        star(665, 30, 17),
        lettering("POSTGRES", "source-serif-4", 620, 24, 3, 205, 794, 121),
        lettering("AUTH", "source-serif-4", 665, 24, 96, 392, 608, 152),
        '<path d="M14 316L74 314V318ZM786 316L726 314V318Z"/>',
        star(78, 316, 19),
        star(722, 316, 19),
        '<path d="M116 430L366 428V432ZM684 430L434 428V432ZM387 430L400 417L413 430L400 443Z"/>',
        star(372, 430, 6),
        star(428, 430, 6),
    ],
)
svg(
    "billing.svg",
    "Cloud IAM · Vault · OpenBao · SPIFFE",
    1054,
    54,
    [
        lettering("CLOUD IAM", "dm-sans", 650, 100, 4, 44, 264, 34),
        '<circle cx="308" cy="27" r="6"/>',
        lettering("VAULT", "dm-sans", 650, 100, 348, 44, 156, 34),
        '<circle cx="544" cy="27" r="6"/>',
        lettering("OPENBAO", "dm-sans", 650, 100, 584, 44, 230, 34),
        '<circle cx="854" cy="27" r="6"/>',
        lettering("SPIFFE", "dm-sans", 650, 100, 894, 44, 156, 34),
    ],
)
