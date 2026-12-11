"""The main menu (game/mainmenu.py) in the real app: Comenzar, Finales alcanzados, Créditos, Ajustes.
Arrows + ENTER, the numbers 1–4 and the mouse choose; ESC goes back from a page and never quits."""

import pygame
import pytest

import main as main_module
from game import config, flow, mainmenu, progress, uikit
from game.state import GameState
from main import App


def to_choices(app):
    """ENTER through the intro's pages (the difficulty modal has two) until its options show."""
    for _ in range(10):
        if app.options:
            return app
        app.on_key(pygame.K_RETURN)
    raise AssertionError("no options")

ITEM_IDS = [item for item, _ in mainmenu.ITEMS]


def menu_app() -> App:
    return App(main_menu=True)


def number(item: str) -> int:
    """The number key that chooses an item."""
    return pygame.K_1 + ITEM_IDS.index(item)


def option_ids(app):
    return [row[0] for row in app.option_rows()]


# Where it shows.

def test_the_four_options_in_order():
    assert [label for _, label in mainmenu.ITEMS] == ["Comenzar", "Finales alcanzados", "Créditos", "Ajustes"]


def test_the_menu_shows_in_front_of_the_title_scene():
    app = menu_app()
    assert app.main_menu == mainmenu.MENU and app.main_index == 0
    assert app.scene == flow.START  # the game behind it is a fresh one, at the title
    app.draw()
    assert len(app.ui.main_rects) == len(mainmenu.ITEMS)
    assert app.ui.option_rects == [] and app.ui.settings_rect is None  # the title's are hidden


def test_app_alone_still_starts_at_the_title_and_a_scene_skips_the_menu():
    assert App().main_menu is None
    assert App(start_scene="D1_ELDER", main_menu=True).main_menu is None


