"""What every scene says and what every choice does. Placeholder text in Spanish.

The minigames (forge, attach, mark) are plain choices for now. The real
minigames will replace them later and must write the same GameState fields.

Names: you are Egor, an immigrant from the north who lives by the refugee camps.
The elder is "el anciano" until the rebel names him on day 2: Khalil.
"""

from dataclasses import dataclass
from typing import Callable

from game import config, rules
from game.rules import ELDER, REBEL, SOLDIER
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


def forge2_ok(s: GameState) -> None:
    s.coal -= config.SPARE_COAL_NEEDED
    s.spare = "ok"
    setattr(s, f"{other(s)}_served", True)


def forge2_crack(s: GameState) -> None:
    s.coal = 0
    s.spare = "crack"


def forge2_skip(s: GameState) -> None:
    s.spare = "skip"  # the coal stays for the house


def spend(food: bool, heat: bool):
    """A night's choice: food costs coins, heat costs forge coal. What you skip hurts the family."""
    def effect(s: GameState) -> None:
        if food:
            s.coins -= config.FOOD_COST
        if heat:
            s.coal -= config.HEAT_COAL
        s.unmet += (not food) + (not heat)
    return effect


def choose_mode(mode: str):
    def effect(s: GameState) -> None:
        s.mode = mode
        s.coins = config.MODES[mode]
    return effect


def pay_silence(s: GameState) -> None:
    s.reply = "pay"
    s.coins -= config.SILENCE_COST


def set_field(name: str, value):
    def effect(s: GameState) -> None:
        setattr(s, name, value)
    return effect


def infect_first(s: GameState) -> None:
    s.infected = s.first


def infection_chance(s: GameState) -> float:
    return rules.infection_risk(s.misses) / 100


# The rumor: what people say, and the truth it beats.

def truth_line(s: GameState) -> str:
    if s.arm_cracked:
        return "El brazo se agrietó en la forja."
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
    side = rules.rumor_side(s)
    if n == 2:
        return TWO_VOICES["army"] if side == "army" else TWO_VOICES["rebel"][soldier_reason(s)]
    if s.arm_cracked:
        return STOLEN_STEEL
    return THREE_VOICES[side]


def voice_note(s: GameState, who: str) -> str:
    if who == ELDER:
        if rules.elder_dead_by_infection(s):
            return f"La familia de {ELDER_NAME} dice que tu brazo lo mató."
        if rules.elder_dead_by_mark(s):
            return f"La familia de {ELDER_NAME} dice que murió por tu culpa."
        return f"{ELDER_NAME} cuenta en el campo que lo echaste."
    if who == REBEL:
        if not s.elder_served:
            reason = "prefieres ayudar a los poderosos antes que a los necesitados"
        elif rules.elder_dead(s):
            reason = f"le fallaste a {ELDER_NAME}"
        else:
            reason = "armas a sus soldados y no ayudas a los tuyos"
        return f"El rebelde dice que {reason}."
    reason = soldier_reason(s)
    if reason == "gun":
        return "El ejército sospecha de los talleres de automail. El tuyo es el más cercano al campo."
    if reason == "dead":
        return "Los compañeros del soldado dicen que tus brazos matan soldados a propósito."
    if s.arm_cracked:
        return "El soldado reporta que el acero del Estado desapareció en tu taller."
    return "El soldado reporta que le negaste el acero del Estado."


# Text that depends on what happened. The newspaper is the state's: true facts, propaganda framing.

def night2_text(s: GameState) -> str:
    voices = rules.night2_voices(s)
    if voices:
        notes = "Notas bajo la puerta:\n" + "\n".join(voice_note(s, v) for v in voices)
    else:
        notes = "Nadie habla de ti esta noche."
    return f"{notes}\n{family_line(s)} ¿Qué compras esta noche?"


def d3_headline(s: GameState) -> str:
    if s.arm_cracked:
        return "«Desaparece acero del Estado en un taller junto al campo de refugiados.»"
    if rules.gun_crossed(s):
        return ("«Terroristas ishvalanos asesinan a dos guardias en el puesto de control. "
                "Se especula con contrabando en brazos de automail.»")
    if rules.soldier_dead(s):
        return "«Muere un héroe de guerra por un brazo defectuoso. El ejército investiga al taller.»"
    return "«La victoria está cerca. Los pueblos del este, pacificados.»"


