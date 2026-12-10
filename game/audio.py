"""Sound by id: the code asks for a cue, and a file named after the id plays it.

Files go in assets/audio/{music,amb,sfx}/<id>.ogg (or .wav). The game never depends on them:
with no audio device, no files, or a broken file, it plays exactly the same, in silence.
A cue may have up to three takes, <id>, <id>_2 and <id>_3: each play picks one at random, never
the same twice in a row. The code always names the plain id. A cue can wait (`delay` seconds):
`update` counts it down, and a scene change drops what is still waiting (`clear_delayed`).

The code talks to the module functions (cue, loop, music, ...). They forward to `engine`:
`Silent` until the app starts the real `Mixer`; tests swap in a `Recorder`.
`uv run main.py --audio-check` lists which ids have a file.
"""

import random
from pathlib import Path

import pygame

from game import config

ROOT = Path(__file__).resolve().parent.parent / "assets" / "audio"
FOLDERS = ("music", "amb", "sfx")
EXTENSIONS = (".ogg", ".wav")
TAKES = ("", "_2", "_3")  # file suffixes of a cue's takes

# Every id the game can ask for, by kind. File names = ids (see my-docs/prompts/audio-research.md).
MUSIC = ("music_title", "music_day", "music_night", "music_consequence")
AMBIENCE = ("amb_workshop_day", "amb_night", "amb_rumor_1", "amb_rumor_2", "amb_rumor_3",
            "amb_forge", "amb_frost")
STINGS = ("sting_tiger", "sting_win", "sting_lose")
SFX = (
    "ui_select", "ui_confirm", "ui_text_advance", "ui_stamp",
    "sfx_newspaper", "sfx_door_front", "sfx_knock_back", "sfx_knock_night", "sfx_note_under_door",
    "sfx_box_open", "sfx_pistol_assemble", "sfx_checkpoint", "sfx_cough", "sfx_voice_join",
    "sfx_tool_rivet", "sfx_tool_solder", "sfx_tool_wire", "sfx_tool_file", "sfx_charge",
    "sfx_bench_done", "sfx_bench_crack",
    "sfx_bolt_clean", "sfx_bolt_tight", "sfx_needle",
    "sfx_seat", "sfx_pain", "sfx_wrench", "sfx_torque_click",
    "sfx_engrave_stroke", "sfx_mark_send",
    "sfx_coin", "sfx_tick_box", "sfx_ledger_close",
    # The family, the town and the night (my-docs/sound-list.md).
    "sfx_cough_light", "sfx_cough_hard", "sfx_breath_fever",
    "sfx_shots_far", "sfx_volley_far", "sfx_coin_pouch", "sfx_food_bundle",
    "sfx_boots", "sfx_throat_officer", "sfx_paper_slip",
    # Voices: a babble under each spoken page, and the client strip's barks.
    "sfx_babble_elder", "sfx_babble_soldier", "sfx_babble_rebel", "sfx_babble_officer",
    "sfx_bark_grateful", "sfx_bark_envy", "sfx_bark_bitter", "sfx_bark_scoff",
    # The attach: pain by the bolts locked too tight, the seat, the servos.
    "sfx_pain_elder", "sfx_pain_soldier", "sfx_pain_repeat_elder", "sfx_pain_repeat_soldier",
    "sfx_pain_strong_elder", "sfx_pain_strong_soldier",
    "sfx_breath_hiss", "sfx_breath_relief", "sfx_servo_new", "sfx_servo_old",
    # The bench.
    "sfx_coal_burn", "sfx_nerve_twitch", "sfx_wire_hum",
    # The ledger and the newspapers.
    "sfx_stove_on", "ui_denied", "sfx_coins_count", "sfx_newspaper_turn",
)
KIND = {**{i: "music" for i in MUSIC}, **{i: "amb" for i in AMBIENCE},
        **{i: "sting" for i in STINGS}, **{i: "sfx" for i in SFX}}
CUES = tuple(KIND)

# Reserved channels: three rumor layers, the ambience bed, and one loop (the bench's charge).
RUMOR_CHANNELS = (0, 1, 2)
AMB_CHANNEL = 3
LOOP_CHANNEL = 4
RESERVED = 5
CHANNELS = 16
FADE_MS = 600


def find_file(name: str, root: Path = ROOT) -> Path | None:
    for folder in FOLDERS:
        for ext in EXTENSIONS:
            path = root / folder / f"{name}{ext}"
            if path.is_file():
                return path
    return None


def takes(cue_id: str, root: Path = ROOT) -> list[Path]:
    """The cue's files: <id>, <id>_2, <id>_3, those that exist."""
    return [path for suffix in TAKES if (path := find_file(f"{cue_id}{suffix}", root))]


