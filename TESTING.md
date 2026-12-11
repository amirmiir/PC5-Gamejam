# Probar Fixer a mano

Prototipo sin arte: escenas de texto y cuatro minijuegos dibujados con formas simples (el banco, acoplar, la marca y las cuentas de la noche).

## Rutas directas

```
uv run main.py                          # el juego completo, desde el menú principal
uv run main.py --scene menu             # lo mismo: el menú principal (también --scene menú)
uv run main.py --scene title            # directo al título (la intro y Normal / Duro), sin el menú
uv run main.py --scene forge            # directo a la forja 1
uv run main.py --scene forge2           # directo a reparar el brazo usado
uv run main.py --scene attach           # directo a acoplar el brazo nuevo (3 pernos)
uv run main.py --scene attach2          # directo a acoplar el brazo usado (2 pernos)
uv run main.py --scene mark             # directo a grabar la marca
uv run main.py --scene bribe            # alguien se va sin brazo: ¿le pagas al compañero?
uv run main.py --scene night --mode harsh   # noche 1 (las cuentas) en modo Duro
uv run main.py --scene tiger --dev      # el tigre, con métricas
uv run main.py --dev --menu-minigames   # minijuegos como menú: recorrer ramas rápido
uv run main.py --scene forge --forge grid   # la forja vieja (cuadrícula), por si hace falta
uv run main.py --scene attach --fps 144 --dev   # forzar 144 fps (por defecto: los del monitor, entre 60 y 144)
uv run main.py --fullscreen                # pantalla completa (F11 o Alt+Enter cambia)
uv run main.py --window 1280x720           # ventana de 1280×720 (con x o con ×): uno de los tamaños de Ajustes
uv run main.py --scale 3                   # ventana de 480×360 por 3: 1440×1080
uv run pytest -q                        # pruebas automáticas
```

- **Alias para `--scene`:** `menu`, `title`, `forge`, `forge2`, `box`, `bribe`, `attach`, `attach2`, `mark`, `night`, `night2`, `day3`, `tiger`, `end`. En español también funcionan `menú`, `titulo`, `forja`, `cajita`, `soborno`, `acoplar`, `acoplar2`, `marca`, `noche`, `tigre`. Sirve cualquier id de escena (por ejemplo `D2_REBEL`, `INTERROGATION`) y no importan las mayúsculas.
- **`--scene` arma un estado creíble para esa escena:** toma el primer camino del juego que pasa por ella. Con `--mode` elige un camino de ese modo.

## Modo dev

Actívalo con `--dev`, o en *Ajustes*, opción 4 ("Métricas de depuración"). Desde el menú principal, *Ajustes* es la opción 4 (o ESC); en el título, **S**.

| Tecla | Qué hace |
|---|---|
| F1 | lista de los 463 resultados distintos; ENTER salta al día 3 de ese |
| F2 | lista de las 27 escenas; ENTER salta a esa escena |
| F9 | oculta o muestra la barra de métricas |

La barra muestra los fps (reales/objetivo), el estado, la salud de la familia, el riesgo y la tirada de infección, y lo que pasaría si el juego terminara ahora. Dentro de un minijuego muestra sus datos: el punto y la distancia al círculo en la forja (y el golpe mientras cargas), la aguja, en qué placa está la marca del rebelde.

*Ajustes*, opción 5, convierte los minijuegos en el menú de resultados, para recorrer ramas sin jugarlos.

## Qué revisar

