"""What every scene says and what every choice does. Placeholder text in Spanish.

The minigames (forge, attach, mark) are plain choices for now. The real
minigames will replace them later and must write the same GameState fields.

Names: you are Egor, an immigrant from the north who lives by the refugee camps.
The elder is "el anciano" until the rebel names him on day 2: Khalil.
"""

from dataclasses import dataclass
from typing import Callable

from game import config, rules
from game.rules import COMPANION, ELDER, PAPER, REBEL, SOLDIER
from game.state import GameState

Text = str | Callable[[GameState], str]


def _always(s: GameState) -> bool:
    return True


def _nothing(s: GameState) -> None:
    return None


@dataclass(frozen=True)
class Option:
    """A choice the player makes."""
    key: str
    label: str
    effect: Callable[[GameState], None] = _nothing
    available: Callable[[GameState], bool] = _always
    representative: bool = True  # False: same outcomes as another option, only the odds differ


@dataclass(frozen=True)
class Chance:
    """An outcome the game rolls when the scene starts. Probability is 0 to 1."""
    key: str
    probability: Callable[[GameState], float]
    effect: Callable[[GameState], None] = _nothing


@dataclass(frozen=True)
class SceneSpec:
    speaker: Text
    text: Text
    mood: Text = "day"  # palette: day, night or consequence
    options: tuple[Option, ...] = ()
    chance: tuple[Chance, ...] = ()
    minigame: str | None = None  # played instead of the menu; its result picks one of the options
    arrive: Callable[[GameState], None] | None = None  # what happens as the scene starts


def resolve(value: Text, s: GameState) -> str:
    return value(s) if callable(value) else value


def available_options(scene: str, s: GameState) -> list[Option]:
    return [o for o in SCENES[scene].options if o.available(s)]


# Names after the rebel's visit. Day 1 scenes still say "el anciano".
ELDER_NAME = "Khalil"
NAME = {SOLDIER: "el soldado", ELDER: ELDER_NAME}
NAME_CAP = {SOLDIER: "El soldado", ELDER: ELDER_NAME}
TO = {SOLDIER: "al soldado", ELDER: f"a {ELDER_NAME}"}
OF = {SOLDIER: "del soldado", ELDER: f"de {ELDER_NAME}"}


def other(s: GameState) -> str:
    """The man who did not get the new arm."""
    return ELDER if s.first == SOLDIER else SOLDIER


# Effects: how each choice changes the state.

def forge1(coal: int, fit: str | None, cracked: bool = False):
    def effect(s: GameState) -> None:
        s.coal, s.fit, s.arm_cracked = coal, fit, cracked
    return effect


def give_new_arm(who: str):
    def effect(s: GameState) -> None:
        s.first = who
        setattr(s, f"{who}_served", True)
    return effect


def forge2_done(coal: int):
    def effect(s: GameState) -> None:
        s.coal -= coal
        s.spare = "ok" if coal <= config.SPARE_COAL_NEEDED else "ok_slow"  # a clumsy repair fits worse
        setattr(s, f"{other(s)}_served", True)
    return effect


forge2_ok = forge2_done(config.SPARE_COAL_NEEDED)


def forge2_crack(s: GameState) -> None:
    s.coal = 0
    s.spare = "crack"


def forge2_skip(s: GameState) -> None:
    s.spare = "skip"  # the coal stays for the house


def night_cost(s: GameState, food: bool, heat: bool, extra: int = 0) -> tuple[int, int]:
    """(coins, coal bought) for a night: dinner, heat (your coal, or bought) and coal for tomorrow."""
    bought = extra + (config.HEAT_COAL if heat and s.coal < config.HEAT_COAL else 0)
    return food * config.FOOD_COST + bought * config.COAL_PRICE, bought


def spend(food: bool, heat: bool, extra: int = 0):
    """A night's choice. What you skip hurts the family."""
    def effect(s: GameState) -> None:
        coins, bought = night_cost(s, food, heat, extra)
        s.coins -= coins
        s.coal += bought - (config.HEAT_COAL if heat else 0)
        s.unmet += (not food) + (not heat)
    return effect


def affordable(food: bool, heat: bool, extra: int = 0):
    return lambda s: night_cost(s, food, heat, extra)[0] <= s.coins


def night_option(food: bool, heat: bool, extra: int):
    """Affordable, and no coal for tomorrow when there's nothing to repair (forge 1 cracked)."""
    pays = affordable(food, heat, extra)
    return lambda s: pays(s) and (extra == 0 or not s.arm_cracked)


