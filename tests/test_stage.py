"""The isometric stage: staging data, art loading with palette swap, the caped placeholder,
dt-based walk-ins, and every reachable scene drawing without errors."""

import copy
import struct
import zlib

import pygame
import pytest

from game import art, config, explore, figures, script, stage
from game.state import GameState

MAGENTA = config.TRANSPARENT_RGB


def indexed_png(width, height, pixels, palette):
    """Minimal encoder for an 8-bit indexed PNG (color type 3), like GIMP exports."""
    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    rows = b"".join(b"\x00" + bytes(pixels[y * width:(y + 1) * width]) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", b"".join(bytes(c) for c in palette))
            + chunk(b"IDAT", zlib.compress(rows))
            + chunk(b"IEND", b""))


def clear_caches():
    art.clear_cache()
    figures.clear_cache()
    stage.clear_cache()


@pytest.fixture
def art_dir(tmp_path, monkeypatch):
    """An empty art folder: every art.load misses until a test writes a file."""
    monkeypatch.setattr(art, "ART_DIR", tmp_path)
    clear_caches()
    yield tmp_path
    clear_caches()


def rgb(surface, pos):
    return tuple(surface.get_at(pos))[:3]


# Staging.

def test_staging_names_real_scenes_and_known_people():
    for scene, spots in stage.STAGING.items():
        assert scene in script.SCENES, scene
        for spot in spots:
            assert spot.who in stage.PEOPLE, (scene, spot)
            assert spot.facing in figures.FACINGS, (scene, spot)
            assert spot.route in stage.ROUTES, (scene, spot)
            assert not stage.beyond_fence(spot.tile), (scene, spot)  # the fence would cover them
            x, y = stage.to_screen(*spot.tile)
            assert 16 <= x <= stage.STAGE_RECT.right - 16 and 72 <= y <= stage.STAGE_RECT.bottom - 4, (scene, spot)


def test_bust_labels():
    assert stage.bust_person("Anciano") == stage.ELDER
    assert stage.bust_person(script.ELDER_NAME) == stage.ELDER
    assert stage.bust_person("Soldado") == stage.SOLDIER
    assert stage.bust_person("Rebelde") == stage.REBEL
    assert stage.bust_person("Oficial") == stage.OFFICER
    for label in stage.NOT_PEOPLE:
        assert stage.bust_person(label) is None, label
    assert stage.bust_person("Alguien nuevo") is None   # renamed or new labels get no bust
    assert stage.bust_person(None) is None
    assert set(stage.BUSTS.values()) <= set(stage.PEOPLE)


def test_speaker_is_not_drawn_twice():
    st = stage.Stage()
    st.enter("D1_SOLDIER", GameState())          # the soldier talks: only his companion is outside
    assert [a.who for a in st.actors] == [stage.COMPANION]
    st.enter("D2_REBEL", GameState())            # the rebel at the back door is the bust
    assert st.actors == []
    st.enter("DECISION", GameState())            # nobody speaks: all three witnesses
    assert sorted(a.who for a in st.actors) == sorted([stage.ELDER, stage.SOLDIER, stage.COMPANION])


def test_unknown_scene_is_an_empty_street(art_dir):
    st = stage.Stage()
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    st.draw(canvas, "NO_SUCH_SCENE", GameState())
    assert st.actors == []
    assert rgb(canvas, (240, 120)) in config.PALETTES["day"]


def scene_samples():
    """One state per (scene, mood, speaker, people outside) on any path: every staging case."""
    seen = {}

    def visit(scene, s):
        spec = script.SCENES[scene]
        key = (scene, script.resolve(spec.mood, s), script.resolve(spec.speaker, s),
               tuple(spot.who for spot in stage.present(scene, s)))
        seen.setdefault(key, copy.copy(s))

    for _ in explore.explore(visit):
        pass
    return seen


def test_every_scene_enters_updates_and_draws(art_dir):
    samples = scene_samples()
    assert {key[0] for key in samples} == set(script.SCENES)
    st = stage.Stage()
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    for (scene, mood, label, _), s in samples.items():
        st.enter(scene, s)
        for _ in range(5):
            st.update(0.04)
        canvas.fill(MAGENTA)
        st.draw(canvas, scene, s)
        palette = config.PALETTES[mood]
        assert rgb(canvas, (240, 120)) in palette, scene
        assert rgb(canvas, (240, 300)) == MAGENTA, scene   # nothing below the counter's top
        bust_pixel = rgb(canvas, (stage.BUST_POS[0] + 73, stage.BUST_POS[1] + 50))  # the bust's face, or the street
        who = stage.bust_person(label)
        if who:
            assert bust_pixel == art.tinted(palette, figures.TINTS.get(who))[figures.INK], (scene, label)
        else:
            assert bust_pixel in palette, scene


