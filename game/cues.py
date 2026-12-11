"""What plays when: the music and ambience of each mood, and the sound of each scene and choice.

Pure data and small functions over the state (no pygame), so the tests can check every id.
Change the sound design here; game/audio.py only knows how to play an id.
"""

from game import rules, script

# The beds follow the scene's mood (its palette): day, night or consequence.
MUSIC_FOR_MOOD = {"day": "music_day", "night": "music_night", "consequence": "music_consequence"}
AMBIENCE_FOR_MOOD = {"day": "amb_workshop_day", "night": "amb_night", "consequence": None}
TITLE_MUSIC = ("music_title", "music_night")  # the first one with a file plays
# The bench burns under its day: the forge as ambience (the loop channel is the charge's).
FORGE_SCENES = ("FORGE_1", "FORGE_2")
FORGE_AMBIENCE = "amb_forge"
# Nights 2 and 3 are colder: frost instead of the plain night.
FROST_SCENES = ("NIGHT_2", "NIGHT_3")

TOOL_CUES = {"rivet": "sfx_tool_rivet", "solder": "sfx_tool_solder", "wire": "sfx_tool_wire", "file": "sfx_tool_file"}

def night2(s) -> list[tuple[str, float]]:
    """Shots far off if the pistol crossed, the note 2.8 s later, and the girl 2 s after the note."""
    out, note_at = [], 0.0
    if rules.gun_crossed(s):
        out.append(("sfx_shots_far", 0.0))
        note_at = 2.8
    if rules.night2_voices(s):
        out.append(("sfx_note_under_door", note_at))
    family = {"grave": "sfx_cough_hard", "crítica": "sfx_breath_fever"}.get(script.family_status(s))
    if family:
        out.append((family, note_at + 2.0))
    return out


# A sound when the scene starts: an id, or a list of (id, seconds to wait). A function of the
# state when it depends on what happened.
SCENE_CUES = {
    "TITLE": [("sfx_cough_light", 4.0)],
    "NIGHT_1": [("sfx_cough_light", 1.5)],
    "D1_NEWS": "sfx_newspaper",
    "D2_NEWS": "sfx_newspaper",
    "D3_NEWS": "sfx_newspaper",
    "D1_ELDER": "sfx_door_front",
    "D1_SOLDIER": "sfx_door_front",
    "D2_REBEL": "sfx_knock_back",
    "DECISION": "sfx_door_front",
    "BOTH_REFUSED": "sfx_door_front",
    "INTERROGATION": [("sfx_door_front", 0.0), ("sfx_boots", 0.8), ("sfx_throat_officer", 3.0)],
    "PARTS": "sfx_box_open",
    "PARTS_OPEN": "sfx_pistol_assemble",
    "SEIZED": "sfx_checkpoint",
    "NIGHT_2": night2,
    "QUIET": lambda s: [("sfx_coin_pouch", 1.0), ("sfx_food_bundle", 1.8)] if rules.gun_crossed(s) else None,
    "TIGER": "sting_tiger",
    "NIGHT_3": lambda s: ("sfx_knock_night" if rules.gun_found(s) or rules.tiger(s)
                          else "sfx_cough" if rules.family_lost(s) else None),
    "ENDING": lambda s: ("sting_win" if rules.ending(s).startswith("win")
                         else [("sfx_volley_far", 0.0), ("sting_lose", 2.5)] if rules.ending(s) == "lose_caught"
                         else "sting_lose"),
}

# Voices. A spoken page murmurs in its speaker's voice (by stage.bust_person; the companion
# and the narration stay quiet), and the client strip's line barks once when it shows.
VOICE_CUES = {"elder": "sfx_babble_elder", "soldier": "sfx_babble_soldier",
              "rebel": "sfx_babble_rebel", "officer": "sfx_babble_officer"}
BARK_CUES = {
    script.GRATEFUL: "sfx_bark_grateful",
    script.SOLDIER_LINES["envy"]: "sfx_bark_envy",
    script.SOLDIER_LINES["new"]: "sfx_bark_bitter",
    script.SOLDIER_LINES["spare"]: "sfx_bark_scoff",
}

# A sound for a choice, on top of the generic confirm.
OPTION_CUES = {("REFUSAL", "bribe"): "sfx_coin"}


def scene_cue(scene: str, s) -> list[tuple[str, float]]:
    """The scene's cues as (id, delay in seconds), in the order they are asked for."""
    cue = SCENE_CUES.get(scene)
    cue = cue(s) if callable(cue) else cue
    if cue is None:
        return []
    if isinstance(cue, str):
        return [(cue, 0.0)]
    return list(cue)


def beds(scene: str, mood: str) -> tuple[tuple[str | None, ...], str | None]:
    """(music ids to try, ambience id) for a scene. The ending is silent but for its sting."""
    if scene == "TITLE":
        return TITLE_MUSIC, "amb_night"
    if scene == "ENDING":
        return (None,), None
    if scene in FORGE_SCENES:
        return (MUSIC_FOR_MOOD.get(mood),), FORGE_AMBIENCE
    ambience = AMBIENCE_FOR_MOOD.get(mood)
    if scene in FROST_SCENES and ambience == "amb_night":
        ambience = "amb_frost"
    return (MUSIC_FOR_MOOD.get(mood),), ambience