def man_fate(s: GameState, who: str) -> str:
    served = s.soldier_served if who == SOLDIER else s.elder_served
    dead = rules.soldier_dead(s) if who == SOLDIER else rules.elder_dead(s)
    if not served:
        return ""
    if dead:
        return f"{NAME_CAP[who]} murió."
    if who == SOLDIER:
        return "El soldado volvió al frente."
    return f"{ELDER_NAME} cruzó el puesto de control. Su brazo funciona: ya trabaja."


def quiet_text(s: GameState) -> str:
    lines = [man_fate(s, ELDER), man_fate(s, SOLDIER)]
    if rules.gun_crossed(s):
        lines.append("Los rebeldes te traen comida y dinero.")
    return "\n".join(line for line in lines if line)


def third_text(s: GameState) -> str:
    """A guard on duty, not the wounded soldier: he does not care about his comrade."""
    return ("Entra un soldado de guardia, sano y aburrido. Del herido que atendiste no sabe nada, "
            "ni le importa.\n"
            f"«Ya lo oí dos veces: {rumor_sentence(s, [ELDER, REBEL])} ¿Es verdad?»")


def tiger_text(s: GameState) -> str:
    return (
        "No te cree. La tercera voz se suma.\n"
        f"La verdad ya no importa: «{truth_line(s)}»\n"
        f"«{THREE_VOICES[rules.rumor_side(s)]}»"
    )


def empty_text(s: GameState) -> str:
    return f"Nadie viene al taller.\nEl titular de hoy: «{THREE_VOICES[rules.rumor_side(s)]}»"


def seized_text(s: GameState) -> str:
    if s.parts == ELDER:
        return (f"Los guardias no reconocieron la marca. Al desarmar el brazo de {ELDER_NAME}, "
                "encontraron una pistola.")
    return (f"Los guardias no reconocieron la marca y le quitaron el brazo a {ELDER_NAME}: "
            "es acero del Estado.\nSin brazo, no puede trabajar.")


def wound_text(s: GameState) -> str:
    if s.infected:
        return f"La herida {OF[s.first]} se infectó. No pasó la noche."
    return f"La herida {OF[s.first]} sangró, pero sanó."


def found_text(s: GameState) -> str:
    if s.parts == SOLDIER and rules.soldier_dead(s):
        return "Al revisar el cuerpo del soldado, el ejército encontró una pistola dentro de su brazo."
    if s.parts == SOLDIER:
        return "El soldado vuelve con tu brazo. Dentro encontró una pistola desarmada."
    return "Tu nombre está en el informe del puesto de control: la pistola salió de tu taller."


def interrogation_text(s: GameState) -> str:
    return ("Un oficial viene a buscar el acero del Estado. Le dices la verdad: se agrietó en la forja.\n"
            "«El acero del Estado no se agrieta solo.»\n"
            f"Esa tarde, el pueblo ya lo repite: «{STOLEN_STEEL}»")


def night3_text(s: GameState) -> str:
    if rules.gun_found(s):
        return "Golpes en la puerta. Son soldados."
    if rules.tiger(s):
        return "Golpes en la puerta."
    if rules.family_lost(s):
        return "Hace frío. Tu hija tose toda la noche."
    return "La noche pasa en silencio. Tu familia duerme."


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
        return ("Los dos tienen su brazo. Devolviste la pistola.\n"
                f"Los rebeldes dicen que trabajas para el ejército.\n{WAR_ENDS}")
    if end == "win_dark":
        knew = "Sabías que era una pistola." if s.inspected else "Creías que eran piezas de reloj."
        return (f"{knew} Dos guardias murieron en el puesto de control.\n"
                f"Los rebeldes te traen comida y dinero.\n{WAR_ENDS}")
    if end == "win_bitter":
        if s.reply == "pay":
            why = "Un soldado de guardia miró a otro lado por una moneda."
        elif rules.soldier_dead(s) or rules.elder_dead(s):
            why = "Una infección. Un error honesto que nadie cree honesto."
        else:
            why = "El soldado nunca te perdonó, y el ejército todavía no te paga."
        return f"Sobreviviste. {why}\n{WAR_ENDS}"
    if end == "lose_caught":
        knew = "" if s.inspected else " Creías que eran piezas de reloj."
        return ("No hizo falta un rumor: había una pistola en tu brazo." + knew +
                "\nTe fusilan por rebelde. Tu familia paga contigo.")
    if end == "lose_family":
        return ("Sobreviviste al rumor, pero no al invierno.\n"
                "Con frío y hambre, tu hija enfermó. Tu familia no llegó a la primavera.")
    if end == "lose_gov":
        if s.arm_cracked:
            return (f"Tres voces: «{STOLEN_STEEL}»\n"
                    "Te acusan de vender bienes del Estado. Tu taller queda cerrado.")
        return f"Tres voces: «{THREE_VOICES['rebel']}»\nEl gobierno te lleva. Tu taller queda cerrado."
    return f"Tres voces: «{THREE_VOICES['army']}»\nLos familiares de los muertos llaman a tu puerta."