def test_walk_ins_do_not_depend_on_fps():
    def positions(fps):
        st = stage.Stage()
        st.enter("DECISION", GameState())
        for _ in range(fps):
            st.update(1 / fps)
        return [(a.who, a.pos) for a in st.actors]

    slow, fast = positions(60), positions(144)
    assert [w for w, _ in slow] == [w for w, _ in fast]
    for (_, a), (_, b) in zip(slow, fast):
        assert a == pytest.approx(b, abs=1e-6)
    st = stage.Stage()
    st.enter("DECISION", GameState())
    assert any(a.pos != p for a, (_, p) in zip(st.actors, slow))  # they did move


def test_walk_ins_end_at_their_spots_idle():
    st = stage.Stage()
    st.enter("DECISION", GameState())
    for _ in range(600):
        st.update(1 / 60)
    for actor in st.actors:
        assert actor.pos == pytest.approx(actor.spot.tile)
        assert not actor.walking and actor.facing == actor.spot.facing


def test_long_frames_are_capped():
    capped, long = stage.Stage(), stage.Stage()
    capped.enter("DECISION", GameState())
    long.enter("DECISION", GameState())
    capped.update(config.MAX_FRAME_SECONDS)
    long.update(10.0)
    assert [a.pos for a in long.actors] == [a.pos for a in capped.actors]


def test_people_already_outside_stay():
    st = stage.Stage()
    st.enter("DECISION", GameState())
    for _ in range(600):
        st.update(1 / 60)
    st.enter("REFUSAL", GameState())
    assert all(not a.walking and a.visible for a in st.actors)


# art.load

def test_missing_art_is_none(art_dir):
    assert art.load("bust_nobody") is None
    assert art.load("bust_nobody", "night") is None


def test_broken_art_is_none(art_dir):
    (art_dir / "bust_broken.png").write_bytes(b"\x89PNG\r\n\x1a\nnot really a png")
    assert art.load("bust_broken") is None


def test_indexed_art_takes_each_moods_palette(art_dir):
    (art_dir / "swatch.png").write_bytes(indexed_png(6, 1, [0, 1, 2, 3, 4, 5], config.PALETTES["day"]))
    for mood, palette in config.PALETTES.items():
        image = art.load("swatch", mood)
        for index in range(5):
            assert rgb(image, (index, 0)) == palette[index], (mood, index)
        target = pygame.Surface((6, 1), 0, 32)
        target.fill((1, 2, 3))
        target.blit(image, (0, 0))
        assert rgb(target, (5, 0)) == (1, 2, 3)   # index 5 is transparent
        assert rgb(target, (2, 0)) == palette[2]


def test_rgba_art_is_used_as_is(art_dir):
    image = pygame.Surface((2, 1), pygame.SRCALPHA, 32)
    image.fill((10, 20, 30, 255))
    image.set_at((1, 0), (0, 0, 0, 0))
    pygame.image.save(image, str(art_dir / "photo.png"))
    for mood in config.PALETTES:
        loaded = art.load("photo", mood)
        assert rgb(loaded, (0, 0)) == (10, 20, 30)
        assert loaded.get_at((1, 0)).a == 0


# Figures.

def test_placeholder_clips(art_dir):
    clips = figures.actor("anyone", "day")
    assert set(clips) == {(c, f) for c in figures.CLIP_FRAMES for f in figures.FACINGS}
    for (clip, facing), c in clips.items():
        assert len(c.frames) == figures.CLIP_FRAMES[clip] == {"idle": 2, "walk": 4}[clip]
        assert c.fps == figures.CLIP_FPS[clip]
        assert c.anchor == figures.ANCHOR
        for frame in c.frames:
            assert frame.get_size() == (figures.FRAME_W, figures.FRAME_H)
    frames = clips[("idle", "sw")].frames + clips[("walk", "sw")].frames
    assert len({pygame.image.tobytes(f, "RGB") for f in frames}) == 6  # every frame differs


def test_placeholder_stands_on_its_anchor_about_32_px_tall(art_dir):
    frame = figures.actor("anyone", "day")[("idle", "sw")].frames[0]
    mask = pygame.mask.from_surface(frame)    # the colorkey is transparent
    box = mask.get_bounding_rects()[0]
    ax, ay = figures.ANCHOR
    assert 30 <= box.height <= 36
    assert box.bottom in (ay, ay + 1)          # the soles (and their outline) end on the ground line
    assert box.left < ax < box.right


