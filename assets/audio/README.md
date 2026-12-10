# Sonido

Cada sonido es un **id**. Un archivo con el nombre del id suena en el juego; si falta, el juego sigue en silencio.

```
assets/audio/music/<id>.ogg   música (se transmite en streaming)
assets/audio/amb/<id>.ogg     ambientes en bucle (el taller, la noche, los rumores)
assets/audio/sfx/<id>.ogg     efectos (.wav también sirve)
```

- La lista de ids está en `game/audio.py` (`MUSIC`, `AMBIENCE`, `STINGS`, `SFX`). Qué suena y cuándo está en `game/cues.py`.
- `uv run main.py --audio-check` muestra qué ids ya tienen archivo.
- Formato: 44.1 kHz; efectos en mono, sin silencio al inicio; música alrededor de −18 LUFS; bucles sin corte.
- Licencias: CC0 o CC-BY. Anota cada archivo con su autor y licencia en `CREDITS.md`, en la raíz del repo.