def choose_mode(mode: str):
    def effect(s: GameState) -> None:
        s.mode = mode
        s.coins = config.MODES[mode]
    return effect


def rebels_arrive(s: GameState) -> None:
    """The day after the pistol crosses, the rebels bring food and money."""
    if rules.gun_crossed(s):
        s.rebels_came = True
        s.coins += config.REBEL_COINS


def executed(s: GameState) -> bool:
    """A bad mark without the pistol: the guards take Khalil, and the paper reports his execution.
    (If his wound got infected, the infection is what killed him.)"""
    return rules.elder_dead_by_mark(s) and not rules.elder_dead_by_infection(s)


def bribe(s: GameState) -> None:
    s.bribed = True
    s.coins -= config.BRIBE_COST


def set_field(name: str, value):
    def effect(s: GameState) -> None:
        setattr(s, name, value)
    return effect


def infect(*which: str):
    """Infect the new arm's wound ("first"), the spare's ("second"), or both."""
    def effect(s: GameState) -> None:
        s.infected = tuple(s.first if w == "first" else other(s) for w in which)
    return effect


def wound_odds(s: GameState) -> tuple[float, float]:
    """Infection chance of the new arm's wound and of the spare's (0 if it wasn't attached)."""
    return rules.infection_risk(s.misses) / 100, rules.infection_risk(s.misses2) / 100


WOUND_ROLL = (
    Chance("first", lambda s: wound_odds(s)[0] * (1 - wound_odds(s)[1]), infect("first")),
    Chance("second", lambda s: (1 - wound_odds(s)[0]) * wound_odds(s)[1], infect("second")),
    Chance("both", lambda s: wound_odds(s)[0] * wound_odds(s)[1], infect("first", "second")),
    Chance("healed", lambda s: (1 - wound_odds(s)[0]) * (1 - wound_odds(s)[1])),
)


# The rumor: what people say, and the truth it beats.

def truth_line(s: GameState) -> str:
    if s.arm_cracked:
        return "El brazo se agrietó al armarlo."
    if s.parts in (ELDER, SOLDIER) and not s.inspected:
        return "Creías que eran piezas de reloj."
    if rules.soldier_dead(s) or rules.elder_dead_by_infection(s):
        return "Fue una infección. Un error honesto."
    return "Sobraba acero para un solo brazo."


def soldier_reason(s: GameState) -> str:
    if rules.gun_crossed(s):
        return "gun"
    if rules.soldier_dead(s):
        return "dead"
    return "refused"


ONE_VOICE = {
    ELDER: {"refused": "El mecánico echó a un anciano.", "dead": "El mecánico dejó morir a un anciano."},
    REBEL: "El mecánico trabaja para el ejército.",
    SOLDIER: {
        "refused": "El mecánico le negó el acero del Estado a un soldado.",
        "dead": "Los brazos del mecánico matan soldados.",
        "gun": "Las armas rebeldes cruzan en brazos de automail.",
    },
}
TWO_VOICES = {
    "army": "El mecánico prefiere a los poderosos.",
    "rebel": {
        "refused": "El mecánico desvía el acero del Estado.",
        "dead": "El mecánico mata soldados a propósito.",
        "gun": "El mecánico arma a los rebeldes.",
    },
}
# By the third voice, the town only remembers that you are not from here.
THREE_VOICES = {"army": "El extranjero es el hombre del ejército.", "rebel": "El extranjero es un rebelde."}
STOLEN_STEEL = "El extranjero vendió el acero del Estado."  # when forge 1 cracked


def rumor_sentence(s: GameState, revealed: list[str]) -> str:
    n = len(revealed)
    if n == 0:
        return truth_line(s)
    if n == 1:
        who = revealed[0]
        if who == ELDER:
            return ONE_VOICE[ELDER]["dead" if rules.elder_dead(s) else "refused"]
        if who == SOLDIER:
            return ONE_VOICE[SOLDIER][soldier_reason(s)]
        return ONE_VOICE[REBEL]
    if n == 2:  # the side comes from the voices on screen, not from a third one still hidden
        return TWO_VOICES["rebel"][soldier_reason(s)] if SOLDIER in revealed else TWO_VOICES["army"]
    side = rules.rumor_side(s)
    if s.arm_cracked:
        return STOLEN_STEEL
    return THREE_VOICES[side]


