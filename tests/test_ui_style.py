"""The styled text scenes (my-docs/style-guide.md §2–3): every text the game can show fits its
box, the newspaper fits its sheet, paging and typing work, and the fonts come from assets/font/."""

import math
from pathlib import Path

import pygame
import pytest

from game import config, dialogue, explore, flow, fonts, hud, newspaper, script, stage, uikit
from game.textui import BOX_SHADE, TextUI, box_style, place_tag, voice_name

TEXT_SHADE = BOX_SHADE[0]
from main import App

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def ui():
    pygame.init()
    return TextUI()


@pytest.fixture(scope="module")
def variants():
    """Every distinct thing a scene can show, over every path: (scene, state) once per content."""
    seen = {}

    def visit(scene, s):
        spec = script.SCENES[scene]
        revealed = tuple(flow.revealed_voices(s, scene))
        key = (scene, script.resolve(spec.speaker, s), script.resolve(spec.text, s),
               tuple(o.label for o in script.available_options(scene, s)),
               script.rumor_sentence(s, list(revealed)) if scene in flow.RUMOR_SCENES else None,
               tuple(voice_name(s, who) for who in revealed), s.coins, s.coal, script.family_status(s))
        if key not in seen:
            seen[key] = (scene, s)

    for _ in explore.explore(visit=visit):
        pass
    return list(seen.values())


def is_news(scene, s):
    return script.resolve(script.SCENES[scene].speaker, s) == newspaper.SPEAKER


def read_to_choices(app):
    """SPACE through the scene's pages, each typed out then turned, until its options show."""
    scene = app.scene
    while not app.options and app.scene == scene:
        app.on_key(pygame.K_SPACE)


# Fonts.

def test_the_fonts_load_from_assets_font():
    pygame.init()
    assert fonts.FONT_DIR == ROOT / "assets" / "font"
    for role in ("body", "story", "headline", "masthead"):
        font = fonts.load(role)
        assert font.path.parent == fonts.FONT_DIR and font.path.exists(), role
        assert font.width("Día · ñ «»") > 0
    for name in ("README.md", "Tiny5-OFL.txt", "JacquardaBastarda9-OFL.txt"):
        assert (fonts.FONT_DIR / name).exists(), name


def test_text_renders_crisp_on_a_steady_baseline():
    pygame.init()
    body = fonts.load("body")
    canvas = pygame.Surface((60, 20))
    for text in ("H", "HÁ"):  # an accented capital must not push the line down
        canvas.fill((0, 0, 0))
        body.draw(canvas, text, (255, 255, 255), 0, 0)
        colors = {tuple(canvas.get_at((x, y)))[:3] for x in range(60) for y in range(20)}
        assert colors <= {(0, 0, 0), (255, 255, 255)}  # antialias off: no in-between pixels
        assert canvas.get_at((0, 3))[:3] == (255, 255, 255)  # the H's top-left, row 3 of an 11 px line


# The dialogue box.

def test_every_text_variant_fits_its_box(ui, variants):
    checked = 0
    for scene, s in variants:
        if scene == flow.START or is_news(scene, s):
            continue
        layout = ui.layout(scene, s)
        width, per_page = dialogue.text_width(layout.kind), dialogue.lines_per_page(layout.kind, ui.story.line)
        assert per_page <= dialogue.LINES_PER_PAGE == 5
        for page in layout.pages:
            assert 0 < len(page) <= per_page, (scene, page)
            for line in page:
                assert ui.story.width(line) <= width, (scene, line)
        last = layout.pages[-1]
        box = dialogue.box_rect(layout.kind, len(last), len(layout.labels), ui.story.line)
        assert box.top >= dialogue.TOP_LIMIT and box.bottom <= uikit.STRIP.top, scene
        rows = dialogue.option_rows(box, len(layout.labels), layout.kind)
        text_bottom = box.y + dialogue.PAD + len(last) * ui.story.line
        label_x = uikit.label_offset(ui.body, len(rows))
        for n, (row, label) in enumerate(zip(rows, layout.labels), start=1):
            assert row.top >= text_bottom and row.bottom <= box.bottom - dialogue.PAD, (scene, label)
            if layout.kind in dialogue.ROWS:  # the night's small rows
                assert label_x + ui.body.width(label) <= row.w, (scene, label)
            else:                            # story rows: "N · label" after the ▸
                assert uikit.STORY_TEXT_X + ui.story.width(f"{n} · {label}") <= row.w, (scene, label)
        speaker = script.resolve(script.SCENES[scene].speaker, s).upper()
        assert ui.body.width(speaker) + 8 <= box.w - 2 * dialogue.PAD, speaker
        checked += 1
    assert checked > 100