def ending_mood(s: GameState) -> str:
    return "day" if rules.ending(s).startswith("win") else "consequence"


HIDE = (
    Option("elder", f"Esconderlas en el brazo de {ELDER_NAME}", set_field("parts", ELDER),
           available=lambda s: s.elder_served),
    Option("soldier", "Esconderlas en el brazo del soldado", set_field("parts", SOLDIER),
           available=lambda s: s.soldier_served),
    Option("returned", "Devolvérselas al rebelde", set_field("parts", "returned")),
)


def can_eat(s: GameState) -> bool:
    return s.coins >= config.FOOD_COST


def can_heat(s: GameState) -> bool:
    return s.coal >= config.HEAT_COAL


SPEND = (
    Option("both", "Comida y calefacción (-1 moneda, -1 carbón)", spend(True, True),
           available=lambda s: can_eat(s) and can_heat(s)),
    Option("food", "Solo comida: la casa queda fría", spend(True, False), available=can_eat),
    Option("heat", "Solo calefacción: no hay cena", spend(False, True), available=can_heat),
    Option("none", "Nada esta noche", spend(False, False)),
)


def family_status(s: GameState) -> str:
    return ["bien", "débil", "enferma"][min(s.unmet, 2)]


def family_line(s: GameState) -> str:
    return {0: "Tu familia está bien.", 1: "Tu hija está débil."}.get(s.unmet, "Tu hija está enferma.")


def refusal_text(s: GameState) -> str:
    why = {
        "skip": "Guardas el carbón para tu casa.",
        "crack": "El brazo usado se agrietó.",
    }.get(s.spare, "No alcanza el carbón para reparar el brazo usado.")
    return f"{why} {NAME_CAP[other(s)]} se va sin brazo.\nEl pueblo dirá que elegiste."