### El menú principal (`uv run main.py`)
- [ ] El juego abre en el menú: "Fixer" arriba a la izquierda, la calle de noche sin nadie, y cuatro opciones en un cuadro abajo: 1 Comenzar, 2 Finales alcanzados, 3 Créditos, 4 Ajustes.
- [ ] Flechas arriba/abajo mueven (y dan la vuelta), ENTER elige. Los números 1–4 eligen directo. El mouse resalta la fila que pasa por encima; el clic la elige. Un clic fuera de las filas no hace nada.
- [ ] 1 Comenzar: aparece el cuadro de dificultad sobre la calle oscurecida, en dos páginas que se escriben solas con un cursor dorado. ENTER o un clic pasan a la segunda, con dos filas: 1 Normal (resaltada) y 2 Duro. Flechas, 1–2, ENTER, el mouse encima o un clic eligen. S y ESC abren *Ajustes* (ya no hay enlace "S · Ajustes" en pantalla).
- [ ] Diálogos: cuando alguien habla, cuadro con remaches, placa dorada con su nombre y su busto; la narración va en un cuadro liso sin busto, y en escenas de lugar (Taller, Decisión, Noche…) con una etiqueta gris. Las opciones van en letra grande. Un cursor dorado sigue al texto y parpadea al terminar la página; la pista "ENTER o clic para continuar" va a la derecha.
- [ ] Al elegir, la pantalla se funde a negro con un tramado (0,4 s), queda negra 0,2 s y el periódico del día 1 aparece igual (0,4 s). Durante el fundido no responde a teclas ni al mouse. Con `--scene title` no hay fundido: pasa directo.
- [ ] 2 Finales alcanzados, sin partidas terminadas: "FINALES ALCANZADOS 0 / 7", 3 casillas de Victorias y 4 de Derrotas, todas cerradas (borde gris, "FINAL n / 7" y un guion), y abajo "Todavía no has alcanzado ningún final.".
- [ ] Termina una partida desde el menú (Comenzar) y vuelve a Finales: esa casilla se abre (borde claro, número dorado, nombre y una línea), los contadores suben y el mensaje de abajo desaparece. Cerrar y abrir el juego la mantiene abierta.
- [ ] Los finales a los que llegas con `--scene`, F1 o F2 no cuentan. El progreso está en `progress.json`, junto a `main.py`: bórralo para volver a 0 / 7.
- [ ] 3 Créditos: centrados, cada rol en dorado y debajo su nombre: dirección artística y programación, curso, las dos fuentes (SIL Open Font License), hecho con, recursos adicionales.
- [ ] En Finales o Créditos: ESC, RETROCESO o ENTER vuelven al menú, con la misma opción resaltada. En Finales, un clic fuera del cuadro vuelve y uno dentro no hace nada; en Créditos, cualquier clic vuelve.
- [ ] 4 Ajustes (o ESC, o S, en el menú): se abre *Ajustes* con todas sus filas, también métricas y minijuegos como menú. ESC o un clic afuera lo cierran y vuelve el menú.
- [ ] ESC en el menú nunca cierra el juego: abre *Ajustes*. Para salir: *Ajustes* → "Salir del juego", o cerrar la ventana.
- [ ] Al final de una partida, **R** vuelve al menú principal con una partida nueva.

### Los cuadros de texto (`--scene D1_ELDER`)
- [ ] El texto se escribe solo, letra por letra y rápido, con una pausa corta después de cada oración y de cada coma.
- [ ] Cada cuadro muestra 2 oraciones como máximo, en letra grande. Cuando el texto pasa de narración a una frase entre «» (o al revés), empieza otro cuadro.
- [ ] Una cita cortada entre dos cuadros cierra con » en el primero y abre con « en el siguiente.
- [ ] ESPACIO o clic mientras se escribe: aparece el resto del cuadro (sin sonido). Otra vez: el cuadro siguiente.
- [ ] Las opciones y la flechita aparecen solo cuando el último cuadro terminó de escribirse. Antes, los números no eligen nada.
- [ ] Con *Ajustes* abierto (ESC) el texto se detiene.

### Armar el brazo (`--scene forge`)
- [ ] Las teclas 1–4, o un clic en los botones, eligen herramienta sin gastar nada. La línea punteada muestra hasta dónde puede llegar.
- [ ] Mantén ESPACIO (o el clic sobre el plano): el fantasma recorre la curva del mínimo al máximo y vuelve. Arranca muy lento (un golpe corto es preciso) y acelera mientras lo mantienes: el primer recorrido hasta el máximo tarda unos 1,4 s; pasados unos 2,4 s va a 5 recorridos por segundo y ya no se puede parar donde quieres. Al soltar, el punto avanza hasta ahí y se gasta 1 carbón.
- [ ] Remachar hace una sierra hacia la derecha, Soldar una onda en diagonal, Cablear nervios un rayo hacia arriba. Limar vuelve en línea recta hacia el inicio (no funciona en el inicio).
- [ ] Cada partida empieza en un punto un poco distinto (el cuadradito).
- [ ] Terminar un golpe dentro del círculo arma el brazo: sello "BRAZO ARMADO · n de carbón". Con 3 golpes quedan 3 de carbón.
- [ ] 2 golpes nunca alcanzan. Soldar, soldar y remachar suele bastar con 3.
- [ ] Quedarse sin carbón fuera del círculo: sello "SE AGRIETÓ". En el día 3 viene el interrogatorio.

### Reparar el brazo usado (`--scene forge2`)
- [ ] Parte más cerca del círculo. Con 2 golpes se repara (2 de carbón); 1 golpe nunca alcanza.
- [ ] Con 3 de carbón (después de una forja perfecta), repararlo en 3 golpes también vale, pero deja la casa sin calefacción.
- [ ] La tecla 5 ("No repararlo") solo funciona antes del primer golpe y guarda el carbón.

