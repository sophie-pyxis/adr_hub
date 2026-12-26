"""Draw the opening scene: an observatory over a wall of card drawers, where decisions form constellations.

What it does: builds one scene for any canvas size from simple shapes, with quiet endless movement.
Who calls it: tools/build_docs.py for the page and the README.
What it returns: SVG shapes without the outer <svg> element.

    scene(width, height) -> sky -> constellations -> drawers -> dome and person -> one text of shapes
"""

# Lets annotations use modern forms on every supported version.
from __future__ import annotations

# A fixed seed puts every star in the same place in every build.
import random

# The palette of the scene: gold for replacements, mint for what is in force, paper for the cards.
GOLD, MINT, PAPER, NIGHT = "#facc15", "#6ee7b7", "#f4e9cf", "#070a14"

# Cards by place, as fractions of the canvas: x, y, tilt and light. The last of a chain is in force.
CHAINS: list[list[tuple[float, float, float, float]]] = [
    # The long chain rises over the dome.
    [(0.10, 0.40, -9, 0.45), (0.25, 0.22, 6, 0.55), (0.42, 0.33, -5, 0.65), (0.57, 0.14, 4, 1.0)],
    # The second one falls to the right.
    [(0.72, 0.27, -7, 0.5), (0.87, 0.12, 8, 0.6), (0.92, 0.38, -4, 1.0)],
]


# Colours that change over a distance need definitions before they are used.
def _definitions(width: float, height: float) -> str:
    """Return the gradients of the scene."""
    # userSpaceOnUse ties the sky to the canvas and not to each shape.
    return (
        # From deep night to a violet horizon.
        f'<defs><clipPath id="h-clip"><rect width="{width:g}" height="{height:g}" rx="14"/></clipPath>'
        # The clip above keeps halos inside the canvas.
        f'<linearGradient id="h-sky" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="{height:g}">'
        # Three stops are enough for a soft sky.
        f'<stop offset="0" stop-color="{NIGHT}"/><stop offset=".55" stop-color="#132144"/>'
        # The horizon is warmer, so the dome stands out.
        '<stop offset=".8" stop-color="#4a2f63"/></linearGradient>'
        # Light that fades from the centre, for nebulae and halos.
        f'<radialGradient id="h-mint"><stop stop-color="{MINT}" stop-opacity=".55"/>'
        # Zero at the edge, so no circle can be seen.
        f'<stop offset="1" stop-color="{MINT}" stop-opacity="0"/></radialGradient>'
        # A violet cloud behind the cards.
        '<radialGradient id="h-cloud"><stop stop-color="#7c5cd6" stop-opacity=".34"/>'
        # The same soft edge.
        '<stop offset="1" stop-color="#7c5cd6" stop-opacity="0"/></radialGradient>'
        # The beam from the dome is strong below and gone above.
        '<linearGradient id="h-beam" x1="0" y1="1" x2="0" y2="0"><stop stop-color="#ffe9a8" stop-opacity=".5"/>'
        # The end of the beam.
        '<stop offset="1" stop-color="#ffe9a8" stop-opacity="0"/></linearGradient></defs>'
    )


# Stars give depth, and a few of them change their light.
def _stars(width: float, height: float, draw: random.Random) -> str:
    """Return the background sky."""
    # Two soft clouds of light behind everything.
    shapes = [
        # The whole canvas is night.
        f'<rect width="{width:g}" height="{height:g}" rx="14" fill="url(#h-sky)"/>',
        # The large cloud crosses the middle.
        f'<ellipse cx="{width * 0.38:g}" cy="{height * 0.3:g}" rx="{width * 0.42:g}" ry="{height * 0.26:g}" fill="url(#h-cloud)"/>',
        # The small one sits behind the second chain.
        f'<ellipse cx="{width * 0.85:g}" cy="{height * 0.24:g}" rx="{width * 0.26:g}" ry="{height * 0.22:g}" fill="url(#h-cloud)"/>',
    ]
    # Enough stars for the size of the canvas.
    for index in range(int(width * height / 2600)):
        # Anywhere above the drawers.
        x, y = draw.uniform(6, width - 6), draw.uniform(6, height * 0.72)
        # Most stars are tiny.
        radius = draw.choice([0.6, 0.8, 0.8, 1.1, 1.6])
        # One in five twinkles, each one at its own moment.
        look = f' class="twinkle" style="animation-delay:-{draw.uniform(0, 4):.1f}s"' if index % 5 == 0 else ""
        # Slightly blue, as cold light.
        shapes.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="#dfe8ff" opacity=".8"{look}/>')
    # One text for the caller.
    return "".join(shapes)


