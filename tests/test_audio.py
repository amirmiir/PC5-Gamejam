"""Sound: every cue the game asks for is a known id, events fire their cues, and the mixer
plays real files but never crashes without them. SDL's dummy audio driver keeps it silent."""

import wave

import numpy as np
import pygame
import pytest

from game import audio, config, cues, dialogue, explore, script, stage
from game.minigames.bench import ORDER, time_for
from main import App, main


@pytest.fixture
def heard(monkeypatch):
    recorder = audio.Recorder()
    monkeypatch.setattr(audio, "engine", recorder)
    return recorder


def write_tone(path, seconds=0.3, hz=330):
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.linspace(0, seconds, int(44100 * seconds), endpoint=False)
    data = (np.sin(2 * np.pi * hz * t) * 6000).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(data.tobytes())


# What plays when.

def test_every_scene_cue_and_bed_on_every_path_is_a_known_id():
    def check(scene, s):
        for cue_id, delay in cues.scene_cue(scene, s):
            assert cue_id in audio.KIND and delay >= 0, (scene, cue_id, delay)
        music, ambience = cues.beds(scene, script.resolve(script.SCENES[scene].mood, s))
        for cue_id in music + (ambience,):
            assert cue_id is None or cue_id in audio.KIND, (scene, cue_id)

    for _ in explore.explore(visit=check):
        pass


def test_the_cue_tables_only_name_known_ids():
    named = (set(cues.MUSIC_FOR_MOOD.values()) | set(cues.AMBIENCE_FOR_MOOD.values()) | set(cues.TITLE_MUSIC)
             | set(cues.TOOL_CUES.values()) | set(cues.OPTION_CUES.values())
             | {c for c in cues.SCENE_CUES.values() if isinstance(c, str)}
             | {c for v in cues.SCENE_CUES.values() if isinstance(v, list) for c, _ in v})
    assert named - {None} <= set(audio.KIND)
    assert set(cues.TOOL_CUES) == set(ORDER)


def test_a_scene_sets_its_beds_and_plays_its_cue(heard):
    app = App(start_scene="D1_NEWS")
    app.enter("D1_NEWS")
    assert ("music", ("music_day",)) in heard.calls
    assert ("ambience", "amb_workshop_day") in heard.calls
    assert "sfx_newspaper" in heard.cues()


def test_each_new_voice_whispers_and_adds_a_rumor_layer(heard):
    for choices, s, _, _ in explore.explore():
        if len(script.rules.night2_voices(s)) == 2:
            app = App()
            _, app.state = explore.replay(choices, stop_at="NIGHT_2")
            app.enter("NIGHT_2")
            assert "sfx_voice_join" in heard.cues() and ("rumor", 2) in heard.calls
            heard.calls.clear()
            app.enter("NIGHT_2")  # the same two voices again: no new whisper
            assert "sfx_voice_join" not in heard.cues()
            break


def test_choices_confirm_and_the_bribe_clinks(heard):
    app = App(start_scene="REFUSAL")
    while not app.options:
        app.on_key(pygame.K_SPACE)  # the pages, typed out and turned
    heard.calls.clear()
    app.on_key(pygame.K_1)
    assert "sfx_coin" in heard.cues() and "ui_confirm" not in heard.cues()
    app = App(start_scene="D1_ELDER")
    heard.calls.clear()
    app.on_key(pygame.K_SPACE)  # the rest of the page: no sound
    assert "ui_text_advance" not in heard.cues()
    app.on_key(pygame.K_SPACE)  # the next page
    assert "ui_text_advance" in heard.cues()


def test_the_bench_charges_hits_and_finishes_with_sound(heard):
    app = App(start_scene="FORGE_1")
    game = app.minigame
    game.select("rivet")
    app.on_key(pygame.K_SPACE)
    assert ("loop", "sfx_charge") in heard.calls
    game.charge_time = time_for("rivet", 2.0)
    app.on_key_up(pygame.K_SPACE)
    assert ("stop_loop", "sfx_charge") in heard.calls and "sfx_tool_rivet" in heard.cues()
    game.model.coal = 1
    app.on_key(pygame.K_SPACE)
    app.on_key_up(pygame.K_SPACE)  # the last coal, outside the circle: it cracks
    assert "sfx_bench_crack" in heard.cues()