def voice_note(s: GameState, who: str) -> str:
    if who == ELDER:
        if rules.elder_dead_by_infection(s):
            return f"La familia de {ELDER_NAME} dice que tu brazo lo mató."
        if rules.elder_dead_by_mark(s):
            return f"La familia de {ELDER_NAME} dice que es tu culpa."
        return f"{ELDER_NAME} cuenta en el campo que lo echaste."
    if who == REBEL:
        if not s.elder_served:
            reason = "prefieres a los poderosos"
        elif rules.elder_dead(s):
            reason = f"le fallaste a {ELDER_NAME}"
        else:
            reason = "armas a sus soldados y no ayudas a los tuyos"
        return f"El rebelde dice que {reason}."
    if who == COMPANION:
        if not s.soldier_served:
            return "El compañero del soldado jura en el cuartel que dejaste al soldado sin brazo."
        return f"El compañero del soldado lo cuenta en el puesto de control: vio cómo echaste a {ELDER_NAME}."
    if who == PAPER:
        return "El periódico del Estado imprime la historia de los dos soldados."
    reason = soldier_reason(s)
    if reason == "gun":
        return ("Esta noche mataron a dos guardias en el puesto de control. "
                "El ejército sospecha de los talleres de automail como el tuyo.")
    if reason == "dead":
        return "El ejército dice que tus brazos matan soldados a propósito."
    if s.arm_cracked:
        return "El soldado reporta que el acero del Estado desapareció en tu taller."
    return "El soldado reporta que le negaste el acero del Estado."


# Text that depends on what happened. The newspaper is the state's: true facts, propaganda framing.

def night2_text(s: GameState) -> str:
    voices = rules.night2_voices(s)
    if voices:
        notes = "Notas bajo la puerta:\n" + "\n".join(voice_note(s, v) for v in voices)
    else:
        notes = "Nadie habla de ti esta noche. Todavía."
    return f"{notes}\n{family_line(s)}"


def d3_headline(s: GameState) -> str:
    if s.arm_cracked:
        return "«Desaparece acero del Estado en un taller junto al campo de refugiados.»"
    if rules.gun_found(s) and s.parts == ELDER:
        # Khalil never knew. The headline says "accomplices"; the photo shows who they were.
        # The bracketed line stands in for the photo (photo_executed.png) until the art exists.
        return ("«Ejecutados un terrorista ishvalano y sus cómplices: "
                "ocultaban una pistola en un brazo de automail.»\n"
                "[Foto: un hombre sin brazo derecho, una anciana y un niño.]")
    lines = []
    if PAPER in rules.voices_against(s):
        lines.append("«Un extranjero le niega el acero del Estado a un soldado herido. Su compañero lo confirma.»")
    if rules.gun_crossed(s):
        lines.append("«Terroristas ishvalanos asesinan a dos guardias en el puesto de control. "
                     "Se especula con contrabando en brazos de automail.»")
    elif rules.soldier_dead(s):
        lines.append("«Muere un héroe de guerra por un brazo defectuoso. El ejército investiga al taller.»")
    if executed(s):  # the paper's slant: state steel is "stolen"; the worn spare is "rigged"
        arm = "acero robado del Estado" if s.first == ELDER else "un brazo manipulado"
        lines.append(f"«Ejecutado en el puesto de control un ishvalano con {arm}.»")
    return "\n".join(lines) or "«La victoria está cerca. Los pueblos del este, pacificados.»"


def man_fate(s: GameState, who: str) -> str:
    served = s.soldier_served if who == SOLDIER else s.elder_served
    dead = rules.soldier_dead(s) if who == SOLDIER else rules.elder_dead(s)
    if not served:
        return ""
    if who == ELDER and executed(s):
        return f"Ejecutaron a {ELDER_NAME}."
    if dead:
        return f"{NAME_CAP[who]} murió."
    if who == SOLDIER:
        return "El soldado volvió al frente."
    return f"{ELDER_NAME} cruzó el puesto de control. Ya trabaja."


REBEL_RETURNS = (
    "El rebelde vuelve por la puerta de atrás, con comida y dinero.",
    "«La pistola cruzó en su brazo: dos guardias muertos. Gracias, extranjero.»",
)


