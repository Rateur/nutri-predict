"""Génère le logo NutriPredict et ses déclinaisons (SVG) depuis une seule définition.

Le symbole : des pesées dispersées (points) que la courbe apaise jusqu'à se poser en feuille,
ce que fait le filtre de Kalman. Le mot est converti en tracés depuis Schibsted Grotesk (SIL OFL),
avec le crénage de la police : le logo s'affiche à l'identique sans la police installée.

Lancement (une fois, outils de génération seulement) :
    pip install fonttools uharfbuzz
    python docs/brand/build_brand.py path/to/SchibstedGrotesk[wght].ttf
"""
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parent

# Palette « Persil & jaune d'œuf » (docs/brand/README.md)
INK, GREEN_600, GREEN_700, GREEN_300, GREEN_50, YOLK = "#13221A", "#2B7534", "#205C29", "#9CCB93", "#F3F8F1", "#F2B33D"

# Symbole sur une grille de 32 × 32 : une feuille pleine, sa nervure découpée en creux part ondulée (le bruit
# des pesées) et devient droite (la tendance) ; un point jaune d'œuf au bout marque la valeur trouvée.
LEAF = "M3.5 28.5C3 15 12 4.5 28.5 3.5C27.5 20 17 29 3.5 28.5Z"
RIB = "M6.8 25.2C8.2 20.6 10.9 24.6 12.2 20.2C13.5 15.8 16.2 19.6 17.4 15.4L21.6 10.4"
SEED = (23.4, 8.4)


def mark(leaf: str, seed: str | None, uid: str, rib_width: float = 2.4) -> str:
    """Feuille avec nervure en creux (masque : fonctionne sur tout fond) ; graine facultative."""
    out = (f'<mask id="r{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="32" height="32">'
           f'<rect width="32" height="32" fill="#fff"/>'
           f'<path d="{RIB}" fill="none" stroke="#000" stroke-width="{rib_width}"'
           f' stroke-linecap="round" stroke-linejoin="round"/>'
           f'</mask><path d="{LEAF}" fill="{leaf}" mask="url(#r{uid})"/>')
    if seed:
        out += f'<circle cx="{SEED[0]}" cy="{SEED[1]}" r="2.7" fill="{seed}"/>'
    return out


def wordmark(font_path: str, text: str = "NutriPredict", weight: int = 800, tracking: float = -0.035):
    """Tracés du mot, origine en haut à gauche, hauteur en unités de la police ; renvoie (path, largeur, capitale)."""
    font = instantiateVariableFont(TTFont(font_path), {"wght": weight})
    upem = font["head"].unitsPerEm
    blob = hb.Blob.from_file_path(font_path)
    hb_font = hb.Font(hb.Face(blob))
    hb_font.set_variations({"wght": weight})
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, {"kern": True, "liga": True})
    glyphs, cap = font.getGlyphSet(), font["OS/2"].sCapHeight
    order, pen, x = font.getGlyphOrder(), SVGPathPen(glyphs), 0  # le jeu de glyphes résout les composants (ex. « i »)
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions, strict=True):
        name = order[info.codepoint]
        glyphs[name].draw(TransformPen(pen, (1, 0, 0, -1, x + pos.x_offset, cap)))  # y vers le bas, capitale en 0
        x += pos.x_advance + tracking * upem
    return pen.getCommands(), x - tracking * upem, cap


def svg(view_w: float, view_h: float, body: str, title: str, extra: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view_w:g} {view_h:g}" role="img" aria-label="{title}"'
            f'{extra}><title>{title}</title>{body}</svg>\n')


def main(font_path: str) -> None:
    # 1. Symbole seul, couleurs de marque
    (OUT / "logo-mark.svg").write_text(svg(32, 32, mark(GREEN_600, YOLK, "m"), "NutriPredict"), encoding="utf-8")

    # 2. Icône carrée (application, réseaux) : feuille claire sur vert-700, graine jaune d'œuf
    icon = (f'<rect width="32" height="32" rx="7" fill="{GREEN_700}"/>'
            f'<g transform="translate(5.4 5.4) scale(0.66)">{mark(GREEN_50, YOLK, "s")}</g>')
    (OUT / "logo-square.svg").write_text(svg(32, 32, icon, "NutriPredict"), encoding="utf-8")

    # 3. Favicon : feuille seule, nervure plus large pour rester lisible à 16 px, version sombre automatique
    fav = (f'<style>.l{{fill:{GREEN_600}}}@media (prefers-color-scheme:dark){{.l{{fill:{GREEN_300}}}}}</style>'
           + mark("currentColor", None, "f", rib_width=3.2).replace('fill="currentColor"', 'class="l"'))
    (OUT / "favicon.svg").write_text(svg(32, 32, fav, "NutriPredict"), encoding="utf-8")

    # 4. Logotype horizontal : symbole + mot, le symbole fait 1,5 fois la hauteur des capitales
    path, width, cap = wordmark(font_path)
    scale = 40 / cap                      # capitales à 40 unités
    mark_size, gap = 60, 16
    total_w, total_h = mark_size + gap + width * scale, mark_size
    def lockup(symbol: str, ink: str) -> str:
        return (f'<g transform="scale({mark_size / 32:g})">{symbol}</g>'
                f'<g transform="translate({mark_size + gap:g} {(mark_size - 40) / 2 + 3:g}) scale({scale:.5f})">'
                f'<path d="{path}" fill="{ink}"/></g>')

    (OUT / "logo-horizontal.svg").write_text(
        svg(total_w, total_h, lockup(mark(GREEN_600, YOLK, "h"), INK), "NutriPredict"), encoding="utf-8")
    (OUT / "logo-horizontal-dark.svg").write_text(  # pour fond vert-900 ou sombre
        svg(total_w, total_h, lockup(mark(GREEN_300, YOLK, "d"), GREEN_50), "NutriPredict"), encoding="utf-8")
    print(f"logotype {total_w:.0f} × {total_h:.0f}")


if __name__ == "__main__":
    main(sys.argv[1])