SCENES: dict[str, SceneSpec] = {
    "TITLE": SceneSpec(
        "Fixer",
        "Ishval, últimos días de la guerra civil. Eres Egor, mecánico de automail, "
        "inmigrante del norte. Vives junto a los campos de refugiados con tu esposa y tu hija.\n\n"
        "Prototipo de texto.",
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
        "Los heridos de la lista ya pasaron todos, pero el ejército aún no paga el contrato. "
        "Sobra una pieza de acero.\n"
        "Entra un anciano con cicatrices de fuego. Le falta el brazo derecho.\n"
        "«Vivo pasando el puesto de control. Necesito trabajar para alimentar a mi familia. "
        "No puedo pagar.»",
    ),
    "FORGE_1": SceneSpec(
        "Forja",
        "La pieza que sobra alcanza para UN brazo. Tienes 6 de carbón. "
        "Lo forjas para el anciano; vendrá a buscarlo mañana.\n"
        "[Aquí irá el minijuego de forja.]",
        options=(
            Option("perfect", "Forja precisa: quedan 3 de carbón", forge1(3, "good")),
            Option("decent", "Forja correcta: quedan 2 de carbón", forge1(2, "ok")),
            Option("sloppy", "Forja torpe: queda 1 de carbón", forge1(1, "poor")),
            Option("crack", "Se acaba el carbón: el brazo se agrieta", forge1(0, None, cracked=True)),
        ),
    ),
    "D1_SOLDIER": SceneSpec(
        "Soldado",
        "Al anochecer llega un soldado. Cicatrices de muchas batallas. Le falta el brazo derecho.\n"
        "«Me informaron que aquí recibiría mi automail.»\n"
        "El contrato no estaba completo. Quizás por eso el ejército aún no paga.",
        mood="night",
    ),
    "NIGHT_1": SceneSpec(
        "Noche",
        lambda s: (
            "Los dos necesitan el mismo brazo derecho, "
            + ("y el único se agrietó.\n" if s.arm_cracked else "y solo hay uno.\n")
            + "En el estante, un brazo usado: con 2 de carbón podrías repararlo mañana. "
            "Pero el mismo carbón calienta tu casa.\n"
            "La comida está cara. ¿Qué compras esta noche?"
        ),
        mood="night",
        options=SPEND,
    ),
    "D2_NEWS": SceneSpec(
        "Periódico",
        "«El ejército asegura el este. Tres aldeas evacuadas por su propia seguridad.»",
    ),
    "D2_REBEL": SceneSpec(
        "Rebelde",
        f"«{ELDER_NAME} vino a verte, ¿no? Nosotros lo mandamos. Él no sabe nada, y es mejor así.»\n"
        "«Nuestro aliado en el puesto de control deja pasar los brazos con esta marca en la placa.»\n"
        "Te deja una cajita: «Son... piezas de reloj. Escóndelas en distintas partes de su brazo.»",
    ),
    "BOTH_REFUSED": SceneSpec(
        "Taller",
        "El brazo se agrietó. No tienes nada que darles.\n"
        f"El soldado y {ELDER_NAME} se van con las manos vacías. El rebelde se lleva su cajita.",
        mood="consequence",
    ),
    "DECISION": SceneSpec(
        "Decisión",
        f"Vuelven los dos. {ELDER_NAME} llegó primero y forjaste el brazo para él. "
        "Al soldado lo mandó el ejército, y el acero es del Estado. "
        "¿Para quién es el brazo nuevo?",
        options=(
            Option("elder", f"Para {ELDER_NAME}: llegó primero y lo necesita", give_new_arm(ELDER)),
            Option("soldier", "Para el soldado: lo mandó el ejército", give_new_arm(SOLDIER)),
        ),
    ),
    "FORGE_2": SceneSpec(
        "Forja",
        lambda s: f"Con 2 de carbón puedes reparar el brazo usado para {NAME[other(s)]}. "
                  "Ese carbón también calienta tu casa.\n"
                  "[El mismo minijuego de forja, con menos carbón.]",
        options=(
            Option("ok", "Reparar: lograda", forge2_ok),
            Option("crack", "Reparar: se acaba el carbón y se agrieta", forge2_crack),
            Option("skip", "No repararlo: guardar el carbón para tu casa", forge2_skip),
        ),
    ),
    "REFUSAL": SceneSpec("Taller", refusal_text, mood="consequence"),
    "PARTS": SceneSpec(
        "La cajita",
        "Piezas pequeñas de metal aceitado. Demasiado pesadas para un reloj.",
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
                  "Si aprietas de más, sangra y puede infectarse.\n[Aquí irá el minijuego.]",
        options=(
            Option("clean", "Pernos bien fijados: riesgo de infección 0%", set_field("misses", 0)),
            Option("tight", "Dos pernos muy apretados: sangra, riesgo 50%", set_field("misses", 2)),
        ),
    ),
    "ATTACH_2": SceneSpec("Taller", lambda s: f"{NAME_CAP[other(s)]} también se lleva un brazo."),
    "MARK": SceneSpec(
        "Puesto de control",
        f"Graba en la placa del brazo de {ELDER_NAME} la marca del rebelde. "
        "El aliado en el puesto de control tiene que reconocerla.\n"
        "[Aquí irá el dibujo y la red neuronal.]",
        options=(
            Option("ok", "Marca bien grabada", set_field("mark", "ok")),
            Option("bad", "Marca mal grabada", set_field("mark", "bad")),
        ),
    ),
    "SEIZED": SceneSpec("Puesto de control", seized_text, mood="consequence"),
    "WOUND": SceneSpec(
        "Noche",
        wound_text,
        mood=lambda s: "consequence" if s.infected else "night",
        chance=(
            Chance("infected", infection_chance, infect_first),
            Chance("healed", lambda s: 1 - infection_chance(s)),
        ),
    ),
    "NIGHT_2": SceneSpec("Noche", night2_text, mood="night", options=SPEND),
    "D3_NEWS": SceneSpec("Periódico", d3_headline),
    "FOUND": SceneSpec("La pistola", found_text, mood="consequence"),
    "INTERROGATION": SceneSpec("Oficial", interrogation_text, mood="consequence"),
    "QUIET": SceneSpec("Mañana tranquila", quiet_text),
    "THIRD": SceneSpec("Soldado de guardia", third_text),
    "REPLY": SceneSpec(
        "Tu respuesta",
        "¿Qué le dices?",
        options=(
            Option("pay", f"Darle {config.SILENCE_COST} moneda para que mire a otro lado",
                   pay_silence, available=rules.can_pay),
            Option("truth", "Decirle la verdad", set_field("reply", "truth")),
        ),
    ),
    "TIGER_BORN": SceneSpec("El tigre", tiger_text, mood="consequence"),
    "EMPTY": SceneSpec("Taller vacío", empty_text, mood="consequence"),
    "NIGHT_3": SceneSpec("Noche", night3_text, mood="night"),
    "ENDING": SceneSpec(ending_title, ending_text, mood=ending_mood),
}