# A card is a small sheet with a title, three lines of text and a seal.
def _card(x: float, y: float, size: float, tilt: float, light: float, delay: float) -> str:
    """Return one floating card; full light means that it is in force."""
    # Only the card in force has a halo and a mint seal.
    current = light == 1.0
    # The halo sits behind the paper and breathes with the twinkle class.
    halo = f'<circle class="twinkle" r="{size * 1.5:g}" fill="url(#h-mint)"/>' if current else ""
    # Lines of writing, without letters.
    text = "".join(
        # Each line is a little shorter than the one above.
        f'<rect x="{-size * 0.4:g}" y="{-size * 0.08 + n * size * 0.13:g}" width="{size * (0.62 - n * 0.12):g}" '
        # Grey ink on paper.
        f'height="{size * 0.05:g}" fill="#6b5f4a"/>'
        # Three lines fill the sheet.
        for n in range(3)
    )
    # Two groups: the outer one places the card, the inner one floats, because CSS would replace the place.
    return (
        # Place and tilt.
        f'<g transform="translate({x:.1f} {y:.1f}) rotate({tilt})"><g class="float" style="animation-delay:-{delay:g}s">'
        # Halo first, then a dark plate, so no line shines through old paper.
        f'{halo}<rect x="{-size / 2:g}" y="{-size * 0.34:g}" width="{size:g}" height="{size * 0.68:g}" rx="{size * 0.06:g}" fill="{NIGHT}"/>'
        # The paper with its light.
        f'<g opacity="{light}"><rect x="{-size / 2:g}" y="{-size * 0.34:g}" width="{size:g}" height="{size * 0.68:g}" '
        # A thin border separates the card from the sky.
        f'rx="{size * 0.06:g}" fill="{PAPER}" stroke="{MINT if current else "#8d7f63"}" stroke-width="{2 if current else 1}"/>'
        # The title is a thicker line.
        f'<rect x="{-size * 0.4:g}" y="{-size * 0.24:g}" width="{size * 0.5:g}" height="{size * 0.08:g}" fill="#3b3224"/>{text}'
        # The seal says approved; mint is the one that counts.
        f'<circle cx="{size * 0.33:g}" cy="{size * 0.17:g}" r="{size * 0.09:g}" fill="{"#0f9f6e" if current else "#a8564a"}"/>'
        # Close the light, the float and the place.
        "</g></g></g>"
    )


# The chains are the subject of the picture.
def _constellations(width: float, height: float) -> str:
    """Return the cards and the lines between them."""
    # Cards grow with the canvas.
    size = min(width, height) * 0.135
    # Lines go behind the cards.
    lines: list[str] = []
    # Cards go in front.
    cards: list[str] = []
    # Each chain is one story of replacements.
    for number, chain in enumerate(CHAINS):
        # From fractions to points.
        places = [(x * width, y * height) for x, y, _, _ in chain]
        # One path through all cards.
        path = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in places)
        # A wide pale line under a thin bright one looks like light.
        lines.append(f'<path d="{path}" fill="none" stroke="{GOLD}" stroke-opacity=".2" stroke-width="7"/>')
        # The bright line.
        lines.append(
            # Dots of light, so it looks like a constellation and not like a cable.
            f'<path d="{path}" fill="none" stroke="{GOLD}" stroke-width="1.6" stroke-dasharray="1 6" stroke-linecap="round"/>'
        )
        # Two sparks travel from the old card to the new one for ever.
        for half in (0, 1):
            # The second spark is half a journey behind.
            lines.append(
                # The class lets the motion switch hide it.
                f'<circle class="dot" r="3.4" fill="#fff3bf"><animateMotion dur="{11 + 3 * number}s" '
                # A negative start fills the line from the first moment.
                f'begin="-{half * (11 + 3 * number) / 2}s" repeatCount="indefinite" path="{path}"/></circle>'
            )
        # One card per place.
        for step, ((x, y), (_, _, tilt, light)) in enumerate(zip(places, chain, strict=True)):
            # Different delays, so the cards do not move like a machine.
            cards.append(_card(x, y, size, tilt, light, step * 1.3 + number))
    # Lines first, cards on top.
    return "".join([*lines, *cards])


