"""Drawing helpers: text becomes outlines, because GitHub does not load fonts inside SVG images."""
from pathlib import Path

import uharfbuzz as hb

CARD = "#1f2329"
CREAM = "#dcdad3"
INK = "#121417"
PAPER = "#f4f3ef"
MUTED = "#b1b4b8"
GREEN = "#5fd35a"

_face = hb.Face(hb.Blob.from_file_path(str(Path(__file__).with_name("Geist-Medium.ttf"))))
_font = hb.Font(_face)


def text(x, y, size, value, fill, tracking=0.0, anchor="start"):
    """Return a <path> with `value` set on the baseline at (x, y). Tracking is in em."""
    buffer = hb.Buffer()
    buffer.add_str(value)
    buffer.guess_segment_properties()
    hb.shape(_font, buffer)
    scale = size / _face.upem
    advances = [p.x_advance * scale + tracking * size for p in buffer.glyph_positions]
    if anchor == "end":
        x -= sum(advances)
    elif anchor == "middle":
        x -= sum(advances) / 2

    out = []
    pen = hb.DrawFuncs()

    def points(*coords):
        pairs = zip(coords[::2], coords[1::2])
        return " ".join(f"{x + px * scale:.1f} {y - py * scale:.1f}" for px, py in pairs)

    pen.set_move_to_func(lambda px, py, _: out.append("M" + points(px, py)))
    pen.set_line_to_func(lambda px, py, _: out.append("L" + points(px, py)))
    pen.set_quadratic_to_func(lambda ax, ay, px, py, _: out.append("Q" + points(ax, ay, px, py)))
    pen.set_cubic_to_func(lambda *a: out.append("C" + points(*a[:6])))
    pen.set_close_path_func(lambda _: out.append("Z"))
    for info, advance in zip(buffer.glyph_infos, advances):
        _font.draw_glyph(info.codepoint, pen, None)
        x += advance
    return f'<path fill="{fill}" d="{"".join(out)}"/>'


def card(width, height, title, body, ground=CARD, style=""):
    style = f"\n  <style>{style}</style>" if style else ""
    body = "\n  ".join(body)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">
  <title id="title">{title}</title>{style}
  <rect x="5" y="5" width="{width - 10}" height="{height - 10}" rx="18" fill="{ground}"/>
  {body}
</svg>
"""