def test_the_hud_fits_over_every_scene(ui, variants):
    font = ui.body
    for scene, s in variants:
        if scene in flow.NO_HUD_SCENES:
            continue
        info = ui.hud_info(scene, s)
        room = hud.TEXT_X + 4  # the icon, then the value
        assert font.width(str(info.coins)) + room <= hud.COINS.w
        assert font.width(str(info.coal)) + room <= hud.COAL.w
        assert font.width(info.family) + room <= hud.FAMILY.w
        assert font.width(info.clock) + room <= hud.CLOCK.w
        assert all(font.width(name) + 4 <= hud.VOICE_W for name in info.voices)
        if info.rumor is not None:
            label = font.width("SE DICE") + 6 + 1 if info.said else font.width("LA VERDAD") + 4
            assert label + 4 + font.width(f"«{info.rumor}»") + 4 <= hud.RUMOR.w, info.rumor


def test_boxes_by_kind_of_scene():
    assert dialogue.box_kind("D1_ELDER") == dialogue.box_kind("REFUSAL") == "dialogue"
    assert dialogue.box_kind("NIGHT_3") == "night" and dialogue.box_kind("TIGER") == "tiger"
    assert dialogue.lines_per_page("tiger", 11) == 4  # 68 px high: 48 px of text


def test_options_grow_the_box_upward_a_row_at_a_time():
    """Story rows, 20 high and 22 apart (Penpot D3): 2 lines and 2 rows make the box 104 high."""
    base = dialogue.BOXES["dialogue"]
    assert dialogue.lines_per_page("dialogue", 18) == 3  # 74 px high: 54 px of story text
    assert dialogue.box_rect("dialogue", 3, 0, 18) == base
    two = dialogue.box_rect("dialogue", 2, 2, 18)
    assert two == pygame.Rect(16, 224, 448, 104)
    three = dialogue.box_rect("dialogue", 2, 3, 18)
    assert three.bottom == base.bottom and three.h == two.h + 22
    rows = dialogue.option_rows(three, 3)
    assert rows[-1].bottom == three.bottom - 10 and rows[1].y - rows[0].y == 22 and rows[0].h == 20
    assert rows[0].top >= three.y + 10 + 2 * 18 + 6  # under the text, 6 px down
    night = dialogue.option_rows(dialogue.box_rect("night", 3, 4, 18), 4, "night")
    assert night[0].h == 12 and night[1].y - night[0].y == 14  # the night keeps its small rows


def test_a_page_holds_two_sentences_at_most():
    assert dialogue.sentences("Uno. ¿Dos? «Tres.» Son... piezas de reloj. 10 monedas.") == [
        "Uno.", "¿Dos?", "«Tres.»", "Son... piezas de reloj.", "10 monedas."]
    assert dialogue.beats("Uno. Dos. Tres. Cuatro.") == [["Uno. Dos."], ["Tres. Cuatro."]]


def test_an_odd_sentence_goes_where_it_evens_the_pages():
    long, short = "Pero al anochecer llega un soldado, sostenido por un compañero sano.", "Corta."
    assert dialogue.beats(f"{long} {short} {short}") == [[long], [f"{short} {short}"]]
    assert dialogue.beats(f"{short} {short} {long}") == [[f"{short} {short}"], [long]]


def test_a_change_of_tone_starts_a_new_page():
    """Narration and speech never share a page; one-sentence paragraphs of one tone do."""
    text = "Entra un anciano.\n«No puedo pagar.»\nLe armas el brazo.\nVendrá mañana."
    assert dialogue.beats(text) == [["Entra un anciano."], ["«No puedo pagar.»"],
                                    ["Le armas el brazo.", "Vendrá mañana."]]
    assert dialogue.beats("Uno.\nDos.\nTres.") == [["Uno.", "Dos."], ["Tres."]]
    assert dialogue.beats("Uno.\nDos. Tres.") == [["Uno."], ["Dos. Tres."]]  # a long one never shares