def test_bolts_the_ledger_and_the_mark_have_their_sounds(heard, monkeypatch):
    monkeypatch.setattr(config, "ATTACH_STYLE", "needle")
    app = App(start_scene="ATTACH_1")
    app.minigame.t = 0.25 / 0.55
    app.on_key(pygame.K_SPACE)
    assert heard.cues()[-1] == "sfx_bolt_clean"
    app = App(start_scene="NIGHT_1")
    app.on_key(pygame.K_1)
    app.on_key(pygame.K_RETURN)
    assert "sfx_tick_box" in heard.cues() and heard.cues()[-1] == "sfx_ledger_close"
    app = App(start_scene="MARK")
    heard.calls.clear()
    rects = app.minigame.rects
    app.minigame.handle_mouse("move", rects[2].center, False)
    app.minigame.handle_mouse("move", rects[2].center, False)  # the same plate: one click only
    assert heard.cues().count("ui_select") == 1
    app.on_key(pygame.K_RIGHT)
    assert heard.cues().count("ui_select") == 2
    app.minigame.handle_mouse("down", rects[3].center, True)
    assert heard.cues()[-1] == "sfx_engrave_stroke" and not any(k == "loop" for k, _ in heard.calls)


def test_the_recorder_rejects_unknown_ids():
    with pytest.raises(KeyError):
        audio.Recorder().cue("sfx_typo")


# The real mixer.

@pytest.fixture
def mixer():
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    assert pygame.mixer.get_init()
    yield
    pygame.mixer.stop()
    pygame.mixer.music.stop()


def test_without_files_everything_is_silent_and_safe(mixer, tmp_path):
    m = audio.Mixer(tmp_path)
    m.cue("sfx_coin")
    m.loop("sfx_charge")
    m.stop_loop("sfx_charge")
    m.music("music_title", "music_night")
    m.ambience("amb_night")
    m.rumor(3)
    m.update(0.1)
    m.set_level(0.3)
    assert not any(m.report().values())
    assert not pygame.mixer.music.get_busy()


def test_files_named_after_ids_play(mixer, tmp_path):
    write_tone(tmp_path / "sfx" / "sfx_coin.wav")
    write_tone(tmp_path / "music" / "music_night.wav", seconds=2)
    write_tone(tmp_path / "amb" / "amb_night.wav", seconds=2)
    write_tone(tmp_path / "amb" / "amb_rumor_1.wav", seconds=2)
    m = audio.Mixer(tmp_path)
    m.cue("sfx_coin")
    assert pygame.mixer.get_busy()
    m.music("music_title", "music_night")  # no title music: falls back to the night
    m.ambience("amb_night")
    m.update(0.0)
    assert m.current_music == "music_night" and pygame.mixer.music.get_busy()
    assert pygame.mixer.Channel(audio.AMB_CHANNEL).get_busy()
    m.rumor(1)
    assert pygame.mixer.Channel(audio.RUMOR_CHANNELS[0]).get_busy()
    assert not pygame.mixer.Channel(audio.RUMOR_CHANNELS[1]).get_busy()
    m.set_level(0.0)
    assert pygame.mixer.music.get_volume() == 0


def test_a_broken_file_plays_as_silence(mixer, tmp_path):
    (tmp_path / "sfx").mkdir()
    (tmp_path / "sfx" / "sfx_coin.ogg").write_bytes(b"not audio")
    m = audio.Mixer(tmp_path)
    m.cue("sfx_coin")
    assert m.sound("sfx_coin") is None