def quiet_text(s: GameState) -> str:
    """Egor didn't see the fates: the town tells them («Corre la voz»). If the pistol crossed, the
    rebel comes back to confirm it, thank you and pay: his «Te pagaremos» on day 2, and his
    «Él no sabe nada» about Khalil. For a player who never opened the box, this is the reveal."""
    fates = [man_fate(s, ELDER), man_fate(s, SOLDIER)]
    lines = []
    if rules.gun_crossed(s):
        lines += REBEL_RETURNS
        if not rules.elder_dead(s):  # always, today: an infected Khalil with the pistol ends in the tiger
            lines.append(f"«Te dije que pagaríamos. {ELDER_NAME} ya trabaja, y sigue sin saber nada.»")
            fates[0] = ""  # the rebel told it
        else:
            lines.append("«Te dije que pagaríamos.»")
    news = [fate for fate in fates if fate]
    if news:
        first = news[0] if news[0].startswith(ELDER_NAME) else news[0][0].lower() + news[0][1:]
        lines += [f"Corre la voz: {first}"] + news[1:]
    if s.bribed:
        lines.append("El compañero del soldado no dijo nada.")
    return "\n".join(lines)


# The third voice, said plainly: the HUD's third bubble does the counting, never the text.
THIRD_VOICE = {
    PAPER: "El periódico lo imprime.",
    COMPANION: "El compañero del soldado lo repite en el puesto de control.",
    SOLDIER: "El ejército también lo dice.",
}


def tiger_text(s: GameState) -> str:
    """The HUD above says «SE DICE …»; the text answers with the truth, and nobody comes."""
    third = rules.voices_against(s)[2]  # always the soldier, the companion or the paper
    return (
        f"{THIRD_VOICE.get(third, '')}\n"
        f"La verdad: «{truth_line(s)}»\n"
        "Nadie viene al taller."
    )


def seized_text(s: GameState) -> str:
    """Egor isn't at the checkpoint: the news reaches the shop. "No dejaron pasar" echoes the
    rebel's «deja pasar los brazos con esta marca», so the player ties it to the mark."""
    news = f"Corre la voz: los guardias no dejaron pasar a {ELDER_NAME}."
    if s.parts == ELDER:
        return f"{news} Le abrieron el brazo y encontraron una pistola."
    arm = "el acero del Estado" if s.first == ELDER else "el brazo"  # the worn spare is not state steel
    return f"{news} Le quitaron {arm} y lo detuvieron."


def wound_text(s: GameState) -> str:
    """Only what Egor saw: who left bleeding. The roll stays hidden; he learns it the way the
    town does, from the notes, the paper or the quiet morning."""
    bled = [who for who, misses in ((s.first, s.misses), (other(s), s.misses2)) if misses]
    if len(bled) == 2:
        return f"{NAME_CAP[bled[0]]} y {NAME[bled[1]]} se fueron sangrando."
    return f"{NAME_CAP[bled[0]]} se fue sangrando." if bled else ""


def found_text(s: GameState) -> str:
    if s.parts == SOLDIER and rules.soldier_dead(s):  # Egor knows what he hid; the knock confirms it
        return "El ejército tiene el cuerpo. En su brazo sigue lo que escondiste."
    if s.parts == SOLDIER:
        return "El soldado vuelve con tu brazo. Dentro encontró una pistola desarmada."
    return "Pero ese brazo salió de tu taller."


def interrogation_text(s: GameState) -> str:
    return ("Un oficial viene a buscar el acero del Estado. Le dices la verdad: se agrietó al armarlo.\n"
            "«El acero del Estado no se agrieta solo.»\n"
            f"Esa tarde, el pueblo ya lo repite: «{STOLEN_STEEL}»")


def night3_text(s: GameState) -> str:
    if rules.gun_found(s):
        return "Golpes en la puerta. Son soldados."
    if rules.tiger(s):
        return "Golpes en la puerta."
    if rules.family_lost(s):
        return "La fiebre no baja."
    return "La noche pasa en silencio. Tu hija duerme."


WAR_ENDS = "La guerra termina. Los pueblos del este quedan en ruinas."


def ending_title(s: GameState) -> str:
    return {
        "win_marked": "Ganaste, señalado",
        "win_dark": "Ganaste, a oscuras",
        "win_bitter": "Ganaste, a medias",
        "lose_caught": "Perdiste",
        "lose_family": "Perdiste",
        "lose_gov": "Perdiste",
        "lose_kin": "Perdiste",
    }[rules.ending(s)]