def test_a_quote_cut_across_pages_closes_and_opens_again():
    text = "Te deja una cajita: «Son... piezas de reloj. Escóndelas en su brazo. Te pagaremos.»"
    assert dialogue.beats(text) == [["Te deja una cajita: «Son... piezas de reloj.»"],
                                    ["«Escóndelas en su brazo. Te pagaremos.»"]]


def test_a_page_too_long_for_the_box_still_fits(ui):
    """The safety net: a sentence a page, and a sentence longer than the box fills whole pages."""
    long = " ".join(["Palabra"] + ["palabra"] * 200) + "."
    pages = dialogue.paginate(f"Corta. {long}", ui.story, 300, 3)
    assert pages[0] == ["Corta."] and all(0 < len(p) <= 3 for p in pages)


def test_every_page_in_the_game_is_two_sentences_of_one_tone(variants):
    """No text in the script needs the safety net: each box shows at most two sentences."""
    for scene, s in variants:
        if scene == flow.START or is_news(scene, s):
            continue
        for page in dialogue.beats(script.resolve(script.SCENES[scene].text, s)):
            assert sum(len(dialogue.sentences(p)) for p in page) <= dialogue.SENTENCES, (scene, page)
            assert len({dialogue.tone(p) for p in page}) == 1, (scene, page)


# Typing.

def test_a_page_types_itself_fast_with_a_beat_after_each_sentence():
    times = dialogue.reveal_times(["Uno, dos. Tres."])
    step = 1 / dialogue.TYPE_SPEED
    assert times[0] == pytest.approx(step)
    assert times[4] - times[3] == pytest.approx(step + dialogue.PHRASE_BEAT)    # after "Uno,"
    assert times[9] - times[8] == pytest.approx(step + dialogue.SENTENCE_BEAT)  # after "dos."
    assert dialogue.typed(times, 0) == 0 and dialogue.typed(times, times[-1]) == len(times)
    assert dialogue.visible(["Uno dos", "tres"], 9) == ["Uno dos", "t"]  # the wrap's space counts as one
    assert times[-1] < 0.5  # fast: a short page is there in under half a second


def test_options_and_the_arrow_wait_for_the_page_to_type_out():
    app = App(start_scene="DECISION")
    read_to_choices(app)
    app.typing = 0.0  # the last page again, from its first letter
    assert app.options == [] and not app.typed_out
    app.on_key(pygame.K_1)  # nothing to choose yet
    assert app.scene == "DECISION"
    app.draw()
    assert app.ui.option_rects == []
    for _ in range(600):
        app.update(1 / 60)
    app.draw()
    assert app.typed_out and len(app.options) == 2 and len(app.ui.option_rects) == 2


def test_space_shows_the_rest_of_the_page_first():
    app = App(start_scene="D1_ELDER")
    app.update(0.1)
    app.on_key(pygame.K_SPACE)
    assert app.page == 0 and app.typed_out
    app.on_key(pygame.K_SPACE)
    assert app.page == 1 and not app.typed_out


def test_typing_runs_on_time_not_frames_and_stops_in_a_pause():
    slow, fast = App(start_scene="D1_ELDER"), App(start_scene="D1_ELDER")
    for _ in range(30):
        slow.update(1 / 60)
    for _ in range(72):
        fast.update(1 / 144)
    assert slow.typing == pytest.approx(fast.typing) == pytest.approx(0.5)
    slow.on_key(pygame.K_ESCAPE)  # the options: a pause
    slow.update(1.0)
    assert slow.typing == pytest.approx(0.5)


def speech_page(app, scene: str) -> int:
    """The scene's first page that someone says (narration pages get the caption box)."""
    pages = app.ui.layout(scene, app.state).pages
    return next(i for i, lines in enumerate(pages) if lines[0].startswith(dialogue.SPEECH))