def test_a_cue_rotates_its_takes_never_the_same_twice(mixer, tmp_path):
    for suffix in ("", "_2", "_3"):
        write_tone(tmp_path / "sfx" / f"sfx_coin{suffix}.wav", seconds=0.05)
    m = audio.Mixer(tmp_path)
    assert len(m.takes["sfx_coin"]) == 3 and m.report()["sfx_coin"].name == "sfx_coin.wav"
    played = []
    for _ in range(30):
        m.cue("sfx_coin")  # the code names the plain id
        played.append(m.last_take["sfx_coin"])
    assert len(set(played)) == 3
    assert all(a != b for a, b in zip(played, played[1:]))


def test_a_single_take_still_plays_every_time(mixer, tmp_path):
    write_tone(tmp_path / "sfx" / "sfx_coin_2.wav", seconds=0.05)  # only a second take: it counts
    m = audio.Mixer(tmp_path)
    m.cue("sfx_coin")
    m.cue("sfx_coin")
    assert m.last_take["sfx_coin"].name == "sfx_coin_2.wav" and audio.find("sfx_coin", tmp_path)


def test_a_delayed_cue_waits_for_update_and_can_be_dropped(mixer, tmp_path):
    write_tone(tmp_path / "sfx" / "sfx_coin.wav")
    m = audio.Mixer(tmp_path)
    m.cue("sfx_coin", delay=0.5)
    assert not pygame.mixer.get_busy() and m.delayed
    m.update(0.3)
    assert not pygame.mixer.get_busy()
    m.update(0.3)
    assert pygame.mixer.get_busy() and not m.delayed
    m.cue("sfx_coin", delay=0.5)
    m.clear_delayed()
    m.update(1.0)
    assert not m.delayed
    audio.Silent().cue("sfx_coin", delay=1.0)  # the silent engine takes the delay too


def test_a_scene_change_drops_the_cues_still_waiting(heard):
    app = App(start_scene="D1_NEWS")
    heard.calls.clear()
    app.enter("D1_ELDER")
    assert ("clear_delayed", None) in heard.calls


def test_each_id_can_be_quieter_than_its_mix(mixer, tmp_path):
    m = audio.Mixer(tmp_path)
    m.level = 1.0
    assert m.volume("ui_select") == pytest.approx(config.AUDIO_MIX["sfx"] * 0.3)
    assert m.volume("sfx_coin") == pytest.approx(config.AUDIO_MIX["sfx"])
    assert set(config.SFX_VOLUME) <= set(audio.KIND)


# The settings and the check.

def test_ajustes_cycles_the_sound_level():
    app = App()
    app.on_key(pygame.K_s)
    first = audio.engine.level
    app.on_key(pygame.K_3)
    assert audio.engine.level != first
    app.draw()
    while audio.engine.level != first:
        app.on_key(pygame.K_3)


def test_audio_check_lists_every_id(capsys):
    main(["--audio-check"])
    out = capsys.readouterr().out
    assert all(cue_id in out for cue_id in audio.CUES)


# The attach: pain by how many bolts went too tight, then the servo.

def test_the_pain_grows_with_each_miss():
    from game.minigames.fit import pain_cue
    assert [pain_cue("elder", n) for n in (1, 2, 3, 4)] == [
        "sfx_pain_elder", "sfx_pain_repeat_elder", "sfx_pain_strong_elder", "sfx_pain_strong_elder"]
    assert pain_cue("soldier", 2) == "sfx_pain_repeat_soldier"
    assert all(pain_cue(w, n) in audio.KIND for w in ("elder", "soldier", None) for n in range(5))


def test_each_tight_bolt_hurts_more_and_the_arm_ends_with_its_servo(heard):
    app = App(start_scene="ATTACH_2")  # the spare: two studs, the old servo
    game = app.minigame
    game.model.forced = 0
    game.model.phase, game.model.bolts = "tighten", {0: None, 1: None}
    for _ in range(2):
        game.press()
        game.model.torque = 2.0  # past the limit: the bolt locks too tight
        game.release()
    pains = [c for c in heard.cues() if c.startswith("sfx_pain")]
    assert pains == [f"sfx_pain_{game.who}", f"sfx_pain_repeat_{game.who}"]
    assert ("sfx_servo_old", 0.4) in heard.timed and "sfx_breath_relief" not in heard.cues()


