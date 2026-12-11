"""Every tunable number in one place. Values are placeholders until playtests."""

TITLE = "Fixer"

# Frame rate: None matches the monitor (read in game/display.py), kept between these.
FPS = None
FPS_MIN = 60
FPS_MAX = 144
MAX_FRAME_SECONDS = 0.05  # a longer frame (dragging the window) counts as this, so nothing jumps

# Rendering: draw on a small 4:3 canvas, scale it up with nearest neighbor.
# 480x360 scales x2 to 960x720 (windowed) and x3 to 1440x1080 (a 1080p screen's height).
VIRTUAL_W = 480
VIRTUAL_H = 360
WINDOW_SCALE = 2

# Palettes: art is indexed PNG; the code swaps these per scene.
# Index: 0 ink, 1 shadow, 2 mid, 3 light, 4 accent, 5 transparent (colorkey).
TRANSPARENT_INDEX = 5
TRANSPARENT_RGB = (255, 0, 255)
# What stands behind the dialogue, the main menu and the difficulty modal (2026-12-11):
# "black" is a plain black screen for now (only the bust, the HUD and the boxes show);
# "street" brings back the isometric street, its walkers, the counter and the bench.
BACKDROP = "black"
BLACK = (0, 0, 0)

PALETTES = {
    "day": [(26, 22, 18), (91, 75, 58), (168, 148, 111), (234, 220, 188), (201, 162, 39), TRANSPARENT_RGB],
    "night": [(14, 16, 22), (44, 51, 66), (93, 106, 128), (185, 194, 208), (216, 180, 90), TRANSPARENT_RGB],
    "consequence": [(22, 13, 11), (74, 42, 36), (140, 106, 90), (226, 203, 182), (163, 38, 42), TRANSPARENT_RGB],
}

# Forge.
FORGE1_COAL = 6
SPARE_COAL_NEEDED = 2  # the fewest hits that repair the spare; a clumsy repair takes 3
FORGE_STYLE = "bench"  # "bench": tools push the point along curves; "grid": the old fixed jumps

# Sound (game/audio.py, game/cues.py). Ajustes cycles the master level.
SOUND_LEVELS = (1.0, 0.6, 0.3, 0.0)
AUDIO_MIX = {"music": 0.6, "amb": 0.5, "sting": 0.9, "sfx": 1.0}  # under the master level
# Per id, on top of its kind's mix (any id not here: 1.0). Quiet the sounds that repeat a lot.
SFX_VOLUME = {
    "sfx_cough_light": 0.35,
    "sfx_babble_elder": 0.45, "sfx_babble_soldier": 0.45, "sfx_babble_rebel": 0.45, "sfx_babble_officer": 0.45,
    "sfx_shots_far": 0.6, "sfx_volley_far": 0.6,
    "ui_select": 0.3, "ui_text_advance": 0.25,
    "sfx_charge": 0.35, "sfx_wire_hum": 0.35,
}

# Difficulty is your savings: the army does not pay within the game.
# Harsh: two dinners and a bribe use up everything, so there is no coal to buy.
# (Checked by the scratch model: with these prices no forge result leaves a run lost from day 1.)
MODES = {"normal": 30, "harsh": 25}
DEFAULT_MODE = "normal"

# Money and family. Everything costs about a dinner.
FOOD_COST = 10        # coins per dinner
COAL_PRICE = 10       # coins per coal, bought at night
EXTRA_COAL_MAX = 2    # coal you can buy on night 1 for the next day (the spare needs 2)
HEAT_COAL = 1         # coal per night: the same coal the spare arm needs
BRIBE_COST = 5        # the companion's silence, on day 2
FAMILY_HEALTH = 2     # unmet needs (a night without food or heat) the family can take
REBEL_RELIEF = 1      # the rebels' food the day after the pistol crosses heals one need
REBEL_COINS = 20      # and their money (shown in the HUD; nothing is bought after day 3)

# Attach: "fit" seats the arm on the customer's studs and tightens them with a wrench;
# "needle" is the old timing bar (kept as a fallback).
ATTACH_STYLE = "fit"
# The new arm takes 3 bolts, the worn spare 2. Each bolt locked too tight
# bleeds and adds infection risk (percent).
NEW_ARM_BOLTS = 3
SPARE_BOLTS = 2
INFECTION_PER_MISS = 25
INFECTION_MAX = 75
RANDOM_SEED = None  # an int makes the infection roll repeatable

# Dev mode: metrics, the infection roll, F1 (jump to any run) and F9. Off for players;
# toggled in "Ajustes" on the title screen, or start with FIXER_DEV=1.
DEV_MODE = False