def test_the_dialogue_box_matches_the_wide_layout(ui):
    """The frame's rings, rivet, name plate and text sit where the box (16,254 448x74) puts them,
    with V3's frame: on a page the elder says."""
    app = App(start_scene="D1_ELDER")
    p = config.PALETTES["day"]
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw(canvas, "D1_ELDER", app.state, 0, speech_page(app, "D1_ELDER"))
    at = lambda x, y: tuple(canvas.get_at((x, y)))[:3]
    assert at(16, 254) == p[0] and at(17, 255) == p[2] and at(18, 256) == p[3]   # ink, steel, bevel light
    assert at(461, 325) == p[1] and at(440, 300) == config.BLACK                  # bevel shadow; see-through inside
    behind = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw_shop(behind, "D1_ELDER", app.state, p)                            # the speaker's portrait alone
    assert at(100, 350) == config.BLACK                                           # it ends at the box's bottom
    for xy in ((166, 300), (176, 310), (156, 318)):  # in the box: dimmed (the portrait's middle: busts are narrower than the slot)
        back = tuple(behind.get_at(xy))[:3]
        assert back != config.BLACK, xy
        assert all(abs(a - b * TEXT_SHADE / 255) <= 1 for a, b in zip(at(*xy), back)), xy
    assert tuple(canvas.get_at((100, 240))) == tuple(behind.get_at((100, 240)))   # above the box: as is
    assert at(21, 259) == p[2] and at(26, 249) == p[4]                            # rivet, name plate
    assert any(at(x, y) == p[3] for x in range(26, 454) for y in range(264, 282))  # the first line
    assert at(16, 332) == p[0]                                                    # the hint strip
    assert at(4, 256) == at(470, 330) == at(400, 120) == config.BLACK             # black behind (config.BACKDROP)


def test_a_place_scene_gets_a_quiet_tag_and_story_rows(ui):
    """Penpot D3: DECISION's last page is the narrator's box with "Decisión" as a tag (shadow fill,
    mid border, never the accent), and its options are story rows."""
    app = App(start_scene="DECISION")
    p = config.PALETTES["day"]
    last = app.ui.page_count("DECISION", app.state) - 1
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw(canvas, "DECISION", app.state, 0, last)
    box = dialogue.box_rect("dialogue", len(app.ui.page_lines("DECISION", app.state, last)), 2, app.ui.story.line)
    at = lambda x, y: tuple(canvas.get_at((x, y)))[:3]
    tag = pygame.Rect(box.x + 9, box.y - 6, 10, 11)
    assert at(tag.x, tag.y) == p[2] and at(tag.x + 2, tag.y + 2) == p[1]  # mid border, shadow fill
    assert not any(at(x, y) == p[4] for x in range(tag.x, tag.x + 40) for y in range(tag.y, tag.bottom))
    assert at(box.x, box.y) == p[2] and at(box.x + 2, box.y + 2) == config.BLACK  # the plain, transparent box
    rows = app.ui.option_rects
    assert [r.h for r in rows] == [20, 20] and rows[1].y - rows[0].y == 22
    assert at(rows[0].right - 2, rows[0].centery) == p[4]                 # the chosen row


def test_the_cursor_follows_the_text_and_blinks(ui):
    """The accent block after the last letter: solid while the page types, blinking once it has
    typed out and goes on. It replaces the ▼ page arrow."""
    app = App(start_scene="D1_ELDER")
    p = config.PALETTES["day"]
    lines = app.ui.page_lines("D1_ELDER", app.state, 0)
    x = 26 + app.ui.story.width(lines[-1]) + uikit.CURSOR_GAP + 2
    y = 264 + (len(lines) - 1) * app.ui.story.line + uikit.CURSOR_DROP + 2
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw(canvas, "D1_ELDER", app.state, 0, 0)  # typed out: the blink starts on
    assert tuple(canvas.get_at((x, y)))[:3] == p[4]
    app.ui.tick(0.6)                                   # half a second later: off
    app.ui.draw(canvas, "D1_ELDER", app.state, 0, 0)
    assert tuple(canvas.get_at((x, y)))[:3] != p[4]
    app.ui.draw(canvas, "D1_ELDER", app.state, 0, 0, typing=0.1)  # typing: right after the first letters
    typed = dialogue.visible(lines, dialogue.typed(dialogue.reveal_times(lines), 0.1))
    cx = 26 + app.ui.story.width(typed[-1]) + uikit.CURSOR_GAP + 2
    assert tuple(canvas.get_at((cx, 264 + uikit.CURSOR_DROP + 2)))[:3] == p[4]


