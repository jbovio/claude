# Presentador de personajes — Parte 2c: Loading screen con fundido a negro

**Serie "Presentador de personajes" — Guía paso a paso, 100 % Blueprints. Extensión de las Partes 1–2b.**

| Dato | Valor |
|---|---|
| Proyecto | `DevJam_01` |
| Motor | **Unreal Engine 5.8** |
| Serie | Parte **2c** → cierra el bloque de escenarios/cámaras. Después: 3) personajes · 4) animaciones · 5) iluminación |
| Requisito | Partes 1, 2 y 2b funcionando — en especial el contador `Cam x / N` vivo, porque su señal es la que usaremos |
| Qué se toca | **Solo `WBP_Showcase`.** Ni el gestor, ni los mapas, ni el PC |
| Idiomas | Prosa en español; nombres de assets, variables y nodos en inglés |

**Qué vamos a construir:** al pulsar otro escenario, la pantalla se funde a negro (con un "Loading..." discreto), la carga de varios segundos ocurre **detrás** del negro, y cuando el mapa nuevo ya está listo — con su cámara aplicada — el negro se desvanece y aparece el escenario terminado. También cubre el arranque: el primer mapa carga tras negro en vez de mostrar el vacío. La cámara nunca vuelve a "apuntar a la nada".

**La idea (y por qué no hay que tocar el gestor):** un loading screen necesita saber dos momentos: *empezó la carga* y *terminó la carga*. Tu sistema ya emite los dos avisos sin saberlo: `OnScenarioChanged` se dispara justo cuando `ChangeScenario` arranca la carga, y el primer `OnCameraChanged` de un mapa llega cuando su Level Blueprint corrió `RegisterCameras` — o sea, **cuando el mapa ya existe y su cámara ya está puesta**. El widget ya está suscrito a ambos. Solo falta que, además de actualizar textos, suban y bajen un telón.

---

## Conceptos básicos (léelo primero)

**Widget Animation.** Dentro del editor UMG hay un mini-editor de animación (como una línea de tiempo de video): seleccionas un elemento del widget y grabas cómo cambia una propiedad a lo largo del tiempo — aquí, la opacidad de la capa negra de 0 a 1 y de 1 a 0. Las animaciones se disparan desde el grafo con el nodo **Play Animation**.

**Render Opacity.** Cada elemento de UMG tiene una opacidad de dibujo (0 = invisible, 1 = opaco). Es la propiedad que animaremos. Ojo: opacidad 0 **no** desactiva el elemento — sigue ahí, solo que transparente.

**Visibility: Not Hit-Testable.** Precisamente porque "invisible" no significa "inofensivo": un elemento Visible, aunque transparente, **bloquea los clics** de lo que está debajo. Para que el telón nunca te secuestre los botones, su Visibility será **Not Hit-Testable (Self & All Children)**: se dibuja, pero los clics lo atraviesan. Así no hay que andar mostrándolo/ocultándolo — solo animar su opacidad.

**La bandera `IsLoading` (una variable de estado).** `OnCameraChanged` también se dispara cada vez que cambias de cámara *dentro* del mismo escenario — y ahí no queremos ningún fundido. ¿Cómo distinguir "terminó una carga" de "cambio de cámara normal"? Con una variable Boolean que representa el estado: se enciende al iniciar un cambio de escenario y se apaga con el primer aviso del mapa nuevo. Solo cuando está encendida se baja el telón. (Un primer diseño usaba la opacidad del telón como guardia — `Render Opacity > 0.5` — pero tenía una **condición de carrera**: un mapa ya visitado se recarga desde caché casi instantáneo, su aviso llega cuando el FadeIn apenas va a la mitad, el guardia lo ignora y el negro se queda pegado. Una bandera explícita no depende de tiempos: es la lección de esta parte.)

### Mapa mental

```
Click en un escenario ─► ChangeScenario ─► OnScenarioChanged ──► WBP_Showcase: telón SUBE (FadeIn)
                              │  (la carga async ocurre tras el negro, tarda lo que tarde)
                              ▼
        nivel listo ─► Level BP ▸ RegisterCameras ─► ChangeCamera(0) ─► OnCameraChanged
                                                                          │
                              WBP_Showcase: ¿IsLoading? ── sí ──► apaga IsLoading y telón BAJA (FadeOut)
                                                         └─ no ──► (cambio de cámara normal: nada)
```

---

## Parte 1 — El telón (Designer)

