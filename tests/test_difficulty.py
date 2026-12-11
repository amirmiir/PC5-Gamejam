"""The TITLE scene as the difficulty modal in two pages (game/difficulty.py, Penpot "S1b / S1c ·
Selección de dificultad"): the intro, then the choice."""

import pygame

from game import config, difficulty, flow, script, uikit
from main import App

P = config.PALETTES["night"]


def color(app, xy):
    return tuple(app.canvas.get_at(xy))[:3]


def test_the_intro_pages_like_any_dialogue_two_sentences_then_one():
    app = App()
    text = script.resolve(script.SCENES[flow.START].text, app.state)
    pages = app.ui.layout(flow.START, app.state).pages
    assert pages == [["Ishval, últimos días de la guerra civil. Eres Egor, mecánico de",
                      "automail, inmigrante del norte."],
                     ["Vives junto a los campos de refugiados con tu esposa y tu",
                      "hija, que tose desde que llegó el frío."]]  # the boards' line breaks
    assert " ".join(" ".join(page) for page in pages) == text
    assert all(app.ui.story.width(line) <= difficulty.text_width() for page in pages for line in page)


def test_page_one_types_with_the_cursor_and_enter_goes_on():
    app = App()
    assert app.options == [] and not app.typed_out
    app.on_key(pygame.K_RETURN)  # the rest of the page
    app.draw()
    assert app.typed_out and app.options == [] and app.ui.option_rects == []
    box = difficulty.box_rect(2, 0, app.ui)
    assert box == pygame.Rect(16, 264, 448, 64)  # S1b
    assert color(app, (16, 264)) == P[0] and color(app, (17, 265)) == P[2]  # the frame
    line = app.ui.layout(flow.START, app.state).pages[0][-1]
    cursor = (box.x + difficulty.PAD + app.ui.story.width(line) + uikit.CURSOR_GAP + 2,
              box.y + difficulty.PAD + app.ui.story.line + uikit.CURSOR_DROP + 2)
    assert color(app, cursor) == P[4]
    assert difficulty.hint_parts(0)[0][0] == "ENTER"
    app.on_key(pygame.K_RETURN)
    assert app.page == 1 and app.scene == flow.START


def test_page_two_holds_the_choices_in_story_rows():
    app = App()
    for _ in range(3):
        app.on_key(pygame.K_RETURN)  # page 1 typed, page 2, page 2 typed
    app.draw()
    assert [o.key for o in app.options] == ["normal", "harsh"]
    box = difficulty.box_rect(2, 2, app.ui)
    assert box == pygame.Rect(16, 214, 448, 114)  # S1c
    rows = app.ui.option_rects
    assert rows == [pygame.Rect(30, 272, 420, 20), pygame.Rect(30, 294, 420, 20)]
    assert color(app, (rows[0].right - 2, rows[0].centery)) == P[4]  # the chosen row
    assert color(app, (rows[1].right - 2, rows[1].centery)) == config.BLACK  # transparent box, black behind
    for n, option in enumerate(app.options, start=1):
        assert uikit.STORY_TEXT_X + app.ui.story.width(f"{n} · {option.label}") <= rows[0].w
    above = [color(app, (x, y)) for x in range(0, 480, 5) for y in range(0, 200, 5)]
    assert P[3] not in above and P[4] not in above  # the street is a step darker


def test_the_box_has_its_full_size_while_page_two_types():
    app = App()
    app.on_key(pygame.K_RETURN)
    app.on_key(pygame.K_RETURN)  # page 2, typing
    app.draw()
    assert app.options == [] and app.ui.option_rects == []
    assert color(app, (16, 214)) == P[0] and color(app, (17, 215)) == P[2]  # already 114 high


def test_keys_hover_and_clicks_pick_as_in_any_scene():
    app = App()
    for _ in range(3):
        app.on_key(pygame.K_RETURN)
    app.draw()
    second = app.ui.option_rects[1]
    app.on_hover(app.to_window(second.center))
    assert app.selected == 1
    app.on_click(app.to_window(second.center))
    assert app.state.mode == "harsh" and app.scene == "D1_NEWS"


def test_s_still_opens_ajustes_without_a_link():
    app = App()
    app.draw()
    assert app.ui.settings_rect is None
    app.on_key(pygame.K_s)
    assert app.settings_open