def test_a_clean_attach_sighs_with_relief(heard):
    app = App(start_scene="ATTACH_1")
    game = app.minigame
    game.model.forced, game.model.phase, game.model.bolts = 0, "done", {0: "clean"}
    heard.timed.clear()
    game.check_done()
    assert heard.timeline() == [("ui_stamp", 0.0), ("sfx_servo_new", 0.4), ("sfx_breath_relief", 0.8)]


# The bench.

def test_the_wire_hums_and_twitches_and_every_hit_burns_coal(heard):
    app = App(start_scene="FORGE_1")
    game = app.minigame
    assert ("ambience", "amb_forge") in heard.calls and not any(k == "loop" for k, _ in heard.calls)
    game.select("wire")
    game.press()
    assert ("loop", "sfx_wire_hum") in heard.calls
    game.charge_time = time_for("wire", 2.0)
    game.release()
    assert ("stop_loop", "sfx_wire_hum") in heard.calls
    assert ("sfx_coal_burn", 0.15) in heard.timed and ("sfx_nerve_twitch", 0.35) in heard.timed
    heard.timed.clear()
    game.select("rivet")
    game.press()
    game.release()
    assert ("loop", "sfx_charge") in heard.calls and ("stop_loop", "sfx_charge") in heard.calls
    assert ("sfx_coal_burn", 0.15) in heard.timed and "sfx_nerve_twitch" not in dict(heard.timed)


# The story: cues that wait their turn.

def test_night_2_hears_the_shots_then_the_note_then_the_girl():
    seen = {}

    def visit(scene, s):
        if scene == "NIGHT_2":
            key = (script.rules.gun_crossed(s), bool(script.rules.night2_voices(s)), script.family_status(s))
            seen.setdefault(key, cues.scene_cue(scene, s))

    for _ in explore.explore(visit=visit):
        pass
    assert any(gun for gun, _, _ in seen)
    for (gun, voices, status), timeline in seen.items():
        delays = [d for _, d in timeline]
        assert delays == sorted(delays), timeline
        note_at = 2.8 if gun else 0.0
        if gun:
            assert timeline[0] == ("sfx_shots_far", 0.0)
        if voices:
            assert ("sfx_note_under_door", note_at) in timeline
        family = {"grave": "sfx_cough_hard", "crítica": "sfx_breath_fever"}.get(status)
        if family:
            assert timeline[-1] == (family, note_at + 2.0)


def test_the_app_plays_night_2_in_order(heard):
    for choices, _, _, _ in explore.explore():
        app = App()
        scene, app.state = explore.replay(choices, stop_at="NIGHT_2")
        if scene != "NIGHT_2" or not script.rules.gun_crossed(app.state):
            continue
        heard.timed.clear()
        app.enter("NIGHT_2")
        ids = [c for c, _ in heard.timeline()]
        assert ids[0] == "sfx_shots_far" and ids.index("sfx_shots_far") < ids.index("sfx_note_under_door")
        assert ("sfx_note_under_door", 2.8) in heard.timed
        break
    else:
        pytest.fail("no run where the pistol crossed reaches night 2")


def test_the_title_night_1_and_the_interrogation_have_their_steps():
    from game.state import GameState
    s = GameState()
    assert cues.scene_cue("TITLE", s) == [("sfx_cough_light", 4.0)]
    assert cues.scene_cue("NIGHT_1", s) == [("sfx_cough_light", 1.5)]
    assert [c for c, _ in cues.scene_cue("INTERROGATION", s)] == ["sfx_door_front", "sfx_boots", "sfx_throat_officer"]
    assert cues.scene_cue("QUIET", s) == []  # the pistol didn't cross: no pouch, no food


def test_the_mark_modal_slips_its_paper(heard):
    app = App(start_scene="D2_REBEL")
    for _ in range(200):
        if app.mark_modal:
            break
        app.on_key(pygame.K_SPACE)
    assert app.mark_modal and "sfx_paper_slip" in heard.cues()