def find(cue_id: str, root: Path = ROOT) -> Path | None:
    found = takes(cue_id, root)
    return found[0] if found else None


class Silent:
    """No sound at all: the default, and what runs when there's no audio device."""

    level = 1.0

    def cue(self, cue_id: str, delay: float = 0.0) -> None: ...
    def clear_delayed(self) -> None: ...
    def loop(self, cue_id: str) -> None: ...
    def stop_loop(self, cue_id: str) -> None: ...
    def music(self, *cue_ids: str | None) -> None: ...
    def ambience(self, cue_id: str | None) -> None: ...
    def rumor(self, voices: int) -> None: ...
    def update(self, dt: float) -> None: ...

    def set_level(self, level: float) -> None:
        self.level = level


class Recorder(Silent):
    """For tests: remembers every call, and rejects ids that aren't in CUES. Every cue, delayed
    or not, goes into `calls` as it is asked for; `timed` keeps each one with its delay."""

    def __init__(self):
        self.calls: list[tuple[str, object]] = []
        self.timed: list[tuple[str, float]] = []

    def _record(self, kind, value):
        for cue_id in value if isinstance(value, tuple) else (value,):
            if cue_id is not None and cue_id not in KIND:
                raise KeyError(f"unknown audio cue {cue_id!r}")
        self.calls.append((kind, value))

    def cue(self, cue_id, delay=0.0):
        self._record("cue", cue_id)
        self.timed.append((cue_id, delay))

    def clear_delayed(self): self.calls.append(("clear_delayed", None))
    def loop(self, cue_id): self._record("loop", cue_id)
    def stop_loop(self, cue_id): self._record("stop_loop", cue_id)
    def music(self, *cue_ids): self._record("music", cue_ids)
    def ambience(self, cue_id): self._record("ambience", cue_id)
    def rumor(self, voices): self.calls.append(("rumor", voices))

    def cues(self) -> list[str]:
        return [value for kind, value in self.calls if kind == "cue"]

    def timeline(self) -> list[tuple[str, float]]:
        """The cues in the order they would sound: by delay, then as asked for."""
        return sorted(self.timed, key=lambda item: item[1])


