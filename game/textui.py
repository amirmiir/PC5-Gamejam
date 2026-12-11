"""Draws the scenes from script.py that are not minigames, with the HUD.

The text scenes follow the Penpot board "Estilo · V3 Diálogo" (my-docs/style-guide.md §3):
background → counter and bench → HUD chips → dialogue box → name plate → text →
cursor → hint. Only a person talking gets the frame, the name plate and the bust (Penpot D2);
every other page is the narrator's plain box, with a quiet tag for a place or a moment (D1, D3;
box_style, place_tag). The newspaper scenes draw the
V2 sheet instead (game/newspaper.py). The main menu in front of the title draws in
game/mainmenu.py, and the TITLE scene is the difficulty modal (game/difficulty.py). The
options menu keeps the prototype look. The minigames' frame (draw_frame) draws the same
chip HUD as the dialogue scenes; the minigames draw the rest.
"""

import dataclasses
import math

import numpy as np
import pygame

from game import (art, backdrop, config, dialogue, difficulty, figures, flow, fonts, hud, mainmenu, newspaper,
                  rules, script, stage, uikit)
from game.rules import COMPANION, ELDER, PAPER, REBEL, SOLDIER
from game.state import GameState

W, H = config.VIRTUAL_W, config.VIRTUAL_H
MARGIN = 16
LINE = 14
# Three slots that fill with whoever talks, in order: three people make the tiger.
VOICE_NAMES = {ELDER: script.ELDER_NAME, REBEL: "Rebelde", SOLDIER: "Soldado",
               COMPANION: "Compañero", PAPER: "Periódico"}


def voice_name(s: GameState, who: str) -> str:
    """The soldier speaks for himself only when you refused him; otherwise it's the army talking."""
    if who == SOLDIER and s.soldier_served:
        return "Ejército"
    return VOICE_NAMES[who]


WHITE, GOLD, GREY = (255, 255, 255), (255, 210, 90), (210, 210, 210)

# The options menu and its dropdown lists.
OPTIONS_TOP, OPTIONS_STEP = 84, 18  # the first row's y, and the space between rows
DROPDOWN = "▾"     # a value ending in it opens a list; the font has no ▾, so it is drawn as a triangle
LIST_MAX = 8       # entries a dropdown shows at once; the rest scroll
LIST_ROW = 14      # one entry: the font's line
LIST_PAD = 3       # inside the panel's border
LIST_ARROWS = 12   # the right column, for the marks that say there is more above or below
LIST_BG = (30, 30, 36)

BLINK = 0.5  # the cursor shows, then hides, for half a second each
# The speaker's portrait (Felvidek's dialogue: a tall figure from the bottom edge, its lower part
# seen through the box). It stands on the dialogue box's bottom edge; the busts are 146×146, so
# ×2 is 292 high: top at y 36, behind the HUD chips (drawn after it).
PORTRAIT_SCALE, PORTRAIT_X = 2, 20
PORTRAIT_BOTTOM = dialogue.BOXES["dialogue"].bottom  # y 328
BOX_SHADE = (110, 110, 110)  # what the box does to what's behind it: ×0.43, a dark see-through
TAG_X, TAG_RISE = 9, 6  # the place tag on a narrator box: 9 px in, its top 6 px above the box
# The witness: the soldier's companion never speaks, but he is in the room on every page of the
# scenes that stage him (stage.present). Same scale and bottom edge as the speaker, on the right,
# behind the speaker and behind the box.
WITNESS = COMPANION
WITNESS_RIGHT = 460     # his right edge: his own pixels, not the empty sides of the 146 px slot
WITNESS_MIRROR = False  # bust_companion.png already faces left, toward the speaker (the photo's nose
                        # points left): flipping it would turn him away. True if the art is redrawn
WITNESS_DIM_SCENES = frozenset({"D1_SOLDIER", "DECISION"})  # in the background there; full in
                                                            # REFUSAL and BOTH_REFUSED (he saw it all)
DIM_INDEX = np.arange(256, dtype=np.uint8)  # mainmenu.DIM as one lookup: 1→0, 2→1, 3→2, 4→1
for _old, _new in mainmenu.DIM:
    DIM_INDEX[_old] = _new
