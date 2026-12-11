"""The options menu: window size (a dropdown), fullscreen, sound, and ESC as a pause instead of a quit."""

import argparse
import json

import pygame
import pytest

from game import audio, config, settings
from game.dropdown import Dropdown
from main import App, window_arg

LAPTOP = (2880, 1800)  # the dummy desktop is 1024×768: only 480×360 to 800×600 fit there


@pytest.fixture
def laptop(monkeypatch):
    """A 2880×1800 desktop, where every size on the list fits."""
    monkeypatch.setattr(pygame.display, "get_desktop_sizes", lambda: [LAPTOP])


# The sizes on offer, and how the canvas fits them.

def test_every_standard_size_fits_a_big_laptop():
    sizes = settings.window_sizes(LAPTOP)
    assert len(sizes) == 19 and sizes == sorted(settings.SIZES)
    assert sizes[:4] == [(480, 360), (640, 480), (800, 600), (960, 720)]
    assert sizes[-2:] == [(2560, 1440), (2560, 1600)]


def test_smaller_desktops_offer_only_the_sizes_that_fit_with_a_title_bar():
    assert settings.window_sizes((1920, 1080)) == [
        (480, 360), (640, 480), (800, 600), (960, 720), (1024, 768), (1280, 720),
        (1280, 800), (1280, 960), (1366, 768), (1440, 900), (1600, 900)]
    assert settings.window_sizes((1366, 768)) == [(480, 360), (640, 480), (800, 600)]
    assert settings.window_sizes((1024, 768)) == [(480, 360), (640, 480), (800, 600)]
    assert settings.window_sizes((300, 200)) == [(480, 360)]  # never an empty list


@pytest.mark.parametrize("screen, rect, scale", [
    ((960, 720), (0, 0, 960, 720), 2),
    ((1920, 1080), (240, 0, 1440, 1080), 3),   # bars at the sides
    ((1366, 768), (203, 24, 960, 720), 2),     # bars all around: crisp pixels over filling
    ((2880, 1800), (240, 0, 2400, 1800), 5),
    ((1600, 900), (320, 90, 960, 720), 2),     # windows that aren't 4:3 work the same way
    ((1280, 720), (160, 0, 960, 720), 2),
    ((1680, 1050), (360, 165, 960, 720), 2),
    ((2560, 1440), (320, 0, 1920, 1440), 4),
    ((640, 480), (80, 60, 480, 360), 1),
])
def test_the_canvas_is_centred_at_a_whole_scale_in_any_window_or_screen(screen, rect, scale):
    assert settings.view(screen) == (rect, scale)


@pytest.mark.parametrize("saved, desktop, size", [
    ((1280, 720), LAPTOP, (1280, 720)),
    ([1600, 900], LAPTOP, (1600, 900)),          # as JSON gives it back
    ((1000, 700), LAPTOP, (1920, 1440)),         # unknown: the biggest whole multiple that fits
    ((2560, 1600), (1920, 1080), (960, 720)),    # too big for this desktop
    ("1280x720", (1920, 1080), (960, 720)),      # malformed
    (None, (1024, 768), (480, 360)),
    ([960], LAPTOP, (1920, 1440)),
])
def test_a_saved_size_that_does_not_fit_falls_back_to_a_whole_multiple(saved, desktop, size):
    assert settings.fit_window(saved, desktop) == size


def test_preferences_survive_a_restart_and_a_broken_file(tmp_path):
    path = tmp_path / "settings.json"
    settings.save(path, {"fullscreen": True, "window": [1600, 900], "sound": 0.3})
    assert settings.load(path) == {"fullscreen": True, "window": [1600, 900], "sound": 0.3}
    path.write_text("{not json")
    assert settings.load(path) == settings.DEFAULTS
    path.write_text("[1, 2]")
    assert settings.load(path) == settings.DEFAULTS
    assert settings.load(None) == settings.DEFAULTS
    assert settings.DEFAULTS["window"] == [960, 720]


def test_an_old_scale_preference_becomes_a_window_size(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"fullscreen": False, "scale": 3, "sound": 0.6}))
    assert settings.load(path) == {"fullscreen": False, "window": [1440, 1080], "sound": 0.6}