### El soborno (`--scene bribe`)
- [ ] Al rechazar a alguien, el texto dice que el compañero lo vio. Pagarle cuesta 5 monedas; si no te alcanza, solo aparece "No pagarle".
- [ ] Si no le pagas: rechazar al soldado trae al soldado, al compañero y al periódico (el tigre, el gobierno). Rechazar a Khalil trae a Khalil, al rebelde y al compañero (el tigre, los familiares).
- [ ] Si la forja 1 se agrietó, no hay soborno: falta el acero.

### Acoplar (`--scene attach` y `--scene attach2`)
- [ ] Arrastra el brazo con el mouse (o flechas) y gíralo con Q/E. Los agujeros que quedan sobre un perno se iluminan; el panel dice cuántos ("Pernos bajo agujero: 2/3").
- [ ] Cada cliente tiene su patrón: el soldado (triángulo alto), Khalil (irregular) y el brazo usado (2 pernos, entra de dos maneras). Solo un ángulo encaja los 3.
- [ ] ENTER (o el botón) encaja. Un perno al aire queda en rojo: sangra, el cliente reacciona («¡Ah!») y sube el dolor.
- [ ] Con dolor, el hombro tiembla más y más rápido, y la llave cuesta más de controlar.
- [ ] La llave: mantén el clic o ESPACIO; en la zona, el perno brilla y hace clic. Suelta ahí: limpio. Antes: queda flojo y se aprieta de nuevo. Después, o hasta el tope: muy apretado, sangra.
- [ ] Una mejor forja da una zona más ancha. El brazo usado: 2 golpes de reparación es normal, 3 es angosta.
- [ ] `--attach needle` vuelve a la aguja vieja.
- [ ] Si sangran los dos brazos, en la noche se tira una infección por cada uno: pueden morir los dos.

### Las cuentas de la noche (`--scene night` y `--scene night2`)
- [ ] Arriba se ve el texto de la noche (en la noche 2, las notas bajo la puerta). Abajo, las cuentas.
- [ ] Cena y calefacción empiezan marcadas si alcanza el dinero. 1 y 2 las quitan o las ponen; en la noche 1, 3 cambia el carbón para mañana (0, 1, 2).
- [ ] Nunca deja marcar lo que no puedes pagar. Sin carbón, la calefacción cuesta 10 (compras uno).
- [ ] "Quedan" y "carbón" muestran lo que queda; la línea de la familia avisa si tu hija enfermará.
- [ ] Comprar 1 o 2 de carbón en la noche 1 permite reparar el brazo usado al día siguiente.

### La marca del rebelde (día 2, `--scene D2_REBEL`)
- [ ] En la página «… deja pasar sin revisar los brazos con esta marca. Mírala bien: no te la dejo.», al avanzar se abre el modal "LA MARCA": la mano con la nota y la marca, sobre el diálogo oscurecido. Abajo: "[ESPACIO] Memorizar".
- [ ] ESPACIO, ENTER o un clic lo cierran y el diálogo sigue en la página siguiente. Mientras está abierto, las demás teclas y el mouse no hacen nada (ESC sí abre la pausa encima). Sale una sola vez.
- [ ] La marca de la nota es una de las cuatro placas de "Grabar la marca" (la base, en espejo, girada o sin un trazo), y cambia en cada partida nueva (R en el final). Con `RANDOM_SEED` las partidas se repiten en el mismo orden.

### Grabar la marca (`--scene mark`)
- [ ] Fondo oscuro; arriba "GRABAR LA MARCA" y "PLACA DE KHALIL // MEMORIA"; el texto "Khalil se va al puesto de control. Antes, graba en su placa la marca que te mostró el rebelde."; no hay tarjeta para copiar. Cuatro placas (A–D, todas "TRAZO FIRME") y el buril a la derecha. El orden cambia en cada partida.
- [ ] **1–4** eligen (borde dorado); **ESPACIO** o **ENTER** graban la elegida; las **flechas** también mueven la elección; pasar el mouse elige (con un clic suave) y un clic graba.
- [ ] Solo pasa la placa que el rebelde mostró en el día 2; cualquiera de las otras tres falla: aparece "Confiscado en el puesto de control". Con `--dev` cada placa lleva su nombre y la del rebelde dice "MARCA · …" en una placa dorada.
- [ ] El sello "MARCA GRABADA" sale abajo a la derecha en los dos casos. El resultado se ve en el puesto de control.