class Mixer(Silent):
    """The real thing, on pygame.mixer. Every failure turns into silence, never a crash."""

    def __init__(self, root: Path = ROOT):
        self.root = root
        self.takes = {cue_id: takes(cue_id, root) for cue_id in CUES}
        self.paths = {cue_id: (found[0] if found else None) for cue_id, found in self.takes.items()}
        self.sounds: dict[Path, pygame.mixer.Sound | None] = {}
        self.last_take: dict[str, Path] = {}
        self.delayed: list[list] = []  # [seconds left, cue id], counted down in update()
        self.rng = random.Random(config.RANDOM_SEED)
        self.level = config.SOUND_LEVELS[0]
        self.current_music: str | None = None
        self.pending_music: str | None = None
        self.current_amb: str | None = None
        self.pending_amb: str | None = None
        self.loop_id: str | None = None
        pygame.mixer.set_num_channels(CHANNELS)
        pygame.mixer.set_reserved(RESERVED)

    # Loading.

    def load(self, path: Path | None) -> pygame.mixer.Sound | None:
        if path is None:
            return None
        if path not in self.sounds:
            try:
                self.sounds[path] = pygame.mixer.Sound(str(path))
            except pygame.error:
                self.sounds[path] = None  # a broken file plays as silence
        return self.sounds[path]

    def sound(self, cue_id: str) -> pygame.mixer.Sound | None:
        """The cue's first take (loops and beds always use it)."""
        return self.load(self.paths.get(cue_id))

    def take(self, cue_id: str) -> Path | None:
        """One of the cue's takes at random, never the one that played last time."""
        options = self.takes.get(cue_id) or []
        if len(options) > 1:
            options = [path for path in options if path != self.last_take.get(cue_id)]
        if not options:
            return None
        path = self.rng.choice(options)
        self.last_take[cue_id] = path
        return path

    def volume(self, cue_id: str) -> float:
        return self.level * config.AUDIO_MIX[KIND[cue_id]] * config.SFX_VOLUME.get(cue_id, 1.0)

    # One-shots and the minigame loop.

    def cue(self, cue_id: str, delay: float = 0.0) -> None:
        if delay > 0:
            self.delayed.append([delay, cue_id])
            return
        snd = self.load(self.take(cue_id))
        if snd:
            channel = snd.play()
            if channel:
                channel.set_volume(self.volume(cue_id))

    def clear_delayed(self) -> None:
        self.delayed.clear()

    def loop(self, cue_id: str) -> None:
        snd = self.sound(cue_id)
        if snd:
            channel = pygame.mixer.Channel(LOOP_CHANNEL)
            channel.play(snd, loops=-1)
            channel.set_volume(self.volume(cue_id))
            self.loop_id = cue_id

    def stop_loop(self, cue_id: str) -> None:
        if self.loop_id == cue_id:
            pygame.mixer.Channel(LOOP_CHANNEL).fadeout(120)
            self.loop_id = None

    # Beds: music (streamed) and ambience (a looping channel), crossfaded in update().

    def music(self, *cue_ids: str | None) -> None:
        """The first id with a file plays (so music_title can fall back to music_night). None stops."""
        target = next((c for c in cue_ids if c and self.paths.get(c)), None)
        if target == self.current_music and self.pending_music is None:
            return
        self.pending_music = target
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.fadeout(FADE_MS)
        self.current_music = target

    def ambience(self, cue_id: str | None) -> None:
        target = cue_id if cue_id and self.sound(cue_id) else None
        if target == self.current_amb:
            return
        channel = pygame.mixer.Channel(AMB_CHANNEL)
        if channel.get_busy():
            channel.fadeout(FADE_MS)
        self.current_amb = self.pending_amb = target

    def rumor(self, voices: int) -> None:
        """One murmur layer per voice against you: the town gets louder as the tiger grows."""
        for layer, index in enumerate(RUMOR_CHANNELS, start=1):
            channel = pygame.mixer.Channel(index)
            snd = self.sound(f"amb_rumor_{layer}")
            if layer <= voices and snd and not channel.get_busy():
                channel.play(snd, loops=-1, fade_ms=FADE_MS * 2)
                channel.set_volume(self.volume(f"amb_rumor_{layer}"))
            elif layer > voices and channel.get_busy():
                channel.fadeout(FADE_MS * 2)

    def update(self, dt: float) -> None:
        if self.delayed:
            for item in self.delayed:
                item[0] -= dt
            due = sorted((item for item in self.delayed if item[0] <= 0), key=lambda item: item[0])
            self.delayed = [item for item in self.delayed if item[0] > 0]
            for _, cue_id in due:
                self.cue(cue_id)
        if self.pending_music is not None and not pygame.mixer.music.get_busy():
            try:
                pygame.mixer.music.load(str(self.paths[self.pending_music]))
                pygame.mixer.music.set_volume(self.volume(self.pending_music))
                pygame.mixer.music.play(-1, fade_ms=FADE_MS)
            except pygame.error:
                self.current_music = None
            self.pending_music = None
        channel = pygame.mixer.Channel(AMB_CHANNEL)
        if self.pending_amb is not None and not channel.get_busy():
            channel.play(self.sound(self.pending_amb), loops=-1, fade_ms=FADE_MS)
            channel.set_volume(self.volume(self.pending_amb))
            self.pending_amb = None

    def set_level(self, level: float) -> None:
        self.level = level
        if self.current_music:
            pygame.mixer.music.set_volume(self.volume(self.current_music))
        if self.current_amb:
            pygame.mixer.Channel(AMB_CHANNEL).set_volume(self.volume(self.current_amb))
        for layer, index in enumerate(RUMOR_CHANNELS, start=1):
            pygame.mixer.Channel(index).set_volume(self.volume(f"amb_rumor_{layer}"))
        if self.loop_id:
            pygame.mixer.Channel(LOOP_CHANNEL).set_volume(self.volume(self.loop_id))

    def report(self) -> dict[str, Path | None]:
        return dict(self.paths)


engine: Silent = Silent()


def start(root: Path = ROOT) -> Silent:
    """Use the real mixer if pygame has one (call after pygame.init); otherwise stay silent.
    Only the default silent engine is replaced: a mixer already running, or a test's recorder, stays."""
    global engine
    if type(engine) is Silent and pygame.mixer.get_init():
        try:
            engine = Mixer(root)
        except pygame.error:
            engine = Silent()
    return engine


def use(new_engine: Silent) -> Silent:
    global engine
    engine = new_engine
    return engine


# What the rest of the game calls.

def cue(cue_id: str, delay: float = 0.0) -> None:
    engine.cue(cue_id, delay)


def clear_delayed() -> None:
    engine.clear_delayed()


def loop(cue_id: str) -> None:
    engine.loop(cue_id)


def stop_loop(cue_id: str) -> None:
    engine.stop_loop(cue_id)


def music(*cue_ids: str | None) -> None:
    engine.music(*cue_ids)


def ambience(cue_id: str | None) -> None:
    engine.ambience(cue_id)


def rumor(voices: int) -> None:
    engine.rumor(voices)


def update(dt: float) -> None:
    engine.update(dt)


def set_level(level: float) -> None:
    engine.set_level(level)


def report(root: Path = ROOT) -> dict[str, Path | None]:
    return {cue_id: find(cue_id, root) for cue_id in CUES}