def test_continue_sits_on_the_right_and_choose_on_the_left(ui):
    app = App(start_scene="D1_ELDER")
    assert app.ui.hint_parts("D1_ELDER", 0, False)[0][0] == "ENTER"
    assert app.ui.hint_parts("DECISION", 2, True)[0][0] == "↑↓ + ENTER, 1–2"
    p = config.PALETTES["day"]
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw(canvas, "D1_ELDER", app.state, 0, 0)
    strip = uikit.STRIP
    lit = [x for x in range(strip.x, strip.right) for y in range(strip.y, strip.bottom)
           if tuple(canvas.get_at((x, y)))[:3] in (p[2], p[3])]
    assert min(lit) > strip.centerx and max(lit) >= strip.right - 8


# Narration and speech in a person's scene.

def test_the_framed_box_is_only_for_a_person_talking():
    """Penpot D1–D3: a person's quote gets the frame and the plate; everything else is the
    narrator's plain box, with a quiet tag when the label is a place or a moment."""
    assert box_style("Anciano", ["Entra un anciano."]) == "caption"
    assert box_style("Anciano", ["«No puedo pagar.»"]) == "speech"
    assert box_style("Oficial", ["—Basta."]) == "speech"
    assert box_style("Taller", ["Entra un anciano."]) == "caption"
    assert box_style("Mañana", ["«Fue una infección.»"]) == "caption"  # quoted, but no one is here
    assert box_style(None, ["Entra un anciano."]) == "caption"
    assert place_tag("Decisión") == "Decisión" and place_tag("Taller") == "Taller"
    assert place_tag("Anciano") is None and place_tag(None) is None and place_tag("") is None


def test_only_the_elders_quote_gets_his_name_plate():
    """In D1_ELDER every page is a caption except the «Vivo pasando…» quote. It takes two pages:
    balance() closes it with » on the first and opens it again with « on the second."""
    app = App(start_scene="D1_ELDER")
    label = script.resolve(script.SCENES["D1_ELDER"].speaker, app.state)
    pages = app.ui.layout("D1_ELDER", app.state).pages
    styles = [box_style(label, lines) for lines in pages]
    quote = next(line for line in script.resolve(script.SCENES["D1_ELDER"].text, app.state).split("\n")
                 if line.startswith("«Vivo pasando"))
    said = " ".join(" ".join(lines) for lines, style in zip(pages, styles) if style == "speech")
    assert said.replace("» «", " ") == quote
    assert styles.count("caption") == len(pages) - styles.count("speech") >= 3


def test_every_page_of_a_scene_without_a_person_is_the_narrators_with_its_tag(ui, variants):
    """Taller, Noche, Forja, Decisión, Puesto de control, Mañana, La pistola, La cajita and the
    endings: the plain box on every page, with the label as a tag."""
    checked = set()
    for scene, s in variants:
        label = script.resolve(script.SCENES[scene].speaker, s)
        if scene == flow.START or is_news(scene, s) or stage.bust_person(label) is not None:
            continue
        checked.add(scene)
        assert place_tag(label) == label
        for lines in ui.layout(scene, s).pages:
            assert box_style(label, lines) == "caption", (scene, lines)
    assert {"BOTH_REFUSED", "NIGHT_1", "FORGE_1", "DECISION", "MARK", "TIGER", "FOUND", "PARTS",
            "ENDING"} <= checked