del _old, _new


def index_dimmed(indexed: pygame.Surface) -> pygame.Surface:
    """An 8-bit surface one step darker, on its indices (DIM_INDEX); 0, 5 and above stay."""
    out = indexed.copy()
    pixels = pygame.surfarray.pixels2d(out)
    pixels[:] = DIM_INDEX[pixels]
    del pixels
    return out


def _art_file(art_id: str) -> pygame.Surface | None:
    try:
        return pygame.image.load(str(art.path(art_id)))
    except (pygame.error, OSError, ValueError):  # missing, unreadable, or not an image (as art.load)
        return None


def dimmed_bust(who: str, mood: str, arm: str | None = None) -> pygame.Surface:
    """figures.bust(who, mood, arm) one step darker, with no alpha. The step is taken on the art's
    indices before the mood and the person's tint color them, so he keeps his tint: the same source
    and the same recolor as figures.bust (bust_<who>_<arm>.png or bust_<who>.png fitted, else the
    cape). Art that isn't indexed has no indices and no tint: its palette colors, if any, are swapped
    as mainmenu.dim does to a page."""
    tint = figures.TINTS.get(who)
    raw = _art_file(f"bust_{who}_{arm}") if arm else None
    if raw is None:
        raw = _art_file(f"bust_{who}")
    if raw is None:
        return art.recolor(index_dimmed(figures.bust_frame()), mood, tint)
    if art.is_indexed(raw):
        return figures.fit(art.recolor(index_dimmed(raw), mood, tint))
    out = figures.bust(who, mood, arm).copy()
    mainmenu.dim(out, art.palette(mood))
    return out