def test_right_facings_mirror_the_left_ones(art_dir):
    clips = figures.actor("anyone", "night")
    for clip in figures.CLIP_FRAMES:
        for left, right in (("sw", "se"), ("nw", "ne")):
            for a, b in zip(clips[(clip, left)].frames, clips[(clip, right)].frames):
                flipped = pygame.transform.flip(a, True, False)
                assert pygame.image.tobytes(flipped, "RGB") == pygame.image.tobytes(b, "RGB")


def test_real_actor_sheet_is_used(art_dir):
    columns, rows = max(figures.CLIP_FRAMES.values()), len(figures.SHEET_ROWS)
    w, h = figures.FRAME_W, figures.FRAME_H
    pixels = [5] * (columns * w * rows * h)
    for row in range(rows):
        for col in range(columns):
            pixels[(row * h + 10) * columns * w + col * w + 3] = row % 5  # a dot per cell
    (art_dir / "actor_elder.png").write_bytes(indexed_png(columns * w, rows * h, pixels, config.PALETTES["day"]))
    clips = figures.actor("elder", "night")
    night = art.tinted(config.PALETTES["night"], figures.TINTS["elder"])  # Khalil's own green
    for row, (clip, view) in enumerate(figures.SHEET_ROWS):
        facing = "sw" if view == "front" else "nw"
        assert len(clips[(clip, facing)].frames) == figures.CLIP_FRAMES[clip]
        assert rgb(clips[(clip, facing)].frames[0], (3, 10)) == night[row % 5]
    assert rgb(clips[("idle", "se")].frames[0], (w - 4, 10)) == night[0]   # mirrored
    assert figures.actor("rebel", "night")[("idle", "sw")].frames[0].get_size() == (w, h)  # still the cape


def test_bust_placeholder_and_real_art(art_dir):
    assert figures.bust("rebel", "day").get_size() == figures.BUST_SIZE
    # A bust drawn at the old planned size, 160x200: centered, kept from the top, not scaled.
    pixels = [5] * (160 * 200)
    pixels[0 * 160 + 7] = 0          # top row, 7 px in: survives the 7 px crop on each side
    pixels[199 * 160 + 80] = 0       # bottom row: cropped
    (art_dir / "bust_soldier.png").write_bytes(indexed_png(160, 200, pixels, config.PALETTES["day"]))
    fitted = figures.bust("soldier", "day")
    assert fitted.get_size() == figures.BUST_SIZE
    assert rgb(fitted, (0, 0)) == art.tinted(config.PALETTES["day"], figures.TINTS["soldier"])[0]  # his blue ink


def test_fit_rules():
    small = pygame.Surface((100, 80), 0, 32)
    small.fill((9, 9, 9))
    out = figures.fit(small)
    assert rgb(out, (73, 145)) == (9, 9, 9)           # stands on the slot's bottom
    assert rgb(out, (73, 10)) == MAGENTA              # transparent above
    double = pygame.Surface((292, 292), 0, 32)
    double.fill((7, 7, 7))
    double.fill((200, 0, 0), (0, 0, 2, 2))
    out = figures.fit(double)
    assert rgb(out, (0, 0)) == (200, 0, 0) and rgb(out, (1, 1)) == (7, 7, 7)  # halved, not cropped


def test_bg_street_art_replaces_the_drawn_street(art_dir):
    pixels = [1] * (480 * 254)
    (art_dir / "bg_street.png").write_bytes(indexed_png(480, 254, pixels, config.PALETTES["day"]))
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    st = stage.Stage()
    st.draw(canvas, "NIGHT_1", GameState())
    assert rgb(canvas, (400, 150)) == config.PALETTES["night"][1]
    assert stage.props("night") == []


def test_a_bg_street_of_the_old_size_is_ignored(art_dir):
    """A 480x196 street (the V3 layout) would leave the view's bottom rows undrawn."""
    pixels = [1] * (480 * 196)
    (art_dir / "bg_street.png").write_bytes(indexed_png(480, 196, pixels, config.PALETTES["day"]))
    assert stage.painted_street("day") is None
    assert stage.street_layers("day")[1] is not None  # the code street, with its fence layer
    assert stage.props("day") != []


# Each person's coloring.

def test_a_tint_leans_toward_its_hue_but_keeps_the_moods_order():
    blue = art.Tint((60, 100, 190))
    for mood, palette in config.PALETTES.items():
        tinted = art.tinted(palette, blue)
        assert [art.luma(c) for c in tinted[:4]] == sorted(art.luma(c) for c in tinted[:4]), mood  # ink to light
        assert tinted[4:] == palette[4:]                          # the accent and the transparent key
        assert all(c[2] > c[0] for c in tinted[1:4]), mood         # bluer than red, past the ink
    assert art.tinted(config.PALETTES["day"], None) == config.PALETTES["day"]