def test_the_caption_box_is_plain_ink_with_a_mid_border(ui):
    """Same rect as the frame (16,254 448x74), no bevel, no rivets, no name plate; the text keeps its
    place and color."""
    app = App(start_scene="D1_ELDER")
    p = config.PALETTES["day"]
    assert box_style("Anciano", app.ui.page_lines("D1_ELDER", app.state, 0)) == "caption"
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw(canvas, "D1_ELDER", app.state, 0, 0)
    shop = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw_shop(shop, "D1_ELDER", app.state, p, bust=False)
    at = lambda x, y: tuple(canvas.get_at((x, y)))[:3]
    assert at(16, 254) == at(463, 327) == at(240, 254) == at(16, 300) == p[2]    # the 1 px border
    assert at(17, 255) == at(18, 256) == at(461, 325) == at(21, 259) == config.BLACK  # no steel, bevel, rivet or fill
    assert all(canvas.get_at((x, y)) == shop.get_at((x, y))                     # no name plate above it
               for x in range(16, 120) for y in range(244, 254))
    assert any(at(x, y) == p[3] for x in range(26, 454) for y in range(264, 282))  # the first line


def test_the_bust_shows_only_on_pages_someone_says(ui):
    """No one talks on a caption page, so no bust stands at the counter; it shows with the name plate.
    It goes by the whole page, so it is already there while a speech page types."""
    app = App(start_scene="D1_ELDER")
    p = config.PALETTES["day"]
    size = (config.VIRTUAL_W, config.VIRTUAL_H)
    street, with_bust = pygame.Surface(size), pygame.Surface(size)
    app.ui.draw_shop(street, "D1_ELDER", app.state, p, bust=False)
    app.ui.draw_shop(with_bust, "D1_ELDER", app.state, p)
    slot = [(x, y) for x in range(stage.BUST_POS[0], stage.BUST_POS[0] + 146, 3)
            for y in range(stage.BUST_POS[1], stage.STAGE_RECT.bottom - 12, 3)]  # above the name plate
    assert any(street.get_at(xy) != with_bust.get_at(xy) for xy in slot)  # the elder has a bust

    def slot_of(page, typing=math.inf):
        canvas = pygame.Surface(size)
        app.ui.draw(canvas, "D1_ELDER", app.state, 0, page, typing)
        return [canvas.get_at(xy) for xy in slot]

    assert slot_of(0) == [street.get_at(xy) for xy in slot]
    said = speech_page(app, "D1_ELDER")
    assert slot_of(said) == slot_of(said, typing=0) == [with_bust.get_at(xy) for xy in slot]


def test_the_background_hook_gets_the_scene_state_and_palette(monkeypatch):
    calls = []
    monkeypatch.setattr(TextUI, "draw_background", lambda self, canvas, scene, state, palette, bust=True:
                        calls.append((scene, state, palette)))
    app = App(start_scene="TIGER")
    app.draw()
    assert calls == [("TIGER", app.state, config.PALETTES["consequence"])]


# Paging in the app.

def test_space_turns_the_page_then_moves_on():
    app = App(start_scene="D2_REBEL")
    pages = app.ui.page_count("D2_REBEL", app.state)
    assert pages > 1
    for page in range(pages):
        assert app.scene == "D2_REBEL" and app.page == page
        app.on_key(pygame.K_SPACE)  # the rest of the page
        app.draw()
        app.on_key(pygame.K_SPACE)  # the next page
        if app.mark_modal:          # the mark page shows the mark first (M3a): SPACE memorizes it
            app.on_key(pygame.K_SPACE)
    assert app.scene == "DECISION" and app.page == 0


def test_a_click_turns_the_page_too():
    app = App(start_scene="D2_REBEL")
    app.draw()
    app.on_click(app.to_window((100, 100)))  # the rest of the page
    app.on_click(app.to_window((100, 100)))
    assert app.scene == "D2_REBEL" and app.page == 1


def test_options_wait_for_the_last_page():
    app = App(start_scene="REFUSAL")
    assert app.ui.page_count("REFUSAL", app.state) > 1
    app.update(10.0)                           # the first page, all typed
    assert app.typed_out and app.options == []
    app.on_key(pygame.K_1)                     # nothing to choose yet
    assert app.scene == "REFUSAL" and not app.state.bribed
    app.on_key(pygame.K_RETURN)                # turns the page
    assert app.page == 1
    read_to_choices(app)
    assert app.on_last_page and app.options
    app.on_key(pygame.K_1)
    assert app.state.bribed and app.scene != "REFUSAL"


