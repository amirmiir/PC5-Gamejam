"""A dropdown list's state: the entry in use, the highlighted one, and the part of the list in view.

Pure logic: game/textui.py draws it and main.py drives it with the keyboard and the mouse.
"""


class Dropdown:
    def __init__(self, items: list, labels: list[str], current: int | None, visible: int, row: int = 0):
        self.items = items
        self.labels = labels        # "text\tnote": the note goes right-aligned
        self.current = current      # the entry in use now, marked in the list (None: none of them)
        self.highlight = current or 0
        self.visible = max(1, min(visible, len(items)))  # entries that fit on screen at once
        self.row = row              # the options row it hangs from
        self.top = 0                # the first entry in view
        self.show(self.highlight)

    @property
    def in_view(self) -> range:
        return range(self.top, self.top + self.visible)

    @property
    def more_above(self) -> bool:
        return self.top > 0

    @property
    def more_below(self) -> bool:
        return self.top + self.visible < len(self.items)

    @property
    def chosen(self):
        return self.items[self.highlight]

    def show(self, index: int):
        """Scroll just enough to bring this entry into view."""
        self.top = min(max(self.top, index - self.visible + 1), index)

    def move(self, step: int):
        """Up/down: the highlight stops at the ends, and the list follows it."""
        self.highlight = min(max(self.highlight + step, 0), len(self.items) - 1)
        self.show(self.highlight)

    def scroll(self, rows: int):
        """The mouse wheel: moves the view, and the highlight stays inside it."""
        self.top = min(max(self.top + rows, 0), len(self.items) - self.visible)
        self.highlight = min(max(self.highlight, self.top), self.top + self.visible - 1)

    def hover(self, slot: int):
        """The mouse over the slot-th visible entry."""
        if 0 <= slot < self.visible:
            self.highlight = self.top + slot