1. Abre `WBP_Showcase` → **Designer**. En **Hierarchy**, selecciona el **[Canvas Panel]** raíz y arrastra desde Palette un **Border** *directo al Canvas* (hermano de `Background`, no hijo) → nómbralo **`LoadingOverlay`** → ✔ **Is Variable**.
2. Con `LoadingOverlay` seleccionado, en Details:
   - **Slot (Canvas Panel Slot) → Anchors** → el icono de **pantalla completa** (el cuadrado que estira a los cuatro bordes) → **Offsets** `0, 0, 0, 0`. Debe cubrir todo.
   - **Appearance → Brush Color** = negro puro, **A = 1**.
   - **Behavior → Visibility** = **Not Hit-Testable (Self & All Children)**.
   - **Render Opacity** = `1.0` (sí, empieza opaco: cubre también la carga inicial del arranque).
3. Dentro del Border, un **Text** → contenido `Loading...` → tamaño 18, color gris claro. Céntralo: Details del Text → **Horizontal/Vertical Alignment = Center**.
4. En la **Hierarchy**, verifica que `LoadingOverlay` esté **al final de la lista de hijos del Canvas** (lo último se dibuja encima). Si te quedó arriba, arrástralo abajo. Debe tapar al panel lateral también — es un telón, tapa todo.
5. **Compile**. El Designer se verá negro: correcto, es el estado inicial.

---

## Parte 2 — Las dos animaciones

1. Abajo del Designer está la barra **Animations** (si no la ves: **Window → Animations**). Pulsa **+ Animation** → nómbrala **`FadeIn`**.
2. Con `FadeIn` seleccionada se abre la línea de tiempo. Pulsa **+ Track** → **All Named Widgets → LoadingOverlay** → en la pista, **+ Track (del propio LoadingOverlay) → Render Opacity**.
3. Grabar los dos fotogramas clave:
   - Mueve el cursor de tiempo a **0.00** → pon **Render Opacity = 0.0** (el valor se teclea en la propia pista; aparece un rombo/keyframe).
   - Mueve el cursor a **0.25** → **Render Opacity = 1.0**.
   
   Eso es todo: FadeIn = de transparente a negro en un cuarto de segundo.
4. **+ Animation** → **`FadeOut`** → mismo proceso, invertido: en **0.00** opacidad `1.0`, en **0.50** opacidad `0.0`. (La bajada un poco más lenta se siente mejor.)
5. **Compile**, **Ctrl+S**. Las animaciones aparecen ahora como variables en **My Blueprint → Animations**.

> Para previsualizar: selecciona la animación y pulsa Play en la barra de la línea de tiempo. El Designer la reproduce en vivo.

---

## Parte 3 — Subir y bajar el telón (Graph)

### Paso 3.0 — La bandera

En `WBP_Showcase` → **My Blueprint → Variables → +** → **`IsLoading`** → tipo **Boolean** (default desmarcado — aunque el arranque también funciona, porque el overlay ya empieza opaco y el primer aviso lo baja igual… con la bandera encendida; ver Paso 3.1).

### Paso 3.1 — Subirlo cuando empieza un cambio de escenario

En el **Event Graph**, localiza **`HandleScenarioChanged`** (hoy llama a `UpdatePanel`). Inserta la bandera y el fundido al inicio:

```
HandleScenarioChanged (DisplayName, Index)
 └─► Set IsLoading  [= ✔]
      └─► Play Animation  [In Animation = FadeIn]
           └─► UpdatePanel  [DisplayName, Index]        ← lo que ya tenías, ahora al final
```

- **Set IsLoading**: arrastra la variable al grafo con **Alt** presionado (crea el Set directo) y marca su casilla.
- **Play Animation**: clic derecho → escríbelo (Target = self, por defecto). En su pin **In Animation**, elige `FadeIn` en el desplegable del pin.

> El arranque queda cubierto solo: el Construct dispara `ChangeScenario [0]` → `OnScenarioChanged` → esta cadena enciende la bandera, y el overlay ya estaba opaco de fábrica.

### Paso 3.2 — Bajarlo cuando el escenario está listo

Localiza **`HandleCameraChanged`** (hoy llama a `UpdateCameraPanel`). Agrega al final la bandera y el fundido de salida:

```
HandleCameraChanged (Index, Total)
 └─► UpdateCameraPanel  [Index, Total]
      └─► Branch  [Condition = IsLoading]
            ├─ True  ─► Set IsLoading  [= ☐]
            │             └─► Play Animation  [In Animation = FadeOut]
            └─ False ─► (nada: fue un cambio de cámara normal, sin telón)
```

- **IsLoading** al Condition: arrastra la variable → Get.
- En True, primero **apagar la bandera** (Set, casilla desmarcada) y luego el **Play Animation** con `FadeOut`.

> **Por qué una bandera y no mirar la opacidad del telón:** un mapa ya visitado se recarga desde caché en una fracción de segundo; si el guardia fuera "¿el telón ya está opaco?", el aviso llegaría a mitad del FadeIn, el guardia diría que no, y el negro se quedaría pegado. La bandera dice *qué está pasando*, no *cómo se ve la pantalla* — y eso no depende de tiempos.