def ending_text(s: GameState) -> str:
    end = rules.ending(s)
    if end == "win_marked":
        return ("Ambos tienen brazo, pero devolviste la pistola: "
                f"los rebeldes dicen que trabajas para el ejército.\n{WAR_ENDS}")
    if end == "win_dark":  # the rebel already confirmed the deaths on the quiet morning
        return f"Tu hija come con el dinero de los rebeldes.\n{WAR_ENDS}"
    if end == "win_bitter":
        if s.bribed:
            why = f"Sobreviviste: el compañero del soldado calló por {config.BRIBE_COST} monedas."
        elif executed(s):
            why = (f"Sobreviviste, pero a {ELDER_NAME} lo ejecutaron en el puesto de control. "
                   "Dicen que fue a propósito.")
        elif rules.soldier_dead(s) or rules.elder_dead(s):
            why = "Sobreviviste. Una infección: un error honesto que nadie cree honesto."
        else:
            why = "Sobreviviste. El soldado nunca te perdonó, y el ejército todavía no te paga."
        return f"{why}\n{WAR_ENDS}"
    if end == "lose_caught":
        knew = "" if s.inspected else " Creías que eran piezas de reloj."
        family = f"Como la de {ELDER_NAME}, tu familia" if s.parts == ELDER else "Tu familia"
        return ("No hizo falta un rumor: había una pistola en tu brazo." + knew +
                f"\nTe fusilan por rebelde. {family} paga contigo.")
    if end == "lose_family":
        return ("Sobreviviste al rumor, pero no al invierno.\n"
                "Tu hija no llegó a la primavera.")
    if end == "lose_gov":
        if s.arm_cracked:
            return (f"«{STOLEN_STEEL}»\n"
                    "Te acusan de vender bienes del Estado. Tu taller queda cerrado.")
        return f"«{THREE_VOICES['rebel']}»\nEl gobierno te lleva. Tu taller queda cerrado."
    return f"«{THREE_VOICES['army']}»\nLa familia de {ELDER_NAME} llama a tu puerta."


def ending_mood(s: GameState) -> str:
    return "day" if rules.ending(s).startswith("win") else "consequence"


HIDE = (
    Option("elder", f"Esconderlas en el brazo de {ELDER_NAME}", set_field("parts", ELDER),
           available=lambda s: s.elder_served),
    Option("soldier", "Esconderlas en el brazo del soldado", set_field("parts", SOLDIER),
           available=lambda s: s.soldier_served),
    Option("returned", "Devolvérselas al rebelde", set_field("parts", "returned")),
)


def ledger_key(food: bool, heat: bool, extra: int) -> str:
    return f"f{int(food)}h{int(heat)}c{extra}"


def ledger_label(food: bool, heat: bool, extra: int) -> str:
    base = {(True, True): "Cena y calefacción", (True, False): "Solo cena: la casa queda fría",
            (False, True): "Solo calefacción: no hay cena", (False, False): "Nada esta noche"}[(food, heat)]
    return base + (f", y {extra} de carbón para mañana" if extra else "")


def ledger(extra_max: int) -> tuple[Option, ...]:
    """Every night purchase, as options: the ledger minigame picks one, the tests walk them all."""
    return tuple(
        Option(ledger_key(food, heat, extra), ledger_label(food, heat, extra),
               spend(food, heat, extra), available=night_option(food, heat, extra))
        for food in (True, False) for heat in (True, False) for extra in range(extra_max + 1)
    )


def family_status(s: GameState) -> str:
    """For the HUD: unmet nights, minus the rebels' food once it has arrived. She starts sick."""
    need = s.unmet - (config.REBEL_RELIEF if s.rebels_came else 0)
    return ["enferma", "grave", "crítica"][min(max(need, 0), 2)]


def family_line(s: GameState) -> str:
    """Night 2. She started sick (the title), so the line says how she holds up."""
    return {0: "Tu hija aguanta.", 1: "Tu hija empeora."}.get(s.unmet, "Tu hija arde en fiebre.")


def refusal_text(s: GameState) -> str:
    why = {
        "skip": "Guardas el carbón para tu casa",
        "crack": "El brazo usado se agrietó",
    }.get(s.spare, "No te alcanza el carbón para reparar el brazo usado")
    if other(s) == SOLDIER:
        witness = "Su compañero lo sostiene en la puerta y te mira. Lo vio todo."
    else:
        witness = "El compañero del soldado lo vio todo."
    offer = (f"\nPor {config.BRIBE_COST} monedas, quizás olvide lo que vio.{bribe_warning(s)}"
             if rules.can_bribe(s) else "")
    return f"{why}: {NAME[other(s)]} se va sin brazo.\n{witness}{offer}"


