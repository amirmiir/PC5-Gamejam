"""The frame rate: between 60 and 144, and the game plays the same at any of them."""

import pytest

from game import config, display
from game.minigames.base import Minigame
from main import App


@pytest.mark.parametrize("monitor, expected", [(None, 60), (60, 60), (120, 120), (144, 144), (240, 144), (30, 60)])
def test_the_frame_rate_follows_the_monitor_within_limits(monkeypatch, monitor, expected):
    monkeypatch.setattr(display, "monitor_refresh_rate", lambda: monitor)
    assert display.target_fps() == expected


def test_a_requested_frame_rate_wins_but_stays_within_limits(monkeypatch):
    monkeypatch.setattr(display, "monitor_refresh_rate", lambda: 60)
    assert display.target_fps(144) == 144
    assert display.target_fps(500) == config.FPS_MAX
    assert display.target_fps(10) == config.FPS_MIN


def play_one_second(scene: str, fps: int, setup=None):
    app = App(start_scene=scene, fps=fps)
    if setup:
        setup(app)
    for _ in range(fps):
        app.update(1 / fps)
        app.draw()
    return app


def test_the_attach_needle_moves_the_same_at_60_and_144_fps(monkeypatch):
    monkeypatch.setattr(config, "ATTACH_STYLE", "needle")
    slow = play_one_second("ATTACH_1", 60).minigame
    fast = play_one_second("ATTACH_1", 144).minigame
    assert slow.t == pytest.approx(fast.t) and slow.position() == pytest.approx(fast.position())


def test_the_bench_charge_is_the_same_at_60_and_144_fps():
    slow = play_one_second("FORGE_1", 60, lambda app: app.minigame.press()).minigame
    fast = play_one_second("FORGE_1", 144, lambda app: app.minigame.press()).minigame
    assert slow.progress == pytest.approx(fast.progress)


def test_the_stamp_lasts_the_same_at_60_and_144_fps():
    for fps in (60, 144):
        app = App(start_scene="FORGE_1", fps=fps)
        app.minigame.finish("perfect", "BRAZO ARMADO")
        steps = 0
        while app.scene == "FORGE_1":
            app.update(1 / fps)
            steps += 1
        assert steps / fps == pytest.approx(Minigame.STAMP_SECONDS, abs=1.5 / fps), fps


def test_the_dev_bar_shows_the_frame_rate():
    app = App(start_scene="FORGE_1", dev=True, fps=144)
    app.draw()
    assert app.fps == 144


def test_the_customers_tremor_is_the_same_at_60_and_144_fps():
    slow = play_one_second("ATTACH_1", 60).minigame.model
    fast = play_one_second("ATTACH_1", 144).minigame.model
    assert slow.t == pytest.approx(fast.t) and slow.port() == pytest.approx(fast.port())