@pytest.fixture
def launches(monkeypatch, tmp_path):
    """main(argv) without the window loop: the App it built, with its preferences in tmp_path."""
    built = []
    monkeypatch.setattr(main_module, "SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(main_module, "PROGRESS_FILE", tmp_path / "progress.json")
    monkeypatch.setattr(App, "run", lambda self: built.append(self))

    def launch(*argv):
        main_module.main(list(argv))
        return built[-1]
    return launch


def test_the_game_opens_on_the_menu(launches):
    assert launches().main_menu == mainmenu.MENU
    assert launches("--scene", "menu").main_menu == mainmenu.MENU
    assert launches("--scene", "Menú").main_menu == mainmenu.MENU
    title = launches("--scene", "title")
    assert title.main_menu is None and title.scene == flow.START
    assert launches("--scene", "forge").main_menu is None


# The keyboard.

def test_arrows_move_and_wrap_around():
    app = menu_app()
    app.on_key(pygame.K_DOWN)
    app.on_key(pygame.K_DOWN)
    assert app.main_index == 2
    app.on_key(pygame.K_UP)
    assert app.main_index == 1
    for _ in range(3):
        app.on_key(pygame.K_DOWN)
    assert app.main_index == 0  # past Ajustes, back to Comenzar
    app.on_key(pygame.K_UP)
    assert app.main_index == len(mainmenu.ITEMS) - 1
    assert app.main_menu == mainmenu.MENU and not app.settings_open  # moving chooses nothing


def test_enter_on_comenzar_shows_the_title_with_its_choices():
    app = menu_app()
    app.on_key(pygame.K_RETURN)
    assert app.main_menu is None and app.scene == flow.START
    assert app.options == []  # the intro's first page: ENTER goes on
    to_choices(app)
    assert [o.key for o in app.options] == ["normal", "harsh"]
    app.draw()
    assert app.ui.settings_rect is None and len(app.ui.option_rects) == 2  # the modal: no "S · Ajustes" link
    app.on_key(pygame.K_s)  # S still opens Ajustes
    assert app.settings_open
    app.on_key(pygame.K_ESCAPE)
    to_choices(app)
    app.on_key(pygame.K_2)  # Duro
    assert app.state.mode == "harsh" and app.scene != flow.START


def test_enter_chooses_the_highlighted_item():
    app = menu_app()
    app.on_key(pygame.K_DOWN)
    app.on_key(pygame.K_DOWN)
    app.on_key(pygame.K_RETURN)
    assert app.main_menu == mainmenu.CREDITS


def test_each_number_goes_where_it_should():
    app = menu_app()
    app.on_key(number(mainmenu.ENDINGS))
    assert app.main_menu == mainmenu.ENDINGS
    app.on_key(pygame.K_ESCAPE)
    app.on_key(number(mainmenu.CREDITS))
    assert app.main_menu == mainmenu.CREDITS
    app.on_key(pygame.K_ESCAPE)
    app.on_key(number(mainmenu.SETTINGS))
    assert app.settings_open and app.main_menu == mainmenu.MENU
    app.on_key(pygame.K_ESCAPE)
    app.on_key(number(mainmenu.START))
    assert app.main_menu is None and app.scene == flow.START
    app = menu_app()
    app.on_key(pygame.K_5)  # there is no fifth item
    assert app.main_menu == mainmenu.MENU and not app.settings_open


@pytest.mark.parametrize("page", [mainmenu.ENDINGS, mainmenu.CREDITS])
@pytest.mark.parametrize("key", [pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN])
def test_a_page_goes_back_to_the_menu_on_the_item_that_opened_it(page, key):
    app = menu_app()
    app.on_key(number(page))
    assert app.on_key(key) is True
    assert app.main_menu == mainmenu.MENU and app.main_index == ITEM_IDS.index(page)
    assert not app.settings_open


def test_esc_on_the_menu_opens_ajustes_and_never_quits():
    app = menu_app()
    assert app.on_key(pygame.K_ESCAPE) is True
    assert app.settings_open and app.main_menu == mainmenu.MENU
    assert app.on_key(pygame.K_ESCAPE) is True
    assert not app.settings_open and app.main_menu == mainmenu.MENU
    for _ in range(5):  # mashing ESC only opens and closes Ajustes
        assert app.on_key(pygame.K_ESCAPE) is True
    assert app.main_menu == mainmenu.MENU


def test_ajustes_from_the_menu_comes_back_to_the_menu_and_keeps_its_rows():
    app = menu_app()
    app.on_key(number(mainmenu.SETTINGS))
    assert option_ids(app) == ["fullscreen", "resolution", "sound", "dev", "menus", "quit"]
    app.draw()  # Ajustes over the menu, not paused
    app.on_key(pygame.K_1 + option_ids(app).index("dev"))
    assert app.dev
    app.on_key(pygame.K_ESCAPE)
    assert not app.settings_open and app.main_menu == mainmenu.MENU
    app.on_key(number(mainmenu.SETTINGS))
    assert app.on_key(pygame.K_1 + option_ids(app).index("quit")) is False  # the way out of the game


def test_r_on_the_ending_goes_back_to_the_menu_with_a_new_game():
    app = App(start_scene="ENDING")
    while not app.on_last_page or not app.typed_out:
        app.on_key(pygame.K_SPACE)
    assert app.ui.hint_parts(flow.END, 0, True)[1][0].startswith(" para volver al menú")
    app.on_key(pygame.K_r)
    assert app.main_menu == mainmenu.MENU and app.main_index == 0
    assert app.scene == flow.START and app.state == GameState()


# The mouse.

def test_hover_selects_a_row_and_a_click_chooses_it():
    app = menu_app()
    app.draw()
    credits_row = app.ui.main_rects[ITEM_IDS.index(mainmenu.CREDITS)]
    app.on_hover(app.to_window(credits_row.center))
    assert app.main_index == ITEM_IDS.index(mainmenu.CREDITS)
    app.on_click(app.to_window(credits_row.center))
    assert app.main_menu == mainmenu.CREDITS


@pytest.mark.parametrize("item", ITEM_IDS)
def test_a_click_on_each_row_goes_where_it_should(item):
    app = menu_app()
    app.draw()
    app.on_click(app.to_window(app.ui.main_rects[ITEM_IDS.index(item)].center))
    if item == mainmenu.START:
        assert app.main_menu is None and app.scene == flow.START
    elif item == mainmenu.SETTINGS:
        assert app.settings_open and app.main_menu == mainmenu.MENU
    else:
        assert app.main_menu == item


def test_a_click_off_the_rows_does_nothing_on_the_menu():
    app = menu_app()
    app.draw()
    assert app.on_click(app.to_window((400, 40))) is True
    assert app.main_menu == mainmenu.MENU and not app.settings_open and app.main_index == 0


def test_a_click_inside_finales_stays_and_outside_goes_back():
    app = menu_app()
    app.on_key(number(mainmenu.ENDINGS))
    app.draw()
    frame = app.ui.main_frame
    app.on_click(app.to_window(frame.center))
    assert app.main_menu == mainmenu.ENDINGS
    app.on_click(app.to_window((frame.centerx, frame.top - 4)))
    assert app.main_menu == mainmenu.MENU
    app.draw()
    assert len(app.ui.main_rects) == len(mainmenu.ITEMS)


def test_any_click_on_creditos_goes_back():
    """Its hint says "ESC o clic para volver": inside the frame too."""
    app = menu_app()
    app.on_key(number(mainmenu.CREDITS))
    app.draw()
    app.on_click(app.to_window(app.ui.main_frame.center))
    assert app.main_menu == mainmenu.MENU


def test_a_click_outside_ajustes_closes_it_back_to_the_menu():
    app = menu_app()
    app.on_key(number(mainmenu.SETTINGS))
    app.draw()
    app.on_click(app.to_window((470, 20)))
    assert not app.settings_open and app.main_menu == mainmenu.MENU


def test_the_mouse_still_lands_in_a_wide_window(monkeypatch):
    monkeypatch.setattr(pygame.display, "get_desktop_sizes", lambda: [(2880, 1800)])
    app = App(main_menu=True, window=(1920, 1080))
    app.draw()
    row = app.ui.main_rects[ITEM_IDS.index(mainmenu.ENDINGS)]
    app.on_click(app.to_window(row.center))
    assert app.main_menu == mainmenu.ENDINGS


# What it shows.

P = config.PALETTES[mainmenu.MOOD]


def page_canvas(page: str, reached: dict[str, int]) -> pygame.Surface:
    app = menu_app()
    app.main_menu, app.reached = page, reached
    app.draw()
    return app.canvas


def color(canvas, xy):
    return tuple(canvas.get_at(xy))[:3]


def all_text() -> list[str]:
    texts = [label for _, label in mainmenu.ITEMS] + list(mainmenu.HEADINGS.values()) + [mainmenu.NO_ENDINGS]
    texts += [title for title, _ in mainmenu.SECTIONS]
    texts += list(mainmenu.ENDING_CARDS.values())
    texts += [part for role, lines in mainmenu.CREDITS_TEXT for part in (role, *lines)]
    for page in (mainmenu.MENU, mainmenu.ENDINGS, mainmenu.CREDITS):
        texts += [text for text, _ in mainmenu.hint_parts(page)]
    return texts


def test_there_is_a_card_for_every_ending_wins_first():
    assert tuple(mainmenu.ENDING_CARDS) == progress.ENDINGS
    assert [end for end, _ in mainmenu.cards()] == list(progress.ENDINGS)
    assert [len(endings) for _, endings in mainmenu.SECTIONS] == [3, 4]


def test_the_empty_page_shows_seven_closed_cards_and_says_so():
    canvas = page_canvas(mainmenu.ENDINGS, {})
    assert mainmenu.count({}, progress.ENDINGS) == "0 / 7"
    for ending, rect in mainmenu.cards():
        assert color(canvas, rect.topleft) == P[uikit.MID], ending      # a closed card's border
        assert color(canvas, (rect.centerx, rect.centery)) == P[uikit.MID]  # its dash
    message = [(x, y) for x in range(150, 330) for y in range(mainmenu.EMPTY_Y, mainmenu.EMPTY_Y + 11)]
    assert any(color(canvas, xy) == P[uikit.MID] for xy in message)


def test_a_reached_ending_opens_its_card_and_counts():
    reached = {"win_bitter": 1, "lose_caught": 3, "lose_gov": 1}
    canvas = page_canvas(mainmenu.ENDINGS, reached)
    assert mainmenu.count(reached, progress.ENDINGS) == "3 / 7"
    assert mainmenu.count(reached, progress.WINS) == "1 / 3"
    assert mainmenu.count(reached, progress.LOSSES) == "2 / 4"
    for ending, rect in mainmenu.cards():
        open_ = ending in reached
        assert color(canvas, rect.topleft) == P[uikit.LIGHT if open_ else uikit.MID], ending
        name_row = [(x, y) for x in range(rect.x + 6, rect.right - 6)
                    for y in range(rect.y + mainmenu.CARD_NAME_Y, rect.y + mainmenu.CARD_NAME_Y + 18)]
        assert any(color(canvas, xy) == P[uikit.LIGHT] for xy in name_row) == open_, ending  # its name
        if not open_:
            assert color(canvas, (rect.centerx, rect.centery)) == P[uikit.MID], ending  # the dash
    message = [(x, y) for x in range(150, 330) for y in range(mainmenu.EMPTY_Y, mainmenu.EMPTY_Y + 11)]
    assert not any(color(canvas, xy) == P[uikit.MID] for xy in message)  # no "Todavía no…"


def test_every_card_holds_its_name_in_the_story_font(ui_fonts):
    """Only the name: the Penpot text rule puts it in the story font, and a line wouldn't fit."""
    for ending, rect in mainmenu.cards():
        name = mainmenu.ENDING_CARDS[ending]
        assert ui_fonts.story.width(name) <= rect.w - 2 * mainmenu.CARD_PAD, ending
        assert mainmenu.CARD_NAME_Y + ui_fonts.story.line <= rect.h - 2, ending
        assert mainmenu.FRAME.contains(rect), ending


def test_the_credits_follow_the_penpot_board(ui_fonts):
    lines = mainmenu.credit_lines(ui_fonts)
    texts = [text for text, _, _ in lines]
    assert texts[:2] == ["DIRECCIÓN ARTÍSTICA & PROGRAMACIÓN", "Amir Canto Gamboa"]
    assert "Tiny5 (SIL Open Font License)" in texts
    assert "Jacquarda Bastarda 9 (SIL Open Font License)" in texts
    assert not any("[" in text for text in texts)  # no placeholder left
    roles = [text for text, index, _ in lines if index == uikit.ACCENT]
    assert roles == [role.upper() for role, _ in mainmenu.CREDITS_TEXT]
    frame = mainmenu.FRAME.inflate(-2 * 10, -2 * 10)
    for text, _, y in lines:
        assert ui_fonts.story.width(text) <= frame.w and frame.top <= y and y + ui_fonts.story.line <= frame.bottom, text
    tops = [y for _, _, y in lines]
    assert abs((tops[0] + tops[-1] + ui_fonts.story.line) // 2 - mainmenu.FRAME.centery) <= 1  # centered
    assert tops[1] - tops[0] == ui_fonts.story.line and tops[2] - tops[1] == ui_fonts.story.line + mainmenu.CREDIT_GAP


def test_a_page_dims_the_street_behind_it():
    """One step darker, in the palette: no light or accent left outside the heading and frame."""
    for page in (mainmenu.ENDINGS, mainmenu.CREDITS):
        canvas = page_canvas(page, {})
        above = [(x, y) for x in range(200, 480, 3) for y in range(0, mainmenu.FRAME.top - 2, 3)]
        assert not any(color(canvas, xy) in (P[uikit.LIGHT], P[uikit.ACCENT]) for xy in above), page
        assert color(canvas, (20, 30)) == P[uikit.ACCENT]  # the heading plate stays bright


def test_the_menu_never_names_the_theme():
    """"rumor" is allowed: it's in the game's own ending lines, which two cards quote."""
    words = " ".join(all_text()).lower()
    for banned in ("tigre", "tiger", "voces", "三人成虎"):
        assert banned not in words, banned


def test_everything_fits_its_frame_and_the_canvas(ui_fonts):
    app = menu_app()
    canvas = pygame.Rect(0, 0, config.VIRTUAL_W, config.VIRTUAL_H)
    for page in (mainmenu.MENU, mainmenu.ENDINGS, mainmenu.CREDITS):
        app.main_menu = page
        app.draw()
        frame = app.ui.main_frame
        assert canvas.contains(frame) and frame.bottom <= uikit.STRIP.top, page
    for n, (row, (_, label)) in enumerate(zip(mainmenu.rows(), mainmenu.ITEMS), start=1):
        assert mainmenu.BOX.contains(row) and row.h == 20
        assert uikit.STORY_TEXT_X + ui_fonts.story.width(f"{n} · {label}") <= row.w, label
    plate = mainmenu.HEADING_POS[0] + 2 * mainmenu.HEADING_PAD + mainmenu.HEADING_GAP
    plate += ui_fonts.body.width(mainmenu.HEADINGS[mainmenu.ENDINGS].upper()) + ui_fonts.body.width("7 / 7")
    assert plate < config.VIRTUAL_W - 16
    assert mainmenu.HEADING_POS[1] + mainmenu.HEADING_H < mainmenu.FRAME.top
    for page in (mainmenu.MENU, mainmenu.ENDINGS, mainmenu.CREDITS):
        assert sum(ui_fonts.body.width(t) for t, _ in mainmenu.hint_parts(page)) + 4 <= uikit.STRIP.w, page
    assert mainmenu.MASTHEAD == "FIXER"
    masthead = ui_fonts.masthead_large.render(mainmenu.MASTHEAD, (255, 255, 255)).get_bounding_rect()
    assert mainmenu.MASTHEAD_POS[0] + masthead.right < config.VIRTUAL_W
    assert mainmenu.MASTHEAD_POS[1] + ui_fonts.masthead_large.line <= mainmenu.BOX.top


@pytest.fixture
def ui_fonts():
    return menu_app().ui