# The dropdown's own logic.

def test_the_list_scrolls_to_keep_the_highlight_in_view():
    menu = Dropdown(list(range(19)), [str(i) for i in range(19)], current=3, visible=8)
    assert (menu.highlight, menu.top, menu.more_above, menu.more_below) == (3, 0, False, True)
    for _ in range(6):
        menu.move(1)
    assert menu.highlight == 9 and menu.highlight in menu.in_view and menu.top == 2
    for _ in range(30):
        menu.move(1)
    assert menu.highlight == 18 and menu.top == 11 and not menu.more_below  # stops at the end
    menu.scroll(-5)  # the wheel moves the view; the highlight comes along
    assert menu.top == 6 and menu.highlight == 13
    menu.scroll(-50)
    assert menu.top == 0 and menu.highlight == 7 and not menu.more_above


def test_a_short_list_does_not_scroll():
    menu = Dropdown(["a", "b", "c"], ["a", "b", "c"], current=None, visible=8)
    assert menu.visible == 3 and menu.highlight == 0
    menu.scroll(4)
    assert menu.top == 0 and not menu.more_below


# The menu in the app.

def ids(app):
    return [row[0] for row in app.option_rows()]


def open_sizes(app):
    """ESC opens the options, then the size row's number opens its list."""
    app.on_key(pygame.K_ESCAPE)
    app.on_key(pygame.K_1 + ids(app).index("resolution"))
    assert app.dropdown is not None


def test_esc_opens_the_options_as_a_pause_and_never_quits():
    app = App(start_scene="D1_ELDER")
    assert app.on_key(pygame.K_ESCAPE) is True and app.settings_open
    assert app.on_key(pygame.K_ESCAPE) is True and not app.settings_open


def test_quitting_is_an_option_of_the_menu():
    app = App(start_scene="D1_ELDER")
    app.on_key(pygame.K_ESCAPE)
    quit_row = ids(app).index("quit")
    assert app.on_key(pygame.K_1 + quit_row) is False


def test_players_dont_see_dev_options_in_the_middle_of_a_game():
    assert "dev" in ids(App())                       # the title screen
    assert "dev" not in ids(App(start_scene="D1_ELDER")) # a player, mid-game
    assert "dev" in ids(App(start_scene="D1_ELDER", dev=True))


def test_the_rows_keep_their_order():
    assert ids(App()) == ["fullscreen", "resolution", "sound", "dev", "menus", "quit"]