def hue_of(surface):
    """The mean color of a surface's opaque, non-key pixels."""
    pixels = [tuple(surface.get_at((x, y)))[:3] for x in range(0, surface.get_width(), 3)
              for y in range(0, surface.get_height(), 3)]
    pixels = [p for p in pixels if p != MAGENTA and surface.get_at((0, 0)) is not None]
    return tuple(sum(p[k] for p in pixels) / len(pixels) for k in range(3))


def test_the_soldier_is_blue_the_rebel_dark_green_khalil_a_lighter_green(art_dir):
    soldier, rebel, elder = (hue_of(art.recolor(figures.bust_frame(), "day", figures.TINTS[who]))
                             for who in ("soldier", "rebel", "elder"))
    assert soldier[2] > soldier[0] and soldier[2] > soldier[1] * 0.9   # blue
    assert rebel[1] > rebel[0] and rebel[1] > rebel[2]                  # green
    assert elder[1] > elder[0] and elder[1] > elder[2]
    assert art.luma(elder) > art.luma(rebel)                            # Khalil lighter, the rebel darker
    companion = hue_of(art.recolor(figures.bust_frame(), "day", figures.TINTS["companion"]))
    assert companion[2] > companion[1] and companion[0] > soldier[0]    # blue, redder than the soldier's
    assert "officer" not in figures.TINTS                               # the rest keep the mood's colors


def test_the_tint_reaches_real_art_and_the_street_figures(art_dir):
    (art_dir / "bust_elder.png").write_bytes(indexed_png(1, 1, [2], config.PALETTES["day"]))
    mid = art.tinted(config.PALETTES["night"], figures.TINTS["elder"])[2]
    assert rgb(figures.bust("elder", "night"), (72, 145)) == mid       # stood on the slot's bottom, centered
    frame = figures.actor("rebel", "day")[("idle", "sw")].frames[0]
    colors = {rgb(frame, (x, y)) for x in range(figures.FRAME_W) for y in range(figures.FRAME_H)}
    assert set(art.tinted(config.PALETTES["day"], figures.TINTS["rebel"])[:4]) & colors


def test_the_photo_busts_are_146_px_indexed_files_in_coarse_pixels():
    """The soldier's, Khalil's and the rebel's busts come from model photos: head to waist, the slot's
    height but narrower (they take less room), 2x2 blocks, 4 tones."""
    for who in ("soldier", "elder", "rebel", "companion"):
        image = pygame.image.load(str(art.ART_DIR / f"bust_{who}.png"))
        w, h = image.get_size()
        assert h == figures.BUST_SIZE[1] and w <= 110 and w % 2 == 0 and art.is_indexed(image), who
        grid = [[image.get_at_mapped((x, y)) for x in range(w)] for y in range(h)]
        assert {i for row in grid for i in row} <= {0, 1, 2, 3, config.TRANSPARENT_INDEX}, who
        assert all(grid[y][x] == grid[y - y % 2][x - x % 2] for y in range(h) for x in range(w)), who
        assert figures.bust(who, "day").get_size() == figures.BUST_SIZE, who  # centred in the slot


def test_the_rebel_before_he_has_a_name():
    assert stage.bust_person("???") == "rebel"


def test_the_bench_arms_keep_more_detail_than_the_busts():
    """arm_new and arm_old: 200 px tall indexed sprites in the 4 tones, at single pixels (not 4x4 blocks)."""
    for name in ("arm_new", "arm_old"):
        image = pygame.image.load(str(art.ART_DIR / f"{name}.png"))
        assert image.get_height() == 200 and art.is_indexed(image), name
        grid = [[image.get_at_mapped((x, y)) for x in range(image.get_width())] for y in range(200)]
        assert {i for row in grid for i in row} <= {0, 1, 2, 3, config.TRANSPARENT_INDEX}, name
        assert any(grid[y][x] != grid[y - y % 4][x - x % 4] for y in range(200) for x in range(image.get_width())), name


def test_once_they_have_an_arm_their_bust_wears_it():
    s = GameState()
    assert stage.arm_of("soldier", s) is None and stage.arm_of("elder", s) is None
    s.first, s.soldier_served = "soldier", True
    assert stage.arm_of("soldier", s) == "new"
    s.elder_served = True
    assert stage.arm_of("elder", s) == "old"            # the repaired spare
    assert stage.arm_of("rebel", s) is None
    for who in ("soldier", "elder"):
        for arm in ("new", "old"):
            assert art.load(f"bust_{who}_{arm}") is not None, (who, arm)
            assert figures.bust(who, "day", arm).get_size() == figures.BUST_SIZE
        assert figures.bust(who, "day", "new") is not figures.bust(who, "day")