# Voices.

def test_a_spoken_page_murmurs_in_its_speakers_voice_once(heard):
    app = App(start_scene="D1_ELDER")
    lines = app.ui.page_lines(app.scene, app.state, app.page)
    label = script.resolve(script.SCENES[app.scene].speaker, app.state)
    voice = cues.VOICE_CUES.get(stage.bust_person(label))
    spoken = dialogue.tone(lines[0]) == "speech"
    babbles = [c for c in heard.cues() if c.startswith("sfx_babble")]
    assert babbles == ([voice] if spoken and voice else [])
    heard.calls.clear()
    app.on_key(pygame.K_SPACE)  # the rest of the page: no new murmur
    assert not any(c.startswith("sfx_babble") for c in heard.cues())


def test_every_spoken_page_on_every_path_has_a_voice_or_none(heard):
    """The companion and the narration stay quiet; the others murmur in their own voice."""
    app = App()
    murmured = set()
    for scene in ("D1_ELDER", "D1_SOLDIER", "D2_REBEL", "INTERROGATION"):
        app.enter(scene)
        for page in range(app.ui.page_count(scene, app.state)):
            app.page = page
            heard.calls.clear()
            app.babble()
            label = script.resolve(script.SCENES[scene].speaker, app.state)
            person = stage.bust_person(label)
            babbles = [c for c in heard.cues() if c.startswith("sfx_babble")]
            first = app.ui.page_lines(scene, app.state, page)[0]
            if dialogue.tone(first) == "speech" and person in cues.VOICE_CUES:
                assert babbles == [cues.VOICE_CUES[person]], (scene, page)
                murmured.add(babbles[0])
            else:
                assert babbles == [], (scene, page)
    assert murmured  # somebody speaks


def test_the_client_strip_barks_once(heard):
    assert set(cues.BARK_CUES.values()) <= set(audio.KIND)
    app = App(start_scene="ATTACH_1")
    line = script.reaction("ATTACH_1", app.state)[1]
    for _ in range(5):
        app.update(0.016)
    assert heard.cues().count(cues.BARK_CUES[line]) == 1


# The ledger, the newspapers and the frost.

def test_the_ledger_counts_lights_the_stove_and_refuses_what_it_cant_pay(heard):
    app = App(start_scene="NIGHT_1")
    game = app.minigame
    assert "sfx_coins_count" in heard.cues()
    if game.model.heat:
        game.tick("heat")  # off: a tick, no stove
        assert heard.cues()[-1] == "sfx_tick_box"
    game.tick("heat")
    assert heard.cues()[-2:] == ["sfx_tick_box", "sfx_stove_on"] or heard.cues()[-1] == "ui_denied"
    game.state.coins = 0
    game.model.food = game.model.heat = False
    game.tick("food")  # nothing left to pay a dinner with
    assert heard.cues()[-1] == "ui_denied"


def test_putting_the_newspaper_down_turns_its_page(heard):
    app = App(start_scene="D1_NEWS")
    heard.calls.clear()
    app.go()
    assert "sfx_newspaper_turn" in heard.cues()


def test_nights_2_and_3_are_frost_not_night():
    assert cues.beds("NIGHT_2", "night")[1] == "amb_frost"
    assert cues.beds("NIGHT_3", "night")[1] == "amb_frost"
    assert cues.beds("NIGHT_1", "night")[1] == "amb_night"


def test_caught_hears_the_volley_before_the_sting():
    endings = {}

    def visit(scene, s):
        if scene == "ENDING":
            endings.setdefault(script.rules.ending(s), cues.scene_cue(scene, s))

    for _ in explore.explore(visit=visit):
        pass
    assert endings["lose_caught"] == [("sfx_volley_far", 0.0), ("sting_lose", 2.5)]
    assert all("sfx_volley_far" not in dict(t) for e, t in endings.items() if e != "lose_caught")