def bribe_warning(s: GameState) -> str:
    """Only when paying leaves too little for tonight: what your daughter goes without. Exact,
    from the coins and the coal (nothing comes in before night 2), so it never misleads."""
    left = rules.coins(s) - config.BRIBE_COST
    food, heat = night_cost(s, True, False)[0], night_cost(s, False, True)[0]
    if left >= food + heat:
        return ""
    if heat == 0:  # the house still has coal: only the dinner is short
        lacks = "sin cena"
    elif left >= min(food, heat):
        lacks = "sin cena o sin calor"
    else:
        lacks = "sin cena ni calor"
    return f" Si le pagas, tu hija pasará la noche {lacks}."


# The served men answer the decision while you work: one line in the minigame's client strip,
# with no screen of its own. Khalil is grateful for either arm. The soldier's envy at forge 2 pays
# off on the spare («chatarra», as under the bench on night 1); given the new arm, he finally says
# what he thinks of the army that took his. The companion stays silent; Khalil says nothing at the
# mark (he doesn't know about it).
GRATEFUL = "«Gracias. Con esto podré trabajar.»"
SOLDIER_LINES = {
    "envy": "«Espero que el mío sea tan bueno como ese.»",
    "new": "«Algo bueno tenía que dar el ejército.»",
    "spare": "«¿Qué es esta chatarra?»",
}
REACTION_SPEAKER = {SOLDIER: "Soldado", ELDER: ELDER_NAME}  # labels stage.BUSTS knows


def reaction(scene: str, s: GameState) -> tuple[str, str] | None:
    """(speaker label, line) for a minigame's client strip, or None when nobody speaks."""
    if scene == "FORGE_2" and s.first == ELDER:  # the soldier watches you repair his arm
        return REACTION_SPEAKER[SOLDIER], SOLDIER_LINES["envy"]
    if scene in ("ATTACH_1", "ATTACH_2"):
        who = s.first if scene == "ATTACH_1" else other(s)
        if who == ELDER:
            return REACTION_SPEAKER[ELDER], GRATEFUL
        return REACTION_SPEAKER[SOLDIER], SOLDIER_LINES["new" if scene == "ATTACH_1" else "spare"]
    return None


# The mark. The stranger shows it once, on the D2_REBEL page that holds MARK_CUE, and keeps it:
# the mark minigame is from memory. MARK_PROMPT is its header: why now, and where the mark came from.
# Minigame scenes whose text shows as one dialogue page before the minigame opens (the others
# draw only their own header). FORGE_2: after the decision, before the bench.
MINIGAME_INTRO = {"FORGE_2"}

MARK_CUE = "Mírala bien"
MARK_PROMPT = f"{ELDER_NAME} se va al puesto de control. Antes, graba en su placa la marca que te mostró el rebelde."


