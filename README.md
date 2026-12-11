# Fixer

> Egor arregla brazos. El pueblo decide para qué los arregló.

Juego para la game jam de **Computación Gráfica (2026-2, PC5)**, orientado a la frase **«Tres personas hacen un tigre»**. Hecho en Python con pygame. Una partida dura menos de 5 minutos.

## La frase

三人成虎: si tres personas dicen que hay un tigre en el mercado, la gente lo cree. Una mentira repetida por suficientes voces se vuelve verdad.

En Fixer, la frase es la mecánica:

- **Cada decisión deja un testigo.** Hay cinco voces posibles en tu contra: Khalil, el rebelde, el soldado (o el ejército), su compañero y el periódico del Estado.
- **La noche 2** muestra las dos primeras como burbujas en el HUD. **El día 3** llega la tercera.
- **Tres voces son el tigre:** nadie vuelve al taller, y alguien llama a tu puerta.
- El HUD separa lo que **se dice** de **la verdad**. La verdad es escasez, un error honesto o «creí que eran piezas de reloj». El rumor es que elegiste un bando.

## La historia

Ishval, últimos días de la guerra civil. Eres **Egor**, mecánico de automail e inmigrante del norte. Vives junto a los campos de refugiados con tu esposa y tu hija, que tose desde que llegó el frío.

Sobra una pieza de acero del Estado. Un anciano ishvalano y un soldado necesitan el mismo brazo derecho. Al día siguiente, un desconocido te deja una cajita: «Son... piezas de reloj.»

## Cómo se juega

- **3 días y 2 noches.** Decides a quién le das el brazo nuevo, si reparas el brazo usado para el otro, qué haces con la cajita y cuánto gastas cada noche.
- **Minijuegos:**
  - **Forja:** lleva el punto al círculo. Cada golpe gasta carbón, el mismo que calienta tu casa.
  - **Cuentas de la noche:** cena y calefacción. Cada noche sin ellas, tu hija empeora.
  - **Acoplar:** alinea los pernos con el hombro y apriétalos. Si aprietas de más, sangra y puede infectarse.
  - **La marca:** elígela de memoria. El desconocido te la mostró una sola vez.
- **Modos:** Normal (30 monedas) y Duro (25).
- **7 finales:** 3 victorias (Señalado, A oscuras, A medias) y 4 derrotas (Atrapado, Familia, Gobierno, Familiares). El menú guarda los que ya alcanzaste.

## Instalar y jugar

Requiere Python 3.12 o 3.13. Con [uv](https://docs.astral.sh/uv/):

```
uv sync
uv run main.py
```

Sin uv:

```
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install pygame numpy
python main.py
```

## Controles

| Dónde | Teclas |
|---|---|
| Texto | ESPACIO, ENTER o clic: continuar. Opciones: número, flechas + ENTER, o clic |
| Forja | 1–4: herramienta. Mantén ESPACIO (o clic en el plano) y suelta. 5: no reparar (solo en la forja 2) |
| Cuentas de la noche | 1–3 o clic: marcar o quitar. ENTER: cerrar las cuentas |
| Acoplar | Arrastra o flechas: mover. Q/E: girar. ENTER: encajar. Mantén ESPACIO o clic y suelta con la chispa: apretar |
| La marca | 1–4 o flechas: elegir. ESPACIO o ENTER: grabar |
| Siempre | ESC: Ajustes. F11 o Alt+Enter: pantalla completa |

## Opciones

```
uv run main.py --scene forge        # empezar directo en una escena o minijuego
uv run main.py --scene night --mode harsh
uv run main.py --dev                # métricas; F1 salta a cualquiera de las 463 partidas, F2 a cualquier escena
uv run main.py --fullscreen
uv run main.py --scale 3            # ventana de 1440×1080
```

La lista completa de atajos y del modo dev está en [`TESTING.md`](TESTING.md).

## Pruebas

```
uv run pytest -q
```

Más de 400 pruebas automáticas. Las reglas no dependen de pygame, y `game/explore.py` recorre cada decisión y cada tirada de dado: 61.766 caminos y 463 partidas distintas. Así se comprueba que todo final se puede alcanzar y que todo texto cabe en su caja.

## Estructura

```
main.py              la app: ventana, escenas, minijuegos, menús y transiciones
game/script.py       todo el texto, y lo que hace cada decisión
game/rules.py        las reglas del tigre (sin pygame)
game/flow.py         la máquina de estados del juego, escrita como datos
game/explore.py      recorre todos los caminos posibles
game/textui.py       escenas de texto, HUD y retratos
game/minigames/      forja, acoplar, cuentas de la noche y la marca
game/config.py       todos los números ajustables
assets/              arte, fuentes y sonido
tests/               pruebas automáticas
```

## Línea gráfica

- Lienzo de 480×360, escalado sin suavizado: un solo tamaño de píxel.
- 5 colores por estado de ánimo (día, noche, consecuencia). El arte es PNG indexado y el código cambia la paleta, así que el mismo dibujo sirve para los tres.
- Retratos en pixel art de 4 tonos, cada personaje con su color.
- Sonido: voces sin palabras, y el rumor como capas de susurros.

## Créditos

- **Dirección artística y programación:** Amir Canto Gamboa.
- **Curso:** Computación Gráfica, 2026-2.
- **Fuentes:** Tiny5 y Jacquarda Bastarda 9, ambas con licencia SIL Open Font License 1.1 (ver [`assets/font/README.md`](assets/font/README.md)).
- **Sonido:** grabaciones CC0, recortadas y mezcladas para el juego (ver [`assets/audio/CREDITS.md`](assets/audio/CREDITS.md)).
- **Referencias:** Baldur's Gate 3, Felvidek, Papers, Please y Potion Craft.
- La ambientación (Ishval, el automail) viene de *Fullmetal Alchemist*. Esos nombres solo aparecen en el texto; el arte y los personajes son originales.
