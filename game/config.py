"""Every tunable number in one place. Values are placeholders until playtests."""

TITLE = "Fixer"
FPS = 60

# Rendering: draw on a small 4:3 canvas, scale it up with nearest neighbor.
# 480x360 scales x2 to 960x720 (windowed) and x3 to 1440x1080 (a 1080p screen's height).
VIRTUAL_W = 480
VIRTUAL_H = 360
WINDOW_SCALE = 2

# Palettes: art is indexed PNG; the code swaps these per scene.
# Index: 0 ink, 1 shadow, 2 mid, 3 light, 4 accent, 5 transparent (colorkey).
TRANSPARENT_INDEX = 5
TRANSPARENT_RGB = (255, 0, 255)
PALETTES = {
    "day": [(26, 22, 18), (91, 75, 58), (168, 148, 111), (234, 220, 188), (201, 162, 39), TRANSPARENT_RGB],
    "night": [(14, 16, 22), (44, 51, 66), (93, 106, 128), (185, 194, 208), (216, 180, 90), TRANSPARENT_RGB],
    "consequence": [(22, 13, 11), (74, 42, 36), (140, 106, 90), (226, 203, 182), (163, 38, 42), TRANSPARENT_RGB],
}

# Forge.
FORGE1_COAL = 6
SPARE_COAL_NEEDED = 2

# Recognizer.
MARK_THRESHOLD = 0.80

# Difficulty is your savings: the army does not pay within the game.
# Harsh: two dinners use up everything, so buying silence always costs a meal.
MODES = {"normal": 3, "harsh": 2}
DEFAULT_MODE = "normal"

# Money and family.
FOOD_COST = 1         # coins per night
HEAT_COAL = 1         # forge coal per night: the same coal the spare arm needs
FAMILY_HEALTH = 2     # unmet needs (a night without food or heat) the family can take
REBEL_RELIEF = 1      # the rebels' food the day after the pistol crosses heals one need
SILENCE_COST = 1      # coins to buy the soldier's silence on day 3

# Infection: each bolt locked too tight bleeds and adds risk (percent).
INFECTION_PER_MISS = 25
INFECTION_MAX = 75
RANDOM_SEED = None  # an int makes the infection roll repeatable
