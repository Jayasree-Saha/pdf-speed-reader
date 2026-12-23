"""PDF text coordinates and playback logic, independent of the GUI."""
from dataclasses import dataclass
from collections import defaultdict
import math
import fitz


@dataclass(frozen=True)
class Word:
    text: str
    rect: tuple


def interval_ms(wpm, count):
    if wpm <= 0 or count <= 0:
        raise ValueError("Reading speed and word count must be positive")
    return max(1, round(60000 * count / wpm))


def group_bounds(index, group, total):
    return index, min(index + group, total)


def extract_words(page, order="PDF order"):
    """Read PDF word boxes in unrotated coordinates, return display coordinates.

    Two-column is a heuristic for pages with left and right text blocks and
    headings spanning the center. It classifies individual text lines because
    PDF extraction can combine lines from different columns in one block.
    Use PDF order for unusual layouts.
    """
    raw = page.get_text("words", sort=False)
    if order == "Top to bottom":
        raw = page.get_text("words", sort=True)
    elif order == "Two columns":
        blocks = defaultdict(list)
        for w in raw:
            blocks[(w[5], w[6])].append(w)
        # Text extraction coordinates are always in the unrotated page space.
        width = page.cropbox.width
        middle = width / 2
        gap = width * 0.025
        left, right, wide = [], [], []
        for block in blocks.values():
            x0 = min(w[0] for w in block)
            x1 = max(w[2] for w in block)
            y0 = min(w[1] for w in block)
            y1 = max(w[3] for w in block)
            entry = (y0, y1, x0, block)
            if x1 <= middle + gap and x0 < middle - gap:
                left.append(entry)
            elif x0 >= middle - gap and x1 > middle + gap:
                right.append(entry)
            else:
                wide.append(entry)
        if left and right:
            raw = []
            left.sort(key=lambda b: (b[0], b[2]))
            right.sort(key=lambda b: (b[0], b[2]))
            wide.sort(key=lambda b: (b[0], b[2]))
            for barrier in wide:
                for column in (left, right):
                    while column and column[0][0] < barrier[0]:
                        raw.extend(column.pop(0)[3])
                raw.extend(barrier[3])
            for column in (left, right):
                for block in column:
                    raw.extend(block[3])

    rotation = page.rotation_matrix
    return [Word(w[4], tuple(fitz.Rect(*w[:4]) * rotation))
            for w in raw if w[4].strip()]


def nearest_word(words, x, y, max_distance=24):
    """Map a click to a word; ignore clicks well outside text."""
    closest, distance = None, math.inf
    for i, word in enumerate(words):
        x0, y0, x1, y1 = word.rect
        dx = max(x0 - x, 0, x - x1)
        dy = max(y0 - y, 0, y - y1)
        d = math.hypot(dx, dy)
        if d < distance:
            closest, distance = i, d
    return closest if distance <= max_distance else None