### El juego completo
- [ ] Una partida completa dura menos de 5 minutos. Con `--dev`, el tiempo está en la barra.
- [ ] El día 2 empieza con el rebelde, antes de abrir. Después llegan todos juntos: Khalil, el soldado y su compañero.
- [ ] Las burbujas del HUD se llenan en orden con quien habla (Khalil, Rebelde, Soldado, Compañero, Periódico). La noche 2 muestra a lo sumo dos.
- [ ] El día 3 no tiene decisiones: periódico y luego una de cuatro mañanas.
- [ ] La burbuja del soldado dice "Soldado" si lo rechazaste y "Ejército" si habla el ejército (la pistola cruzó, o murió).
- [ ] Marca mal grabada sin la pistola: los guardias se llevan a Khalil, y el periódico del día 3 anuncia su ejecución ("acero robado", o "brazo manipulado" si llevaba el usado).
- [ ] Si la pistola cruzó: la nota de la noche 2 cuenta los dos guardias muertos, y en la mañana tranquila los rebeldes traen comida y 20 monedas (el HUD sube).
- [ ] El reloj del HUD avanza escena a escena y nunca retrocede.
- [ ] Con `--dev`, la barra muestra los fps del monitor (60 en un monitor de 60 Hz, hasta 144). Con `--fps 60` y `--fps 144`, la aguja y la carga del banco van a la misma velocidad; a 144 solo se ven más suaves.
- [ ] Llega a los 7 finales. Con F1 en modo dev es lo más rápido, pero esos no se guardan en Finales alcanzados: solo cuentan las partidas empezadas en el título.
- [ ] En el final, **R** vuelve al menú principal (la pista de abajo lo dice).

### Ajustes (ESC en cualquier momento, S en el título, o la opción 4 del menú principal)
- [ ] ESC abre *Ajustes* y pausa el juego; ESC de nuevo vuelve. ESC ya no cierra el juego: se sale con la opción "Salir del juego".
- [ ] 1. Pantalla completa: usa la resolución del monitor, con franjas negras si hace falta. F11 o Alt+Enter también la cambian.
- [ ] 2. Tamaño de ventana: una lista desplegable (ENTER, ESPACIO, 2 o clic la abre) con los tamaños estándar 4:3, 16:9 y 16:10 que caben en tu escritorio, de 480×360 hasta 2560×1600. Cada uno dice a qué escala se ve el juego (`1600×900 ×2`): la imagen siempre crece por un número entero, centrada con franjas negras, nunca borrosa. Desactivado en pantalla completa.
- [ ] En la lista: arriba/abajo mueven, ENTER o ESPACIO aplica y cierra, ESC la cierra sin cambiar nada (y *Ajustes* sigue abierto). Con el mouse: pasar por encima resalta, clic aplica, clic afuera cierra, la rueda (o un clic en las marcas ▴/▾) muestra el resto. El tamaño actual lleva un punto (•).
- [ ] Con la lista cerrada, izquierda/derecha pasan al tamaño anterior o siguiente sin abrirla.
- [ ] Al cambiar de tamaño, *Ajustes* sigue abierto y el mouse sigue acertando, también en tamaños anchos como 1920×1080.
- [ ] 3. Sonido: 100%, 60%, 30% o silencio.
- [ ] 4 y 5 (métricas, minijuegos como menú) solo aparecen en el menú principal y en el título, o si el modo dev ya está activo.
- [ ] El mouse sigue acertando en los minijuegos (el banco, la marca, la llave) en cualquier tamaño y en pantalla completa.
- [ ] Lo elegido se recuerda al volver a abrir el juego (`settings.json`, junto a `main.py`). Un `settings.json` viejo con `"scale": 3` abre en 1440×1080; un tamaño que no cabe en tu escritorio vuelve al múltiplo entero más grande que sí cabe.

### Sonido
- [ ] `uv run main.py --audio-check` lista los ids y cuáles tienen archivo en `assets/audio/`.
- [ ] Sin archivos, o sin dispositivo de audio, el juego corre igual, en silencio.
- [ ] Con archivos: la música cambia con el ánimo de la escena (día, noche, consecuencia), con un fundido. El ambiente del taller de día y el de la noche también.
- [ ] Cada voz nueva en contra suena (`sfx_voice_join`) y suma una capa de murmullo (`amb_rumor_1..3`): con tres, el tigre.
- [ ] El banco: un bucle mientras cargas, el sonido de la herramienta al soltar, y uno distinto al armar o al agrietarse. Acoplar: perno limpio o apretado. La marca: un raspado al grabar la placa. Las cuentas: tic al marcar, cierre al terminar.

## Notas
- **La marca es provisional** (un palo, un círculo y una base). Cuando tengas el diseño real, se cambia `MARK` en `game/minigames/mark.py`: las tres casi-copias salen solas, y si la marca es simétrica se usa otra transformación para que nunca coincidan entre sí. En cada partida una de las cuatro es la del rebelde (`App.new_mark`).
- **La infección es una tirada real.** Para repetirla igual, pon `RANDOM_SEED` en `game/config.py`.