# The archive: every past decision keeps its drawer.
def _drawers(width: float, top: float, height: float, draw: random.Random) -> str:
    """Return a wall of card drawers from `top` to the lower edge."""
    # The wood behind the drawers.
    shapes = [f'<rect y="{top:g}" width="{width:g}" height="{height - top:g}" fill="#1a1220"/>']
    # The wall has a ledge that catches the light.
    shapes.append(f'<rect y="{top - 5:g}" width="{width:g}" height="6" fill="#5b3c56"/>')
    # Drawers of about the same size on every canvas.
    columns, rows = round(width / 46), max(2, round((height - top) / 34))
    # The size of one drawer.
    wide, tall = width / columns, (height - top) / rows
    # Row by row.
    for index in range(columns * rows):
        # Place in the wall.
        x, y = index % columns * wide, top + index // columns * tall
        # A few drawers are open archives with light inside.
        lit = draw.random() < 0.13
        # Lit drawers change their light slowly.
        look = f' class="twinkle" style="animation-delay:-{draw.uniform(0, 4):.1f}s"' if lit else ""
        # The front of the drawer.
        shapes.append(
            # A small gap shows the wood.
            f'<rect x="{x + 2.5:.1f}" y="{y + 3:.1f}" width="{wide - 5:.1f}" height="{tall - 6:.1f}" rx="2.5" '
            # Gold light, or dark wood with a border.
            f'fill="{"#d9a441" if lit else "#2f2036"}" stroke="#4d3350"{look}/>'
        )
        # The label holder and the handle.
        shapes.append(
            # Paper label without letters.
            f'<rect x="{x + wide * 0.28:.1f}" y="{y + tall * 0.24:.1f}" width="{wide * 0.44:.1f}" height="{tall * 0.2:.1f}" fill="#cdbb95" opacity=".55"/>'
            # A brass handle in the middle of the drawer.
            f'<circle cx="{x + wide / 2:.1f}" cy="{y + tall * 0.68:.1f}" r="2.2" fill="#c99a4b"/>'
        )
    # One text for the caller.
    return "".join(shapes)