SCENES: dict[str, SceneSpec] = {
    "TITLE": SceneSpec(
        "Fixer",
        "Ishval, últimos días de la guerra civil. Eres Egor, mecánico de automail, "
        "inmigrante del norte. Vives junto a los campos de refugiados con tu esposa y tu hija, "
        "que tose desde que llegó el frío.",
        mood="night",
        options=(
            Option("normal", f"Normal: empiezas con {config.MODES['normal']} monedas", choose_mode("normal")),
            Option("harsh", f"Duro: {config.MODES['harsh']} monedas. Cada moneda es una decisión.",
                   choose_mode("harsh")),
        ),
    ),
    "D1_NEWS": SceneSpec(
        "Periódico",
        "«¡El acero del Estado llega a nuestros héroes heridos! Prohibido que cruce el puesto de control.»\n"
        "«El precio de la comida se dispara: culpa del sabotaje ishvalano.»",
    ),
    "D1_ELDER": SceneSpec(
        "Anciano",
        "Ya pasaron todos los heridos de la lista: sobra una pieza de acero. Pero el ejército aún no paga.\n"
        "Entra un anciano ishvalano con cicatrices de fuego. Le falta el brazo derecho.\n"
        "«Vivo pasando el puesto de control. Necesito trabajar para alimentar a mi familia. "
        "No puedo pagar.»\n"
        # Leads into the bench (the forge) and gives it a stake: the coal left heats the house.
        "Aun así, enciendes la forja: tendrá su brazo mañana. El carbón que sobre calentará tu casa.",
    ),
    "FORGE_1": SceneSpec(
        "Forja",
        f"La pieza que sobra alcanza para UN brazo. Tienes {config.FORGE1_COAL} de carbón. "
        "Lo forjas para el anciano; vendrá a buscarlo mañana.",
        options=(
            Option("perfect", "Forja precisa: quedan 3 de carbón", forge1(3, "good")),
            Option("decent", "Forja correcta: quedan 2 de carbón", forge1(2, "ok")),
            Option("sloppy", "Forja torpe: queda 1 de carbón", forge1(1, "poor")),
            Option("exhausted", "Forja agotada: lograda, sin carbón de sobra", forge1(0, "poor")),
            Option("crack", "Se acaba el carbón: el brazo se agrieta", forge1(0, None, cracked=True)),
        ),
        minigame="forge",
    ),
    "D1_SOLDIER": SceneSpec(
        "Soldado",
        "Pero al anochecer llega un soldado, sostenido por un compañero sano. "
        "Cicatrices de muchas batallas. También le falta el brazo derecho.\n"
        "«Me informaron que aquí recibiría mi automail.» No trae papeles.\n"
        "Su compañero lo mira todo, sin decir nada.\n"
        "El contrato no estaba completo: por eso el ejército aún no paga.",
        mood="night",
    ),
    "NIGHT_1": SceneSpec(
        "Noche",
        lambda s: (
            ("Dos hombres, y el único brazo se agrietó.\n" if s.arm_cracked else
               "Dos hombres, un solo brazo derecho.\n"
               "Bajo el banco, entre la chatarra, hay un brazo usado: oxidado, pero entero. "
               f"Con {config.SPARE_COAL_NEEDED} de carbón podrías repararlo mañana. "
               "Pero el mismo carbón calienta tu casa.\n")
            + f"La comida está cara: {config.FOOD_COST} monedas la cena, y lo mismo el carbón."
        ),
        mood="night",
        options=ledger(config.EXTRA_COAL_MAX),
        minigame="ledger",
    ),
    "D2_NEWS": SceneSpec(
        "Periódico",
        "«El ejército asegura el este. Tres aldeas evacuadas por su propia seguridad.»\n"
        # The forecast gives the ledger's heat a reason; the blame lands on the people the line above displaced.
        "«La helada seguirá toda la semana. Los refugiados acaparan el carbón.»",
    ),
    "D2_REBEL": SceneSpec(
        "???",  # Egor doesn't know him yet; his words and the box make it clear (stage.BUSTS knows "???")
        "Antes de abrir, un desconocido golpea la puerta de atrás.\n"
        f"«El anciano, {ELDER_NAME}, vino a verte. Nosotros lo mandamos. Él no sabe nada.»\n"
        "Te deja una cajita: «Son... piezas de reloj. Escóndelas en distintas partes de su brazo. "
        "Te pagaremos.»\n"
        # The mark comes last, the freshest thing he leaves you; the page with MARK_CUE shows it (a modal).
        f"«Nuestro aliado en el puesto de control deja pasar sin revisar los brazos con esta marca. {MARK_CUE}: "
        "no te la dejo.»\n"
        "Se la guarda. Se va antes de que lleguen los demás.",
    ),
    "BOTH_REFUSED": SceneSpec(
        "Taller",
        f"Llegan todos: {ELDER_NAME} y el soldado con su compañero. "
        "Pero el brazo se agrietó: no tienes nada que darles.\n"
        "El compañero mira el acero roto.\n"
        "Los dos se van sin brazo. Esa tarde, el rebelde vuelve por su cajita.",
        mood="consequence",
    ),
    "DECISION": SceneSpec(
        "Decisión",
        f"Llegan todos a la vez: {ELDER_NAME} y el soldado, sostenido por su compañero. "
        "Todos verán a quién le das el brazo nuevo.\n"
        f"{ELDER_NAME} llegó primero y armaste el brazo para él. "
        "Pero al soldado lo mandó el ejército, y el acero es del Estado.",
        options=(
            Option("elder", f"Para {ELDER_NAME}: llegó primero y lo necesita", give_new_arm(ELDER)),
            Option("soldier", "Para el soldado: lo mandó el ejército", give_new_arm(SOLDIER)),
        ),
    ),
    "FORGE_2": SceneSpec(
        "Forja",
        # Shown as one page before the bench (MINIGAME_INTRO): the decision's "therefore", and both choices.
        lambda s: f"Para {NAME[other(s)]} queda el brazo usado de debajo del banco. "
                  f"Puedes repararlo con {config.SPARE_COAL_NEEDED} de carbón, o guardar ese carbón para tu casa.",
        options=(
            Option("ok", f"Reparar: lograda con {config.SPARE_COAL_NEEDED} de carbón", forge2_ok),
            # The same outcome as "ok" after a decent forge (no coal left), so the tests skip it.
            Option("ok_slow", "Reparar: lograda con 3 de carbón", forge2_done(3),
                   available=lambda s: s.coal >= 3, representative=False),
            Option("crack", "Reparar: se acaba el carbón y se agrieta", forge2_crack),
            Option("skip", "No repararlo: guardar el carbón para tu casa", forge2_skip),
        ),
        minigame="forge",
    ),
    "REFUSAL": SceneSpec(
        "Taller",
        refusal_text,
        mood="consequence",
        options=(
            Option("bribe", f"Pagarle {config.BRIBE_COST} monedas", bribe,
                   available=rules.can_bribe),
            Option("no", "No pagarle"),
        ),
    ),
    "PARTS": SceneSpec(
        "La cajita",
        "En la trastienda, abres la cajita. Piezas pequeñas de metal aceitado. Demasiado pesadas para un reloj.",
        options=(Option("inspect", "Armar las piezas para ver qué son", set_field("inspected", True)),) + HIDE,
    ),
    "PARTS_OPEN": SceneSpec(
        "La cajita",
        "Las piezas encajan. Es una pistola.",
        options=HIDE,
    ),
    "ATTACH_1": SceneSpec(
        "Taller",
        lambda s: f"Le colocas el brazo {TO[s.first]}: alinear la articulación y fijar 3 pernos. "
                  "Si aprietas de más, sangra y puede infectarse.",
        options=(
            Option("m0", "Pernos bien fijados: riesgo de infección 0%", set_field("misses", 0)),
            Option("m1", f"Un perno muy apretado: sangra, riesgo {rules.infection_risk(1)}%", set_field("misses", 1),
                   representative=False),
            Option("m2", f"Dos pernos muy apretados: sangra, riesgo {rules.infection_risk(2)}%", set_field("misses", 2)),
            Option("m3", f"Tres pernos muy apretados: sangra, riesgo {rules.infection_risk(3)}%", set_field("misses", 3),
                   representative=False),
        ),
        minigame="attach",
    ),
    "ATTACH_2": SceneSpec(
        "Taller",
        lambda s: f"Le colocas el brazo usado {TO[other(s)]}: 2 pernos. El encaje está gastado.",
        options=(
            Option("m0", "Pernos bien fijados: riesgo de infección 0%", set_field("misses2", 0)),
            Option("m1", f"Un perno muy apretado: sangra, riesgo {rules.infection_risk(1)}%", set_field("misses2", 1),
                   representative=False),
            Option("m2", f"Dos pernos muy apretados: sangra, riesgo {rules.infection_risk(2)}%", set_field("misses2", 2)),
        ),
        minigame="attach",
    ),
    "MARK": SceneSpec(
        "Puesto de control",
        MARK_PROMPT,
        options=(
            Option("ok", "Marca bien grabada", set_field("mark", "ok")),
            Option("bad", "Marca mal grabada", set_field("mark", "bad")),
        ),
        minigame="mark",
    ),
    "SEIZED": SceneSpec("Puesto de control", seized_text, mood="consequence"),
    "WOUND": SceneSpec(
        "Noche",
        wound_text,
        mood="night",  # not the roll's colour: Egor can't know yet whose wound turned
        chance=WOUND_ROLL,
    ),
    "NIGHT_2": SceneSpec("Noche", night2_text, mood="night", options=ledger(0), minigame="ledger"),
    "D3_NEWS": SceneSpec("Periódico", d3_headline),
    "FOUND": SceneSpec("La pistola", found_text, mood="consequence"),
    "INTERROGATION": SceneSpec("Oficial", interrogation_text, mood="consequence"),
    # The rebel's morning when the pistol crossed: his label, so his portrait shows.
    "QUIET": SceneSpec(lambda s: "Rebelde" if rules.gun_crossed(s) else "Mañana", quiet_text, arrive=rebels_arrive),
    "TIGER": SceneSpec("Mañana", tiger_text, mood="consequence"),  # the other morning; never named
    "NIGHT_3": SceneSpec("Noche", night3_text, mood="night"),
    "ENDING": SceneSpec(ending_title, ending_text, mood=ending_mood),
}
