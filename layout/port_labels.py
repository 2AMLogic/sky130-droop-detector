"""Shared top-cell port-label rewrite for the block refiners.

Imported by ``detector_top/refine.py`` and ``glitch_filter/refine.py``, both
run under klt's own Python (the interpreter on the ``klt`` launcher's ``#!``
line) so the same ``klayout.db`` build that wrote a stream rewrites it. A
change to how labels are collected, erased or reinserted therefore reaches
both refiners at once. Each refiner keeps its own port map, validation,
diagnostics and stream write.
"""

from __future__ import annotations

import klayout.db as db


def rewrite_port_labels(
    layout: db.Layout, top: db.Cell, ports: dict[str, str]
) -> tuple[dict[str, int], list[str], str | None]:
    """Reduce ``top``'s own labels to the port map ``ports``.

    ``ports`` maps the text of a top-level label to the port name it becomes.
    A label whose text is a key is reinserted, on its layer and at its
    position, with the port name; every other label in ``top`` is removed.
    Shapes that are not text, and labels inside instanced cells, are
    untouched.

    Returns ``(counts, dropped, first_repeat)``. Counts are keyed by matched
    label text in order of first appearance. Dropped texts follow traversal
    order. The first repeat is the first matched text encountered twice,
    or ``None`` when each appears only once.
    """
    counts: dict[str, int] = {}
    dropped: list[str] = []
    first_repeat = None
    for layer_index in layout.layer_indexes():
        shapes = top.shapes(layer_index)
        labels = []
        for shape in shapes.each():
            if shape.is_text():
                text = shape.text
                labels.append((text.dup(), text.string))
        if not labels:
            continue
        # Erasing shifts the container, so re-find the first remaining text
        # shape on every pass instead of trusting a stale iterator.
        for _ in labels:
            for shape in shapes.each():
                if shape.is_text():
                    shapes.erase(shape)
                    break
        for text, name in labels:
            port = ports.get(name)
            if port is None:
                dropped.append(name)
                continue
            counts[name] = counts.get(name, 0) + 1
            if counts[name] == 2 and first_repeat is None:
                first_repeat = name
            text.string = port
            shapes.insert(text)
    return counts, dropped, first_repeat