# The dome looks for the decision that counts, among all that ever counted.
def _dome(x: float, ground: float, size: float, target: tuple[float, float]) -> str:
    """Return the observatory, its beam of light and a person beside it."""
    # The end of the beam is as wide as a card.
    end_x, end_y = target
    # The opening of the dome, where the beam starts.
    slit_y = ground - size * 0.92
    # The beam goes behind the dome.
    beam = (
        # Two points at the slit and two around the card.
        f'<path class="twinkle" d="M{x - 5:.1f} {slit_y:.1f}L{end_x - size * 0.3:.1f} {end_y:.1f}'
        # The gradient makes it fade on the way up.
        f'L{end_x + size * 0.3:.1f} {end_y:.1f}L{x + 5:.1f} {slit_y:.1f}Z" fill="url(#h-beam)"/>'
    )
    # The round roof with ribs, on a low tower.
    building = (
        # The low tower carries the roof.
        f'<rect x="{x - size * 0.62:.1f}" y="{ground - size * 0.42:.1f}" width="{size * 1.24:.1f}" height="{size * 0.42:.1f}" fill="#221a33"/>'
        # The roof is half a circle.
        f'<path d="M{x - size * 0.7:.1f} {ground - size * 0.42:.1f}a{size * 0.7:.1f} {size * 0.62:.1f} 0 0 1 {size * 1.4:.1f} 0Z" fill="#3a2f57" stroke="#6d5a94"/>'
        # Two ribs give it a volume.
        f'<path d="M{x - size * 0.4:.1f} {ground - size * 0.42:.1f}Q{x - size * 0.36:.1f} {ground - size * 0.86:.1f} {x:.1f} {ground - size * 1.04:.1f}'
        # The second rib mirrors the first.
        f'Q{x + size * 0.36:.1f} {ground - size * 0.86:.1f} {x + size * 0.4:.1f} {ground - size * 0.42:.1f}" fill="none" stroke="#6d5a94"/>'
        # The open slit shows the light inside.
        f'<path d="M{x - size * 0.09:.1f} {ground - size * 0.42:.1f}L{x - size * 0.05:.1f} {ground - size * 1.03:.1f}h{size * 0.1:.1f}L{x + size * 0.09:.1f} {ground - size * 0.42:.1f}Z" fill="#ffe2a0"/>'
        # The telescope leaves the slit.
        f'<rect x="{x - size * 0.045:.1f}" y="{ground - size * 1.22:.1f}" width="{size * 0.09:.1f}" height="{size * 0.5:.1f}" rx="3" fill="#0f0c1a" stroke="#8a76b5"/>'
        # A warm door for the person.
        f'<path d="M{x - size * 0.1:.1f} {ground:.1f}v-{size * 0.2:.1f}a{size * 0.1:.1f} {size * 0.1:.1f} 0 0 1 {size * 0.2:.1f} 0v{size * 0.2:.1f}Z" fill="#ffcf7a"/>'
    )
    # The person stands to the left and holds a lantern.
    px, scale = x - size * 1.05, size * 0.3
    # Head, coat and light are enough to read a person.
    person = (
        # The light of the lantern on the ground.
        f'<circle class="twinkle" cx="{px + scale * 0.45:.1f}" cy="{ground - scale * 0.5:.1f}" r="{scale * 0.75:.1f}" fill="url(#h-mint)"/>'
        # A long coat makes a person out of one shape.
        f'<path d="M{px - scale * 0.26:.1f} {ground:.1f}L{px - scale * 0.14:.1f} {ground - scale * 0.78:.1f}h{scale * 0.28:.1f}L{px + scale * 0.26:.1f} {ground:.1f}Z" fill="#0d0a16" stroke="#8a76b5"/>'
        # The head is a plain circle, because the scene is seen from far away.
        f'<circle cx="{px:.1f}" cy="{ground - scale * 0.95:.1f}" r="{scale * 0.16:.1f}" fill="#0d0a16" stroke="#8a76b5"/>'
        # The arm holds the lantern away from the coat.
        f'<path d="M{px + scale * 0.1:.1f} {ground - scale * 0.62:.1f}L{px + scale * 0.45:.1f} {ground - scale * 0.55:.1f}" stroke="#8a76b5" stroke-width="2"/>'
        # The lantern has the colour of what is in force.
        f'<circle cx="{px + scale * 0.45:.1f}" cy="{ground - scale * 0.45:.1f}" r="{scale * 0.09:.1f}" fill="{MINT}"/>'
    )
    # Beam first, so the building covers its start.
    return beam + building + person


# The only public function of the module.
def scene(width: float, height: float) -> str:
    """Return the whole scene for a canvas of this size."""
    # The same seed gives the same sky in every build.
    draw = random.Random(42)
    # The wall of drawers takes the lowest quarter.
    ground = height * 0.76
    # The card in force of the first chain is the target of the telescope.
    x, y, _, _ = CHAINS[0][-1]
    # The dome is as large as the smaller side allows.
    size = min(width, height) * 0.24
    # From the back to the front.
    return "".join(
        # Each layer covers the ones before it.
        [
            _definitions(width, height),  # colours used by all the parts below
            '<g clip-path="url(#h-clip)">',  # nothing leaves the canvas
            _stars(width, height, draw),  # the sky is the deepest layer
            _dome(width * 0.57, ground, size, (x * width, y * height)),  # the beam passes behind the cards
            _constellations(width, height),  # the subject of the picture
            _drawers(width, ground, height, draw),  # the wall stands in front
            "</g>",  # end of the clipped group
        ]
    )