def triangle(canvas, color, x: int, y: int, down: bool = True, rows: int = 4) -> None:
    """A small pixel triangle, ▾ or ▴, in a box 2·rows−1 wide and `rows` tall at (x, y)."""
    for i in range(rows):
        width = 2 * (rows - i) - 1 if down else 2 * i + 1
        canvas.fill(color, (x + rows - 1 - width // 2, y + i, width, 1))


def box_style(label: str | None, page_lines: list[str]) -> str:
    """"speech" when a person talks: the scene's label has a bust and the page opens with a quote.
    The framed box, the name plate and the bust (Penpot D2). "caption" for everything else, the
    narrator: a plain box with no plate and no bust (D1), with a quiet tag for the place or moment
    when the label isn't a person (D3, see place_tag).
    It looks at the whole page, not the typed part, so the box never changes while the page types."""
    first = page_lines[0].lstrip() if page_lines else ""
    if stage.bust_person(label) is not None and first.startswith(dialogue.SPEECH):
        return "speech"
    return "caption"


def place_tag(label: str | None) -> str | None:
    """The tag on a narrator box: the scene's label when it is a place, a thing or a moment
    ("Taller", "Decisión", "Noche"), as written. A person's narration pages have none."""
    return label if label and stage.bust_person(label) is None else None


def colors(mood: str) -> dict:
    p = config.PALETTES[mood]
    if mood == "day":
        return {"bg": p[3], "fg": p[0], "dim": p[1], "accent": p[4]}
    return {"bg": p[0], "fg": p[3], "dim": p[2], "accent": p[4]}


def wrap(text: str, font: pygame.font.Font, width: int) -> list[str]:
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}".strip()
            if font.size(candidate)[0] <= width:
                line = candidate
            else:
                if line:
                    lines.append(line)
                line = word
        lines.append(line)
    return lines


class TextUI:
    def __init__(self):
        self.font = pygame.font.Font(None, 18)
        self.small = pygame.font.Font(None, 14)
        self.title = pygame.font.Font(None, 24)
        self.stage = stage.Stage()                # the isometric street and the speaker's bust
        self.body = fonts.load("body")            # the styled scenes' fonts (game/fonts.py)
        self.story = fonts.load("story")          # the dialogue boxes' text, twice the body size
        self.headline = fonts.load("headline")
        self.masthead = fonts.load("masthead")
        self.masthead_large = fonts.load("masthead_large")  # "FIXER" on the main menu
        self.blink = 0.0                          # seconds the current page has been shown
        self.shown = None                         # (scene, page) on screen, to restart the blink
        self.layouts: dict[tuple, object] = {}    # wrapped text, by what it depends on
        self.portraits: dict[tuple, pygame.Surface] = {}  # the busts at ×PORTRAIT_SCALE
        self.option_rects: list[pygame.Rect] = []
        self.settings_rect: pygame.Rect | None = None   # "S · Ajustes" on the title screen
        self.toggle_rects: list[pygame.Rect] = []        # the toggles inside Ajustes
        self.entry_rects: list[pygame.Rect] = []         # an open dropdown's visible entries, top to bottom
        self.list_rect: pygame.Rect | None = None        # its whole panel
        self.list_up: pygame.Rect | None = None          # its scroll marks, when there is more to see
        self.list_down: pygame.Rect | None = None
        self.main_rects: list[pygame.Rect] = []          # the main menu's option rows
        self.main_frame: pygame.Rect | None = None       # its frame, or the open page's

    def write(self, canvas, string, font, color, pos):
        canvas.blit(font.render(string, True, color), pos)

    def draw(self, canvas: pygame.Surface, scene: str, s: GameState, selected: int, page: int = 0,
             typing: float = math.inf, options: bool = True) -> None:
        """A scene that is not a minigame: the title screen, the newspaper, or the dialogue box.
        `typing` is how long the page has been writing itself, in seconds (all of it by default).
        `options` False: the last page shows none (a minigame's intro page, script.MINIGAME_INTRO)."""
        self.settings_rect = None
        if scene == flow.START:
            self.draw_title(canvas, scene, s, selected, page, typing)
        elif self.is_newspaper(scene, s):
            self.draw_newspaper(canvas, scene, s)
        else:
            self.draw_dialogue(canvas, scene, s, selected, page, typing, options)

    # Paging and the page arrow's blink.

    def layout(self, scene: str, s: GameState) -> dialogue.Layout:
        kind = dialogue.box_kind(scene)
        text = script.resolve(script.SCENES[scene].text, s)
        labels = tuple(o.label for o in script.available_options(scene, s))
        key = (kind, text, labels)
        if key not in self.layouts:
            self.layouts[key] = dialogue.layout(kind, text, list(labels), self.story)
        return self.layouts[key]

    def page_count(self, scene: str, s: GameState) -> int:
        if self.is_newspaper(scene, s):
            return 1
        return len(self.layout(scene, s).pages)

    def page_lines(self, scene: str, s: GameState, page: int) -> list[str]:
        pages = self.layout(scene, s).pages
        return pages[min(page, len(pages) - 1)]

    def typed_out(self, scene: str, s: GameState, page: int, typing: float) -> bool:
        """Whether the page has finished writing itself after `typing` seconds. The newspaper
        shows at once."""
        if self.is_newspaper(scene, s):
            return True
        times = dialogue.reveal_times(self.page_lines(scene, s, page))
        return dialogue.typed(times, typing) >= len(times)

    def tick(self, dt: float) -> None:
        """The blink and the street's walk-ins run on dt, never on frames."""
        self.blink += dt
        self.stage.update(dt)

    def arrow_visible(self, shown) -> bool:
        if shown != self.shown:  # a new page: the arrow starts visible
            self.shown, self.blink = shown, 0.0
        return int(self.blink / BLINK) % 2 == 0

    # The styled scenes.

    def draw_background(self, canvas: pygame.Surface, scene: str, state: GameState, palette) -> None:
        """The view behind everything: the isometric street and who is outside (game/stage.py), or,
        with config.BACKDROP "black", a black screen. backdrop.shop is V3's flat wall-and-window
        placeholder. The speaker's portrait comes after the counter (draw_portrait)."""
        if config.BACKDROP == "black":
            canvas.fill(config.BLACK)
        else:
            self.stage.draw_street(canvas, scene, state)

    def draw_portrait(self, canvas: pygame.Surface, scene: str, state: GameState) -> pygame.Rect | None:
        """The speaker, Felvidek style: the bust at ×PORTRAIT_SCALE (whole pixels, still crisp),
        standing on the dialogue box's bottom edge (y 328) at x PORTRAIT_X, not clipped. Its lower
        part goes behind the box, which darkens it (draw_dialogue). Returns where it went."""
        who = stage.speaker(scene, state)
        if who is None:
            return None
        bust = figures.bust(who, stage.mood_of(scene, state), stage.arm_of(who, state))  # with their arm, once fitted
        key = (who, id(bust))
        if key not in self.portraits:
            big = pygame.transform.scale_by(bust, PORTRAIT_SCALE)
            big.set_colorkey(bust.get_colorkey())
            self.portraits = {k: v for k, v in self.portraits.items() if k[0] != who}
            self.portraits[key] = big
        big = self.portraits[key]
        pos = (PORTRAIT_X, PORTRAIT_BOTTOM - big.get_height())
        canvas.blit(big, pos)
        return pygame.Rect(pos, big.get_size())

    def witness(self, scene: str, state: GameState) -> str | None:
        """WITNESS when the scene stages him (stage.present) and he isn't the one talking."""
        if stage.speaker(scene, state) == WITNESS:
            return None
        return WITNESS if any(spot.who == WITNESS for spot in stage.present(scene, state)) else None

    def draw_witness(self, canvas: pygame.Surface, scene: str, state: GameState) -> pygame.Rect | None:
        """The companion, silent, on every page of his scenes: his bust at ×PORTRAIT_SCALE standing on
        the box's bottom edge like the speaker, his right edge at WITNESS_RIGHT, facing left toward
        the speaker (flipped if WITNESS_MIRROR). One step darker in WITNESS_DIM_SCENES (dimmed_bust).
        Drawn before the speaker, who goes on top. Returns where the bust's rect went."""
        who = self.witness(scene, state)
        if who is None:
            return None
        mood, dim, arm = stage.mood_of(scene, state), scene in WITNESS_DIM_SCENES, stage.arm_of(who, state)
        bust = figures.bust(who, mood, arm)
        key = ("witness", who, id(bust), dim)
        if key not in self.portraits:
            image = dimmed_bust(who, mood, arm) if dim else bust
            if WITNESS_MIRROR:
                image = pygame.transform.flip(image, True, False)
            big = pygame.transform.scale_by(image, PORTRAIT_SCALE)
            big.set_colorkey(bust.get_colorkey())
            self.portraits = {k: v for k, v in self.portraits.items() if k[0] != "witness"}
            self.portraits[key] = big
        big = self.portraits[key]
        pos = (WITNESS_RIGHT - big.get_bounding_rect().right, PORTRAIT_BOTTOM - big.get_height())
        canvas.blit(big, pos)
        return pygame.Rect(pos, big.get_size())

    def hud_info(self, scene: str, s: GameState) -> hud.Info:
        revealed = flow.revealed_voices(s, scene)
        rumor = script.rumor_sentence(s, revealed) if scene in flow.RUMOR_SCENES else None
        return hud.Info(rules.coins(s), s.coal, script.family_status(s), flow.clock(scene),
                        [voice_name(s, who) for who in revealed], rumor, bool(revealed))

    def draw_chips(self, canvas, scene: str, s: GameState, p) -> None:
        if scene not in flow.NO_HUD_SCENES:
            hud.draw(canvas, self.body, self.hud_info(scene, s), p)

    def hint_parts(self, scene: str, options: int, last: bool) -> list[tuple[str, bool]]:
        """(text, is_key) for the hint strip."""
        if options:
            keys = f"1–{min(options, 9)}" if options > 1 else "1"
            return [(f"↑↓ + ENTER, {keys}", True), (" o clic para elegir", False)]
        if last and scene == flow.END:
            return [("R", True), (" para volver al menú  ·  ", False), ("ESC", True), (" para salir", False)]
        return [("ENTER", True), (" o clic para continuar", False)]

    def draw_dialogue(self, canvas, scene: str, s: GameState, selected: int, page: int,
                      typing: float = math.inf, options: bool = True) -> None:
        """The page writes itself behind the cursor; the options show once it is all there, and the
        cursor blinks if the page goes on. The box already has its full size while the text types,
        so it never jumps. Without `options` the last page goes on with ENTER, like any other."""
        spec = script.SCENES[scene]
        p = config.PALETTES[script.resolve(spec.mood, s)]
        layout = self.layout(scene, s)
        page = min(page, len(layout.pages) - 1)
        last = page == len(layout.pages) - 1
        labels = layout.labels if last and options else []
        lines = layout.pages[page]
        times = dialogue.reveal_times(lines)
        shown = dialogue.typed(times, typing)
        done = shown >= len(times)
        box = dialogue.box_rect(layout.kind, len(lines), len(labels), self.story.line)
        speaker = script.resolve(spec.speaker, s)
        style = box_style(speaker, lines)
        behind = self.draw_shop(canvas, scene, s, p, bust=style == "speech")
        # The box is see-through but dark: a torso behind it shows, dimmed. On a speech page always;
        # on a narration page when the witness stands behind it.
        if style == "speech" or behind:
            canvas.fill(BOX_SHADE, box, special_flags=pygame.BLEND_RGB_MULT)
        visible = dialogue.visible(lines, shown)
        self.draw_box(canvas, box, speaker, visible, labels if done else [], selected, p, style, layout.kind)
        goes_on = done and not labels and not (last and scene == flow.END)  # ENTER leads somewhere
        if not done or (goes_on and self.arrow_visible((scene, page, done))):
            uikit.text_cursor(canvas, self.story, visible, box.x + dialogue.PAD, box.y + dialogue.PAD, p)
        hint = self.hint_parts(scene, len(labels), last) if done else self.hint_parts(scene, 0, False)
        continues = hint[0][0] == "ENTER"  # Penpot D1/D2: "ENTER o clic para continuar" sits on the right
        uikit.hint(canvas, self.body, hint, p, align="right" if continues else "left")

    def draw_shop(self, canvas, scene: str, s: GameState, p, bust: bool = True) -> bool:
        """Behind the box: the view (the hook), the counter and bench, the silent witness, the
        speaker's portrait over him, then the HUD over both. `bust` is False on a caption page:
        nobody on it is talking, so no speaker is shown (the witness still is: he is in the room).
        Returns whether a portrait went behind the box."""
        self.draw_background(canvas, scene, s, p)
        if config.BACKDROP != "black":
            backdrop.counter_and_bench(canvas, p)
        drawn = [self.draw_witness(canvas, scene, s)]
        if bust:
            drawn.append(self.draw_portrait(canvas, scene, s))
        self.draw_chips(canvas, scene, s, p)
        return any(drawn)

    def draw_box(self, canvas, box: pygame.Rect, speaker: str, lines: list[str], labels: list[str],
                 selected: int, p, style: str = "speech", kind: str = "dialogue") -> None:
        """The box, its plate or tag, the page's lines, and the option rows.
        "speech" (a person talks, Penpot D2): the 9-slice frame with the accent name plate.
        "caption" (the narrator, D1 / D3): the same rect in ink with a 1 px mid border, no bevel,
        no rivets, no plate; a quiet tag on its top edge when the label is a place or a moment.
        Padding, font and color are the same in both, so the pages wrap the same."""
        if style == "caption":  # transparent: only the border
            pygame.draw.rect(canvas, p[uikit.MID], box, 1)
            tag = place_tag(speaker)
            if tag:
                uikit.tag(canvas, self.body, tag, box.x + TAG_X, box.y - TAG_RISE, p)
        else:
            uikit.frame(canvas, box, p, fill=False)  # transparent: rings and rivets only
            if speaker:
                uikit.plate(canvas, self.body, speaker.upper(), box.x + dialogue.PAD, box.y - 5, p)
        x, y = box.x + dialogue.PAD, box.y + dialogue.PAD
        for i, line in enumerate(lines):
            self.story.draw(canvas, line, p[uikit.LIGHT], x, y + i * self.story.line)
        self.option_rects = dialogue.option_rows(box, len(labels), kind)
        if kind in dialogue.ROWS:  # the night's small rows (dev menus only)
            label_x = uikit.label_offset(self.body, len(labels))
            for i, (row, label) in enumerate(zip(self.option_rects, labels)):
                uikit.option_row(canvas, self.body, row, i + 1, label, i == selected, p, label_x)
            return
        for i, (row, label) in enumerate(zip(self.option_rects, labels)):
            uikit.story_row(canvas, self.story, row, i + 1, label, i == selected, p)

    def is_newspaper(self, scene: str, s: GameState) -> bool:
        return script.resolve(script.SCENES[scene].speaker, s) == newspaper.SPEAKER

    def news_layout(self, scene: str, s: GameState) -> newspaper.Layout:
        text = script.resolve(script.SCENES[scene].text, s)
        if ("news", text) not in self.layouts:
            self.layouts[("news", text)] = newspaper.layout(newspaper.parse(text), self.body, self.headline)
        return self.layouts[("news", text)]

    def draw_newspaper(self, canvas, scene: str, s: GameState) -> None:
        """The morning paper on the bench, in the day palette."""
        p = config.PALETTES[script.resolve(script.SCENES[scene].mood, s)]
        self.option_rects = []
        backdrop.bench_only(canvas, p)
        self.draw_chips(canvas, scene, s, p)
        day = flow.CLOCK[scene][0] if scene in flow.CLOCK else 1
        newspaper.draw(canvas, p, self, self.news_layout(scene, s), day)
        uikit.hint(canvas, self.body, self.hint_parts(scene, 0, True), p)

    # The main menu (game/mainmenu.py): a screen of the App, in front of the title scene.

    def draw_main_menu(self, canvas: pygame.Surface, page: str, selected: int,
                       reached: dict[str, int] | None = None) -> None:
        """The menu or one of its pages; `reached` is game/progress.py's {ending: times}. Fills
        main_rects and main_frame for the mouse."""
        self.option_rects, self.settings_rect = [], None  # the title's, hidden behind the menu
        self.main_rects, self.main_frame = mainmenu.draw(canvas, self, page, selected, reached or {})

    # The title scene: the difficulty modal.

    def draw_title(self, canvas: pygame.Surface, scene: str, s: GameState, selected: int, page: int = 0,
                   typing: float = math.inf) -> None:
        """The TITLE scene as the difficulty modal (game/difficulty.py): its pages type themselves
        like any dialogue's, with the blinking cursor until the options show on the last one."""
        spec = script.SCENES[scene]
        layout = self.layout(scene, s)
        page = min(page, len(layout.pages) - 1)
        lines = layout.pages[page]
        shown = dialogue.typed(dialogue.reveal_times(lines), typing)
        done = shown >= len(dialogue.reveal_times(lines))
        labels = list(layout.labels) if page == len(layout.pages) - 1 else []
        blink = not done or (not labels and self.arrow_visible((scene, page, done)))
        self.settings_rect = None
        self.option_rects = difficulty.draw(canvas, self, script.resolve(spec.mood, s), lines,
                                            dialogue.visible(lines, shown), labels, selected, done, blink)

    def draw_frame(self, canvas: pygame.Surface, scene: str, s: GameState, coal: int | None = None) -> dict:
        """Background and HUD only: a minigame draws the rest. Returns the colors. The HUD is the
        dialogue scenes' chips (draw_chips), so the top of the screen holds still across the fade into
        and out of a minigame. `coal` is the minigame's own count while it plays (hud_coal())."""
        mood = script.resolve(script.SCENES[scene].mood, s)
        c = colors(mood)
        canvas.fill(c["bg"])
        if scene not in flow.NO_HUD_SCENES:
            info = self.hud_info(scene, s)
            if coal is not None:
                info = dataclasses.replace(info, coal=coal)
            hud.draw(canvas, self.body, info, config.PALETTES[mood])
        return c

    def draw_debug(self, canvas, scene: str, s: GameState, elapsed: float, roll=None, extra: str = "",
                   fps: tuple[float, int] | None = None) -> None:
        """Dev mode only: the state, the family's health, the infection risk and the last roll."""
        minutes, seconds = divmod(int(elapsed), 60)
        rate = f"{fps[0]:.0f}/{fps[1]} fps  " if fps else ""
        first = (f"{rate}{minutes}:{seconds:02d}  {scene}  modo={s.mode}  coal={s.coal}  S={int(s.soldier_served)} "
                 f"E={int(s.elder_served)}  parts={s.parts}  mark={s.mark}  soborno={int(s.bribed)}")
        second = (f"familia {rules.family_health(s)}/{config.FAMILY_HEALTH}  "
                  f"riesgo {rules.infection_risk(s.misses)}%+{rules.infection_risk(s.misses2)}%  "
                  f"inf={','.join(s.infected) or '-'}  "
                  f"voces {','.join(rules.voices_against(s)) or '-'}  si termina: {rules.ending(s)}")
        if extra:
            second = extra
        elif roll:
            _, value, p_first, outcome = roll
            second += f"  tirada {value:.2f} vs {p_first:.2f} -> {outcome}"
        pygame.draw.rect(canvas, (0, 0, 0), pygame.Rect(0, H - 23, W, 23))
        self.write(canvas, first, self.small, WHITE, (4, H - 22))
        self.write(canvas, second, self.small, WHITE, (4, H - 11))

    def draw_menu(self, canvas, labels: list[str], index: int,
                  title: str = "DEBUG: ir al día 3 de una partida (ENTER).  F1 o ESC cierra.") -> None:
        shade = pygame.Surface((W, H))
        shade.fill((0, 0, 0))
        shade.set_alpha(225)
        canvas.blit(shade, (0, 0))
        self.write(canvas, title, self.small, WHITE, (MARGIN, 8))
        rows = 24
        start = max(0, min(index - rows // 2, len(labels) - rows))
        for row, i in enumerate(range(start, min(start + rows, len(labels)))):
            chosen = i == index
            text = f"{'>' if chosen else ' '} {i + 1:3}. {labels[i]}"
            self.write(canvas, text, self.small, GOLD if chosen else GREY, (MARGIN, 26 + row * 13))

    def draw_options(self, canvas, rows, selected: int, paused: bool = False, about: bool = False,
                     dropdown=None) -> None:
        """The options menu: rows of (id, label, value, enabled), and an open dropdown over them.
        Fills toggle_rects (and entry_rects) for clicks."""
        shade = pygame.Surface((W, H))
        shade.fill((0, 0, 0))
        canvas.blit(shade, (0, 0))
        self.write(canvas, "AJUSTES", self.title, WHITE, (MARGIN, 40))
        if paused:
            self.write(canvas, "El juego está en pausa.", self.small, GREY, (MARGIN, 64))
        self.toggle_rects = []
        y = OPTIONS_TOP
        for i, (_, label, value, enabled) in enumerate(rows):
            chosen = i == selected
            opens = value.endswith(DROPDOWN)
            value = value.removesuffix(DROPDOWN).rstrip()
            text = f"{'>' if chosen else ' '} {i + 1}. {label}" + (f": {value}" if value else "")
            color = GOLD if chosen else GREY if enabled else (110, 110, 110)
            surf = self.font.render(text, True, color)
            canvas.blit(surf, (MARGIN, y))
            if opens:
                triangle(canvas, color, MARGIN + surf.get_width() + 4, y + 4)
            self.toggle_rects.append(pygame.Rect(MARGIN, y, W - 2 * MARGIN, surf.get_height()))
            y += OPTIONS_STEP
        if about:
            note = ("Métricas: el estado, la familia, el riesgo y la tirada de infección, y la confianza "
                    "de la marca; activa F1 (saltar a una partida), F2 (saltar a una escena) y F9. "
                    "Minijuegos como menú: se vuelven el menú de resultados, para recorrer ramas rápido.")
            y += 8
            for line in wrap(note, self.small, W - 2 * MARGIN):
                self.write(canvas, line, self.small, GREY, (MARGIN, y))
                y += 12
        hint = ("Flechas y ENTER o clic: elegir  ·  Rueda: ver más  ·  ESC: cerrar la lista" if dropdown else
                "Flechas y ENTER, número o clic  ·  Izq./der.: cambiar  ·  ESC: volver  ·  F11: pantalla completa")
        self.write(canvas, hint, self.small, GREY, (MARGIN, H - 14))
        self.draw_dropdown(canvas, rows, dropdown)

    # A dropdown: a panel hanging right under its row, with the entries lined up under the row's value.

    def list_top(self, row: int) -> int:
        return OPTIONS_TOP + row * OPTIONS_STEP + self.font.get_height() + 2

    def list_visible(self, row: int, count: int) -> int:
        """How many entries of a dropdown under options row `row` fit above the hint line at once."""
        room = H - 16 - self.list_top(row) - 2 * LIST_PAD
        return max(1, min(count, LIST_MAX, room // LIST_ROW))

    def list_panel(self, rows, dropdown) -> pygame.Rect:
        label = rows[dropdown.row][1]
        parts = [entry.partition("\t") for entry in dropdown.labels]
        text_w = max(self.font.size(text)[0] for text, _, _ in parts)
        note_w = max(self.font.size(note)[0] for _, _, note in parts)
        lead = self.font.size("> ")[0] + self.font.size("• ")[0]  # the highlight's > and the • of the one in use
        width = LIST_PAD + lead + text_w + 10 + note_w + LIST_ARROWS + LIST_PAD
        value_x = MARGIN + self.font.size(f"> {dropdown.row + 1}. {label}: ")[0]
        x = min(value_x - LIST_PAD - lead, W - MARGIN - width)
        return pygame.Rect(x, self.list_top(dropdown.row), width, 2 * LIST_PAD + dropdown.visible * LIST_ROW)

    def draw_dropdown(self, canvas, rows, dropdown) -> None:
        """The open list over the options: > on the highlighted entry, • on the one in use."""
        self.entry_rects, self.list_rect, self.list_up, self.list_down = [], None, None, None
        if dropdown is None:
            return
        panel = self.list_rect = self.list_panel(rows, dropdown)
        canvas.fill(LIST_BG, panel)
        pygame.draw.rect(canvas, GREY, panel, 1)
        note_right = panel.right - LIST_PAD - LIST_ARROWS
        for slot, i in enumerate(dropdown.in_view):
            entry = pygame.Rect(panel.x, panel.y + LIST_PAD + slot * LIST_ROW, note_right - panel.x, LIST_ROW)
            self.draw_entry(canvas, entry, dropdown, i)
            self.entry_rects.append(entry)
        self.draw_scroll_marks(canvas, panel, dropdown)

    def draw_entry(self, canvas, entry: pygame.Rect, dropdown, i: int) -> None:
        text, _, note = dropdown.labels[i].partition("\t")
        color = GOLD if i == dropdown.highlight else WHITE if i == dropdown.current else GREY
        x, y = entry.x + LIST_PAD, entry.y + 1
        if i == dropdown.highlight:
            self.write(canvas, ">", self.font, color, (x, y))
        x += self.font.size("> ")[0]
        if i == dropdown.current:
            self.write(canvas, "•", self.font, color, (x, y))
        self.write(canvas, text, self.font, color, (x + self.font.size("• ")[0], y))
        note_surf = self.font.render(note, True, color)
        canvas.blit(note_surf, (entry.right - note_surf.get_width(), y))

    def draw_scroll_marks(self, canvas, panel: pygame.Rect, dropdown) -> None:
        """▴ and ▾ in the right column when there is more above or below; a click on one scrolls."""
        column = pygame.Rect(panel.right - LIST_PAD - LIST_ARROWS, panel.y + LIST_PAD,
                             LIST_ARROWS + LIST_PAD, panel.h - 2 * LIST_PAD)
        half = column.h // 2
        if dropdown.more_above:
            triangle(canvas, GREY, column.x + 4, column.y + 5, down=False)
            self.list_up = pygame.Rect(column.x, column.y, column.w, half)
        if dropdown.more_below:
            triangle(canvas, GREY, column.x + 4, column.bottom - 9)
            self.list_down = pygame.Rect(column.x, column.y + half, column.w, column.h - half)