**Compile**, **Ctrl+S**. No hay más — ni el gestor, ni los mapas, ni el PC se enteran de que existe un loading screen.

---

## Parte 4 — Probar

1. Play en `L_Showcase`. Arranque: pantalla negra con "Loading...", y cuando `L_Corridor` está listo, el negro se desvanece revelando el escenario ya encuadrado. Sin vacío inicial.
2. Cambia a `L_Scifi_Mechanic`: fundido a negro rápido → los segundos de carga pasan en negro → fundido de vuelta con el mapa terminado.
3. Cambia de **cámara** con ▶ o ↑: transición de cámara normal, **sin** ningún parpadeo negro (el guardia en acción).
4. Alterna varios escenarios seguidos: el telón sube y baja limpio cada vez.

---

## Si algo falla

| Síntoma | Causa más probable | Solución |
|---|---|---|
| La pantalla queda negra para siempre | El primer `OnCameraChanged` nunca llega: ese mapa no llama `RegisterCameras` (guía 2b, Paso 2.2) o el Bind del widget se rompió | Verifica el contador `Cam x / N`: si está muerto, el problema es de la 2b, no de esta guía |
| No se ve ningún fundido al cambiar de escenario | El *Play Animation (FadeIn)* no está insertado en `HandleScenarioChanged`, o la animación no tiene los 2 keyframes | Paso 3.1 y Parte 2 |
| Parpadeo negro al cambiar de cámara dentro del mismo escenario | Falta el **Branch** de la bandera, o el FadeOut cuelga del False | Paso 3.2 |
| El negro se queda pegado **solo en mapas ya visitados** (recargan rápido) | Estás usando el guardia viejo de opacidad (`Render Opacity > 0.5`) en vez de la bandera `IsLoading` | Pasos 3.0–3.2: la bandera elimina la condición de carrera |
| El telón baja pero al instante vuelve a subir | El `Set IsLoading (☐)` falta en la rama True, así el siguiente aviso vuelve a entrar como "cargando" | Paso 3.2 |
| El negro aparece pero los textos del panel no se ven nunca | `LoadingOverlay` está bien, pero quedó **antes** que el panel en la Hierarchy y... al revés: si el panel no se ve es que el telón nunca baja — mismo caso que la fila 1 | Fila 1 |
| Los botones dejan de responder aun sin telón visible | Visibility del overlay quedó en **Visible** (bloquea clics aunque sea transparente) | Parte 1: **Not Hit-Testable (Self & All Children)** |
| El telón se dibuja **debajo** del panel (se ve el panel sobre negro) | Orden en la Hierarchy: el overlay debe ser el **último** hijo del Canvas | Parte 1, punto 4 |
| Al arrancar se ve un frame del vacío antes del negro | **Render Opacity** por defecto del overlay quedó en `0` | Parte 1: default `1.0` |
| *Play Animation* no encuentra `FadeIn` en el desplegable | La animación se creó pero no compilaste, o la nombraste distinto | Parte 2, Compile |
| El fundido corre pero "a saltos" | Keyframes duplicados o en tiempos raros en la pista | Abre la animación y deja solo dos keyframes por pista |

---

## Lo que aprendiste (y vas a reutilizar)

- **Widget Animations + Play Animation** → cualquier transición de UI (paneles que se deslizan, botones que pulsan). En la Parte 4 de la serie las usaremos de nuevo.
- **Render Opacity vs Visibility, y Not Hit-Testable** → la diferencia entre *verse* y *estorbar*; esencial en cualquier HUD.
- **Reusar los dispatchers como señales de ciclo de vida** → "empezó / terminó" ya existía en tu sistema; el loading screen solo escuchó. Cuando llegue el gestor de personajes, sus spawns se colgarán de las mismas señales.
- **Variables de estado (banderas)** → representar "qué está pasando" con un Boolean explícito en vez de deducirlo de cómo se ve la pantalla; evita condiciones de carrera y es el patrón de cualquier máquina de estados que hagas después.

## Para ampliar cuando esto funcione

- **Spinner o puntos animados:** anima el "Loading..." (una pista de **Render Transform → Angle** girando una imagen, o keyframes de texto).
- **Bloquear clics durante la carga:** si quieres que el telón SÍ bloquee mientras está subido, cámbiale la Visibility a **Visible** al hacer FadeIn y a **Not Hit-Testable** al terminar FadeOut (nodo **Set Visibility** antes/después de cada Play Animation).
- **Tiempo mínimo de telón:** si un mapa carga instantáneo, el fundido puede verse "nervioso"; un **Delay 0.3** antes del FadeOut lo suaviza.
- **Imagen de fondo por escenario:** en vez de negro, una captura del escenario destino (un `Image` cuyo Brush cambias según el índice) — nivel pro de presentación.
