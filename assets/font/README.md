# Fuentes

Las escenas de texto usan la **opción A** de la guía de estilo (`my-docs/style-guide.md` §2), la misma de las maquetas de Penpot:

| Archivo | Uso | Tamaño / interlínea | Autor | Licencia |
|---|---|---|---|---|
| `Tiny5-Regular.ttf` | texto y UI; titulares | 8 px / 11; 16 px / 19 | Stefan Schmidt (The Tiny5 Project Authors, https://github.com/Gissio/font_tiny5) | SIL Open Font License 1.1: `Tiny5-OFL.txt` |
| `JacquardaBastarda9-Regular.ttf` | cabecera del periódico | 26 px / 31 | Sarah Cadigan-Fried (The Soft Type Project Authors, https://github.com/scfried/soft-type-jacquarda-bastarda) | SIL Open Font License 1.1: `JacquardaBastarda9-OFL.txt` |

- `Tiny5-Regular.ttf` es el archivo variable de Google Fonts, `Tiny5[BLED,JITT,ROND,wdth,wght].ttf`, renombrado. pygame usa su instancia por defecto, que es nítida a 8 y 16 px.
- Cada licencia OFL va junto a su fuente, con el nombre de la fuente delante porque las dos se llamaban `OFL.txt`.
- El texto se dibuja sin antialias, solo en esos tamaños y sin escalar.

## Cambiar a la opción B (Pixel Operator, CC0)

La elección de fuentes está en un solo lugar: `game/fonts.py`.

1. Copia `PixelOperator8.ttf`, `PixelOperator-Bold.ttf` y su `LICENSE.txt` (renómbralo `PixelOperator-LICENSE.txt`) desde `my-docs/references/fonts/pixeloperator/` a esta carpeta.
2. En `game/fonts.py`, cambia `CHOICE = "A"` por `CHOICE = "B"`.
3. Agrega aquí la fila: Pixel Operator, de Jayvee Enaguas (https://www.dafont.com/pixel-operator.font), CC0 1.0.

Pixel Operator no tiene `−`, `→`, `●` ni `○`, y es casi el doble de ancha: los textos largos ocupan más páginas. `uv run pytest -q` comprueba que todo siga cabiendo. Probado con los textos de hoy: las escenas de texto caben, pero algunas opciones largas de los minijuegos como menú (forja, acoplar, cuentas; solo en modo dev) no caben en una fila, y `tests/test_ui_style.py` lo señala.