def test_number_keys_pick_an_option_once_it_shows():
    app = App(start_scene="DECISION")
    read_to_choices(app)
    app.on_key(pygame.K_2)
    assert app.state.first == "soldier" and app.scene != "DECISION"


def test_hover_selects_the_row_under_the_mouse():
    app = App(start_scene="DECISION")
    read_to_choices(app)
    app.draw()
    row = app.ui.option_rects[1]
    app.on_hover(app.to_window(row.center))
    assert app.selected == 1
    app.on_click(app.to_window(row.center))
    assert app.state.first == "soldier"


def test_the_page_arrow_blinks_on_time_not_frames(ui):
    shown = ("D1_ELDER", 0)
    assert ui.arrow_visible(shown)
    ui.tick(0.49)
    assert ui.arrow_visible(shown)
    ui.tick(0.02)
    assert not ui.arrow_visible(shown)
    ui.tick(0.5)
    assert ui.arrow_visible(shown)
    ui.tick(0.6)
    assert ui.arrow_visible(("D1_ELDER", 1))  # a new page starts with the arrow on


# The newspaper.

def test_every_newspaper_variant_fits(ui, variants):
    texts = {(scene, script.resolve(script.SCENES[scene].text, s)) for scene, s in variants if is_news(scene, s)}
    assert {scene for scene, _ in texts} == {"D1_NEWS", "D2_NEWS", "D3_NEWS"}
    assert sum(scene == "D3_NEWS" for scene, _ in texts) >= 10
    for scene, text in texts:
        page = newspaper.layout(newspaper.parse(text), ui.body, ui.headline)
        font = ui.headline if page.headline_role == "headline" else ui.body
        assert 1 <= len(page.headline) <= newspaper.HEADLINE_LINES, text
        assert all(font.width(line) <= newspaper.WIDE for line in page.headline), text
        assert newspaper.HEADLINE_Y + len(page.headline) * font.line <= 98, text  # above the rule
        assert all(ui.body.width(line) <= newspaper.COLUMN_W for line in page.subhead), text
        assert newspaper.PHOTO.y + len(page.subhead) * 11 + 10 < newspaper.COPY_BOTTOM, text
        # The caption sits under the photo, in its column. The one caption in the script
        # (175 px) is wider than the column (160 px), so it takes two lines.
        assert len(page.caption) <= 2 and all(ui.body.width(line) <= newspaper.PHOTO.w for line in page.caption)
        assert newspaper.CAPTION_Y + len(page.caption) * 11 + 3 < newspaper.COPY_BOTTOM


def test_the_newspaper_is_parsed_not_changed():
    story = newspaper.parse(script.SCENES["D1_NEWS"].text)
    assert story.headline.startswith("¡El acero del Estado") and story.headline.endswith("control.")
    assert story.subhead == ["El precio de la comida se dispara: culpa del sabotaje ishvalano."]
    assert story.caption == ""
    execution = ("«Ejecutados un terrorista ishvalano y sus cómplices: ocultaban una pistola en un brazo "
                 "de automail.»\n[Foto: un hombre sin brazo derecho, una anciana y un niño.]")
    story = newspaper.parse(execution)
    assert story.headline.startswith("Ejecutados") and story.subhead == []
    assert story.caption == "Un hombre sin brazo derecho, una anciana y un niño."
    assert newspaper.layout(story, fonts.load("body"), fonts.load("headline")).caption[0].startswith("Un hombre")


def test_the_newspaper_draws_with_its_masthead_and_dateline(ui):
    app = App(start_scene="D3_NEWS")
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    app.ui.draw(canvas, "D3_NEWS", app.state, 0, 0)
    p = config.PALETTES["day"]
    sheet = newspaper.SHEET
    assert tuple(canvas.get_at((sheet.x, sheet.y)))[:3] == p[0]               # ink border
    assert tuple(canvas.get_at((sheet.x + 5, sheet.y + 5)))[:3] == p[3]       # paper
    assert tuple(canvas.get_at((sheet.right + 1, sheet.bottom + 1)))[:3] == p[0]  # shadow
    assert newspaper.masthead_color(p) == p[0]  # brass does not read on paper: ink
    assert app.ui.page_count("D3_NEWS", app.state) == 1 and app.ui.option_rects == []