def test_fullscreen_toggles_and_the_mouse_still_lands_on_the_right_pixel():
    app = App(start_scene="D1_ELDER")
    app.on_key(pygame.K_F11)
    assert app.fullscreen
    assert app.window.get_size() == pygame.display.get_desktop_sizes()[0]
    center = app.view.center
    assert app.to_canvas(center) == (config.VIRTUAL_W // 2, config.VIRTUAL_H // 2)
    assert app.to_canvas((0, 0)) == (0, 0)  # the bars clamp to the canvas
    app.draw()
    app.present()
    app.on_key(pygame.K_F11)
    assert not app.fullscreen
    for point in ((0, 0), (123, 45), (config.VIRTUAL_W - 1, config.VIRTUAL_H - 1)):
        assert app.to_canvas(app.to_window(point)) == point  # whatever size the window ended up


def test_the_size_row_reads_like_a_closed_dropdown(laptop):
    app = App(start_scene="D1_ELDER")
    assert app.window_size == (960, 720)  # the default
    row = app.option_rows()[1]
    assert row[0] == "resolution" and row[2] == "960×720 ▾" and row[3]
    app.on_key(pygame.K_F11)
    assert app.option_rows()[1][3] is False  # greyed in fullscreen
    open_row = ids(app).index("resolution")
    app.on_key(pygame.K_ESCAPE)
    app.on_key(pygame.K_1 + open_row)
    assert app.dropdown is None  # and it doesn't open
    app.on_key(pygame.K_F11)


def test_picking_a_size_with_the_keyboard(laptop):
    app = App(start_scene="D1_ELDER")
    open_sizes(app)
    menu = app.dropdown
    sizes = settings.window_sizes(LAPTOP)
    assert menu.items == sizes and menu.current == sizes.index((960, 720))
    assert menu.labels[menu.current] == "960×720\t×2"
    assert "1600×900\t×2" in menu.labels and "1440×1080\t×3" in menu.labels
    app.on_key(pygame.K_DOWN)
    app.on_key(pygame.K_DOWN)
    app.on_key(pygame.K_RETURN)
    chosen = sizes[sizes.index((960, 720)) + 2]
    assert app.window_size == chosen and app.window.get_size() == chosen
    assert app.dropdown is None and app.settings_open  # the options stay open in the new window
    assert (app.view.size, app.view_scale) == ((960, 720), 2)


def test_esc_closes_only_the_list(laptop):
    app = App(start_scene="D1_ELDER")
    open_sizes(app)
    app.on_key(pygame.K_DOWN)
    assert app.on_key(pygame.K_ESCAPE) is True
    assert app.dropdown is None and app.settings_open
    assert app.window_size == (960, 720)  # nothing changed
    app.on_key(pygame.K_ESCAPE)
    assert not app.settings_open


def test_left_and_right_still_cycle_the_sizes_without_opening_the_list(laptop):
    app = App(start_scene="D1_ELDER")
    app.on_key(pygame.K_ESCAPE)
    app.on_key(pygame.K_DOWN)  # the size row
    app.on_key(pygame.K_RIGHT)
    assert app.window_size == (1024, 768) and app.dropdown is None
    app.on_key(pygame.K_LEFT)
    app.on_key(pygame.K_LEFT)
    assert app.window_size == (800, 600)
    for point in ((0, 0), (10, 20), (479, 359)):
        assert app.to_canvas(app.to_window(point)) == point


def test_on_a_small_desktop_the_list_is_short():
    app = App(start_scene="D1_ELDER")  # the dummy desktop, 1024×768
    open_sizes(app)
    assert app.dropdown.items == [(480, 360), (640, 480), (800, 600)]
    assert not app.dropdown.more_below


def test_picking_a_size_with_the_mouse(laptop):
    app = App(start_scene="D1_ELDER")
    app.on_key(pygame.K_ESCAPE)
    app.draw()
    app.on_click(app.to_window(app.ui.toggle_rects[ids(app).index("resolution")].center))
    assert app.dropdown is not None
    app.draw()
    app.on_hover(app.to_window(app.ui.entry_rects[5].center))
    assert app.dropdown.highlight == app.dropdown.top + 5
    chosen = app.dropdown.chosen
    app.on_click(app.to_window(app.ui.entry_rects[5].center))
    assert app.window_size == chosen and app.dropdown is None and app.settings_open
    app.draw()  # the options still draw, and still take clicks, in the new window
    rect = app.ui.toggle_rects[ids(app).index("resolution")]
    app.on_click(app.to_window(rect.center))
    assert app.dropdown is not None


def test_a_click_outside_the_list_closes_it(laptop):
    app = App(start_scene="D1_ELDER")
    open_sizes(app)
    app.draw()
    app.on_click(app.to_window((5, 5)))
    assert app.dropdown is None and app.settings_open and app.window_size == (960, 720)


def test_the_wheel_and_the_marks_scroll_the_list(laptop):
    app = App(start_scene="D1_ELDER")
    open_sizes(app)
    app.draw()
    assert app.ui.list_up is None and app.ui.list_down is not None  # more below only
    app.on_wheel(-2)  # down
    assert app.dropdown.top == 2 and app.dropdown.highlight in app.dropdown.in_view
    app.draw()
    assert app.ui.list_up is not None
    app.on_click(app.to_window(app.ui.list_down.center))
    assert app.dropdown.top == 3 and app.dropdown is not None
    app.on_click(app.to_window(app.ui.list_up.center))
    app.on_wheel(10)  # up, past the start
    assert app.dropdown.top == 0
    app.on_wheel(-100)
    assert not app.dropdown.more_below


def test_the_open_list_fits_on_the_canvas(laptop):
    app = App()  # the title screen: every row, and the note under them
    app.on_key(pygame.K_s)
    app.on_key(pygame.K_1 + ids(app).index("resolution"))
    for _ in range(9):
        app.on_key(pygame.K_DOWN)
    app.draw()
    canvas = pygame.Rect(0, 0, config.VIRTUAL_W, config.VIRTUAL_H - 16)  # above the hint line
    assert canvas.contains(app.ui.list_rect) and app.dropdown.visible == 8
    for rect in app.ui.entry_rects:
        assert app.ui.list_rect.contains(rect)
    row = app.ui.toggle_rects[ids(app).index("resolution")]
    assert app.ui.list_rect.top > row.bottom  # it hangs under its row


def test_the_mouse_lands_on_the_right_pixel_in_a_wide_window(laptop):
    app = App(start_scene="D1_ELDER")
    app.set_window((1920, 1080))
    assert app.window.get_size() == (1920, 1080)
    assert app.view == pygame.Rect(240, 0, 1440, 1080) and app.view_scale == 3
    for point in ((0, 0), (123, 45), (240, 180), (479, 359)):
        assert app.to_canvas(app.to_window(point)) == point
    assert app.to_window((0, 0)) == (241, 1)
    assert app.to_canvas((100, 500)) == (0, 166)  # the bar on the left clamps
    app.draw()
    app.present()
    assert app.window.get_at((10, 10))[:3] == (0, 0, 0)  # the bar
    app.set_window((1600, 900))
    assert app.view == pygame.Rect(320, 90, 960, 720)
    assert app.to_canvas(app.to_window((300, 200))) == (300, 200)


def test_the_menu_works_with_the_mouse():
    app = App(start_scene="D1_ELDER")
    app.on_key(pygame.K_ESCAPE)
    app.draw()
    rect = app.ui.toggle_rects[ids(app).index("sound")]
    level = audio.engine.level
    window_point = app.to_window(rect.center)
    app.on_hover(window_point)
    assert app.settings_index == ids(app).index("sound")
    app.on_click(window_point)
    assert audio.engine.level != level
    while audio.engine.level != level:
        app.next_sound_level()


def test_choices_are_saved_for_the_next_launch(tmp_path):
    path = tmp_path / "settings.json"
    app = App(settings_path=path)
    app.set_fullscreen(True)
    again = App(settings_path=path)
    assert again.fullscreen
    again.set_fullscreen(False)
    assert not App(settings_path=path).fullscreen


def test_the_window_size_is_saved_for_the_next_launch(tmp_path, laptop):
    path = tmp_path / "settings.json"
    app = App(settings_path=path)
    open_sizes(app)
    app.dropdown.highlight = app.dropdown.items.index((1600, 900))
    app.on_key(pygame.K_RETURN)
    assert json.loads(path.read_text())["window"] == [1600, 900]
    assert App(settings_path=path).window_size == (1600, 900)


def test_an_old_settings_file_opens_at_its_scale(tmp_path, laptop):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"fullscreen": False, "scale": 3, "sound": 1.0}))
    app = App(settings_path=path)
    assert app.window_size == (1440, 1080)
    app.save_prefs()
    saved = json.loads(path.read_text())
    assert saved["window"] == [1440, 1080] and "scale" not in saved


def test_a_saved_size_too_big_for_this_desktop_falls_back(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"window": [2560, 1600]}))
    assert App(settings_path=path).window_size == (480, 360)  # the dummy desktop: only ×1 fits


# The command line.

def test_window_and_scale_on_the_command_line(laptop):
    assert window_arg("1280x720") == (1280, 720)
    assert window_arg("1280×720") == (1280, 720)
    assert window_arg(" 1600X900 ") == (1600, 900)
    for bad in ("1000x700", "big", "1280x", "x720"):
        with pytest.raises(argparse.ArgumentTypeError):
            window_arg(bad)
    assert App(window=(1280, 720)).window_size == (1280, 720)
    assert App(scale=3).window_size == (1440, 1080)
