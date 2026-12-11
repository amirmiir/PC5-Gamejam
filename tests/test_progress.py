"""The endings reached across games (game/progress.py), and when main.py records one."""

import json

import pytest

from game import explore, flow, progress, rules
from main import App, state_at


# The file.

def test_the_endings_are_every_one_the_game_can_reach_wins_first():
    reachable = {rules.ending(final) for _, final, _, _ in explore.explore()}
    assert set(progress.ENDINGS) == reachable and len(progress.ENDINGS) == 7
    assert all(end.startswith("win") for end in progress.WINS)
    assert all(end.startswith("lose") for end in progress.LOSSES)


def test_no_file_or_a_broken_one_means_nothing_reached(tmp_path):
    assert progress.load(None) == {}
    assert progress.load(tmp_path / "progress.json") == {}
    broken = tmp_path / "broken.json"
    for text in ("{not json", "[]", '{"endings": 3}', '{"endings": {"win_dark": "many"}}'):
        broken.write_text(text)
        assert progress.load(broken) == {}, text


def test_unknown_endings_and_bad_counts_are_dropped(tmp_path):
    path = tmp_path / "progress.json"
    path.write_text(json.dumps({"endings": {"win_dark": 2, "lose_kin": 0, "secret": 4}}))
    assert progress.load(path) == {"win_dark": 2}


def test_record_counts_and_save_load_round_trips(tmp_path):
    path = tmp_path / "progress.json"
    reached = progress.record({}, "lose_caught")
    reached = progress.record(reached, "lose_caught")
    reached = progress.record(reached, "win_marked")
    assert reached == {"lose_caught": 2, "win_marked": 1}
    progress.save(path, reached)
    assert progress.load(path) == reached
    assert list(json.loads(path.read_text())["endings"]) == ["win_marked", "lose_caught"]  # page order
    assert not path.with_suffix(".tmp").exists()
    with pytest.raises(ValueError):
        progress.record(reached, "lose_everything")


def test_save_without_a_path_or_to_a_read_only_place_does_nothing(tmp_path):
    progress.save(None, {"win_dark": 1})
    progress.save(tmp_path / "missing" / "progress.json", {"win_dark": 1})  # no folder: no crash
    assert not (tmp_path / "missing").exists()


# The app.

def finish(app: App) -> str:
    """Put a finished game's state in the app and enter the ending, as the flow does."""
    app.state = state_at(flow.END)
    app.enter(flow.END)
    return rules.ending(app.state)


def test_an_ending_played_from_the_title_is_recorded_once(tmp_path):
    path = tmp_path / "progress.json"
    app = App(progress_path=path)
    ending = finish(app)
    assert app.reached == {ending: 1}
    assert progress.load(path) == {ending: 1}
    app.enter(flow.END)  # the same game can't count twice
    assert progress.load(path) == {ending: 1}


def test_a_new_game_counts_again_and_the_app_loads_what_was_saved(tmp_path):
    path = tmp_path / "progress.json"
    app = App(progress_path=path)
    ending = finish(app)
    app.show_main_menu()  # R on the ending: a new game behind the menu
    finish(app)
    assert progress.load(path) == {ending: 2}
    assert App(progress_path=path).reached == {ending: 2}


def test_endings_reached_by_a_jump_are_not_recorded(tmp_path):
    path = tmp_path / "progress.json"
    app = App(start_scene="ENDING", progress_path=path)  # --scene end
    assert app.scene == flow.END and app.reached == {}
    assert not path.exists()
    app = App(progress_path=path)
    app.jump_to_scene("D3_NEWS")  # F2
    finish(app)
    assert not path.exists()


def test_tests_never_write_a_progress_file():
    app = App()
    finish(app)
    assert app.progress_path is None and len(app.reached) == 1
