# Presentador de personajes — Parte 2: Una cámara propia por escenario

**Serie "Presentador de personajes" — Guía paso a paso, 100 % Blueprints.**

| Dato | Valor |
|---|---|
| Proyecto | `DevJam_01` |
| Motor | **Unreal Engine 5.8** |
| Serie | **Parte 2 de 5** → 1) escenarios ✔ · **2) cámara por escenario** · 3) personajes · 4) animaciones · 5) iluminación |
| Requisito | La **Parte 1** funcionando: el selector carga mapas de `SwitchMaps` y el panel responde |
| Qué se toca | Solo los **mapas de `SwitchMaps`** (los de la carpeta). `BP_ScenarioManager`, el widget, el GM y el PC **no se tocan** |
| Idiomas | Prosa en español; nombres de assets, variables y nodos en inglés |

**Qué vamos a construir:** hoy la vista siempre es la `ShowcaseCamera` fija del gestor, y un encuadre único no le queda bien a mapas tan distintos como `L_Corridor` y `L_Scifi_Mechanic`. Al terminar esta parte, **cada mapa tendrá dentro un Camera Actor encuadrado a su medida**, y al hacer el switch la vista saltará automáticamente a la cámara del escenario cargado. La `ShowcaseCamera` del gestor se queda como cámara de arranque y de respaldo (para mapas que no tengan cámara propia).

**La idea:** si la cámara vive *dentro* del mapa, viaja con él — se carga cuando el mapa se carga y se destruye cuando se descarga. Solo falta que alguien diga "usa esta cámara" en el momento justo. Ese alguien será el **Level Blueprint** del propio mapa: su `Event BeginPlay` se dispara **cada vez que el nivel se carga** (también como instancia con *Load Level Instance*), que es exactamente el momento del switch. Tres nodos por mapa y cero cambios en el gestor.

---

## Conceptos básicos (léelo primero)

**Camera Actor.** Hasta ahora usaste la cámara como *componente* (dentro de `BP_ScenarioManager`). También existe como **actor independiente** que se coloca en el nivel, como un cubo o una luz. Es lo que usan los encuadres fijos: la colocas, la orientas y queda guardada con el mapa. (Existe también el **Cine Camera Actor**, con enfoque y profundidad de campo de cine — sirve igual aquí, pero empieza con el sencillo.)

**View Target (el "ojo" del jugador).** El Player Controller siempre está mirando a través de *algo*: su view target. El nodo **Set View Target with Blend** se lo cambia: "a partir de ahora, mira a través de esta cámara". El *Blend* es una transición suave opcional entre la vista anterior y la nueva.

**Level Blueprint.** Cada mapa tiene un Blueprint propio, pegado al mapa, que no se ve en el Content Browser: se abre desde la barra de herramientas del editor de niveles. Su superpoder, y la razón de usarlo aquí: **puede referenciar directamente a los actores colocados en ese mapa** ("esta cámara de aquí"), cosa que un Blueprint normal no puede hacer. Su límite: solo existe dentro de su mapa, no es reutilizable — por eso la lógica *general* vive en `BP_ScenarioManager` y aquí solo va lo *local* del mapa.

**BeginPlay en niveles streameados.** El `Event BeginPlay` de un Level Blueprint no corre solo "al dar Play": corre **cada vez que ese nivel entra al mundo**. Con *Load Level Instance*, eso es cada vez que el switch lo carga — y si sales y vuelves a entrar al escenario, corre otra vez. Justo lo que necesitamos.

**Pilot (encuadrar mirando por la cámara).** Herramienta del editor para encuadrar rápido: "montarte" en la cámara y volar el viewport con ella; donde te detienes, ahí queda la cámara. Adiós a adivinar números de Location/Rotation.

### Mapa mental del cambio

```
ANTES (Parte 1):                           AHORA (Parte 2):
                                       
 ShowcaseCamera (fija, en el gestor)        ShowcaseCamera = solo arranque/respaldo
        │                                        │
        └── única vista, para todos              ├── L_Corridor        ── CamCorridor      ┐ cada mapa trae su
                                                 └── L_Scifi_Mechanic ── CamScifi          ┘ cámara y su encuadre

 Al cargarse un mapa (switch):
   su Level Blueprint ▸ Event BeginPlay
      └─► Get Player Controller ▸ Set View Target with Blend [New View Target = su cámara]
```

> **Regla de oro de siempre:** al terminar en cada Level Blueprint, **Compile** y **Ctrl+S** (el Level Blueprint se guarda con el mapa).

> **Edita las copias correctas.** Tus escenarios activos son los que están **dentro de `Content/Maps/SwitchMaps`** (los duplicados de la Parte 1). Ábrelos con doble clic desde esa carpeta — si editas los originales de otra carpeta, no verás ningún cambio en el presentador.

---

## Parte 1 — Colocar y encuadrar la cámara en `L_Corridor`

### Paso 1.1 — Colocarla

1. En el Content Browser, doble clic en **`Content/Maps/SwitchMaps/L_Corridor`** para abrirlo.
2. **Window → Place Actors** → en el buscador del panel escribe `Camera` → arrastra **Camera Actor** al viewport, más o menos donde imaginas el punto de vista.
3. En el **Outliner**, selecciónala y renómbrala (**F2**) a **`ShowcaseCam`** (solo por orden; el nombre no afecta la lógica).

### Paso 1.2 — Encuadrarla con Pilot

1. **Clic derecho sobre la cámara en el viewport** (o sobre `ShowcaseCam` en el Outliner) → **Pilot 'ShowcaseCam'**. El viewport ahora ES la cámara: se enmarca con un borde y arriba a la izquierda aparece el icono de una claqueta/cámara.
2. Vuela como siempre (botón derecho + WASD, rueda para velocidad) hasta lograr el encuadre que quieres para el corredor.
3. Pulsa el icono de **Eject** (arriba a la izquierda del viewport, el símbolo de expulsar) para bajarte. La cámara se queda exactamente donde la dejaste.
4. Con la cámara seleccionada verás un recuadro de **vista previa** en la esquina del viewport: úsalo para ajustes finos moviéndola con los gizmos normales.

> Si el recuadro de vista previa no aparece, actívalo en **Editor Preferences → Level Editor → Viewport → Preview Selected Cameras**.

### Paso 1.3 — Decirle al mapa que la use (su Level Blueprint)

1. Con `L_Corridor` abierto y **`ShowcaseCam` seleccionada** en el Outliner, ve a la barra de herramientas del editor → botón **Blueprints** (icono azul de blueprint) → **Open Level Blueprint**.
2. Se abre un grafo con `Event BeginPlay` y `Event Tick` deshabilitados o vacíos. En un espacio vacío, **clic derecho** → la primera opción del menú será **Create a Reference to ShowcaseCam** (aparece porque la cámara está seleccionada en el nivel) → elígela. Aparece un nodo azul ovalado `ShowcaseCam`.
3. Construye:

```
Event BeginPlay
 └─► Get Player Controller  [Player Index = 0]
      └─► Set View Target with Blend
            [Target = Return Value (del Get Player Controller),
             New View Target = ShowcaseCam,
             Blend Time = 0.0]
```

Cómo obtener cada nodo:

- **Event BeginPlay**: si está en gris ("disabled"), conéctale algo y revive; es el mismo de siempre.
- **Get Player Controller**: clic derecho → escríbelo. Deja **Player Index = 0**.
- **Set View Target with Blend**: arrastra desde el **Return Value** del Get Player Controller y escríbelo. Conecta el nodo `ShowcaseCam` al pin **New View Target**.
- **Blend Time = 0**: cambio de vista instantáneo. (¿Por qué no un blend suave? Porque al hacer switch la cámara *anterior* vive en el mapa que se acaba de descargar — ya no existe, y no se puede transicionar *desde* algo destruido. La transición bonita llegará en otra parte de la serie con un fundido a negro.)

4. **Compile** → cierra el Level Blueprint → **Ctrl+S** en el mapa.

---

## Parte 2 — Repetir en `L_Scifi_Mechanic`

Exactamente lo mismo, con su propio encuadre:

1. Abre **`Content/Maps/SwitchMaps/L_Scifi_Mechanic`**.
2. **Place Actors → Camera Actor** → renómbrala `ShowcaseCam` (cada mapa tiene la suya; no chocan entre mapas).
3. **Pilot** → encuadra el taller sci-fi → **Eject**.
4. **Open Level Blueprint** → con la cámara seleccionada, **Create a Reference to ShowcaseCam** → misma cadena: `Event BeginPlay → Get Player Controller → Set View Target with Blend [New View Target = ShowcaseCam, Blend Time = 0]`.
5. **Compile**, **Ctrl+S**.

Cuando agregues un escenario nuevo a `SwitchMaps` en el futuro, estos dos pasos (cámara + 3 nodos en su Level Blueprint) son parte de su "checklist". Si un mapa no tiene cámara, no pasa nada: se queda viendo desde la `ShowcaseCamera` del gestor — el sistema no se rompe.

---

## Parte 3 — Probar

1. Abre `L_Showcase` (el del presentador, como siempre) y **Play**.
2. Arranque: un instante desde la `ShowcaseCamera` del gestor y, en cuanto `L_Corridor` termina de cargar, la vista salta a **su** cámara con el encuadre que le diste.
3. Pulsa **L_Scifi_Mechanic** en la lista: el mapa cambia **y el encuadre también** — cada escenario se presenta desde su propio punto de vista.
4. Alterna con ◀ ▶ y las flechas: cada vuelta al escenario re-ejecuta su BeginPlay y reaplica su cámara.

> **Depurar:** si un mapa no cambia de cámara, abre ese mapa → su Level Blueprint → pon un **Print String** (`"Camara de Corridor activa"`) tras el Set View Target. Si al hacer switch no se imprime, el BeginPlay no está corriendo (¿guardaste el mapa? ¿editaste la copia de SwitchMaps?); si se imprime pero la vista no cambia, el pin **New View Target** quedó sin conectar.

---

## Si algo falla

| Síntoma | Causa más probable | Solución |
|---|---|---|
| El switch funciona pero la vista nunca cambia (siempre la cámara del gestor) | La cadena del Level Blueprint no corre: mapa sin guardar, o editaste el mapa original en vez de la **copia de `SwitchMaps`** | Abre el de `SwitchMaps`, revisa su Level Blueprint, Ctrl+S |
| Solo un mapa cambia de cámara y el otro no | Al segundo mapa le falta su propia cadena (cada Level Blueprint es independiente; no se copia solo) | Parte 2 |
| **Create a Reference to…** no aparece en el menú del Level Blueprint | La cámara no estaba seleccionada en el Outliner al hacer clic derecho, o abriste el Level Blueprint de otro mapa | Selecciona `ShowcaseCam` en el Outliner de ESE mapa y reintenta |
| Al cambiar de escenario hay un parpadeo de un instante (vista rara o negra) | Normal: entre que el mapa viejo se descarga y el nuevo aplica su cámara pasan unos frames sin view target válido | Se elimina con el fundido a negro que haremos más adelante en la serie; por ahora es cosmético |
| La vista queda torcida o dentro de una pared en un mapa | El encuadre de ESA cámara | Abre ese mapa → Pilot → reencuadra → Eject → Ctrl+S |
| El Set View Target no hace nada y usaste **Blend Time > 0** | Transición "desde" una cámara que ya fue destruida con su mapa | Deja **Blend Time = 0** (Paso 1.3) |
| La cámara se ve borrosa o con desenfoque raro | Colocaste un **Cine Camera Actor** con profundidad de campo activa | Usa **Camera Actor** normal, o ajusta el enfoque de la CineCamera (Details → Focus Settings) |
| Al arrancar nunca se ve la cámara del gestor, ni un instante | No es un error: `L_Corridor` cargó tan rápido que no dio tiempo de notarla | Nada que hacer — es lo deseable |
| Todo funcionaba y ahora "Accessed None" en un Level Blueprint | Borraste o renombraste la cámara de ese mapa y la referencia quedó huérfana | En ese Level Blueprint, borra el nodo viejo y crea la referencia de nuevo |

---

## Lo que aprendiste (y vas a reutilizar)

- **Level Blueprint** → lógica *local* de un mapa, con acceso directo a sus actores colocados. En la Parte 3 cada mapa marcará también *dónde aparece el personaje* con la misma idea.
- **BeginPlay de un nivel streameado se re-ejecuta en cada carga** → el "gancho" natural para todo lo que un escenario deba hacer al entrar en escena.
- **Set View Target with Blend** → el control explícito de "por dónde mira" el jugador; lo volverás a usar para vistas de detalle (acercarte a la cara del personaje, por ejemplo).
- **Pilot / Eject** → encuadrar cámaras como en un set de filmación, sin teclear números.
- Y una decisión de arquitectura: el gestor no supo nada de este cambio — cada mapa es autosuficiente también en su presentación. Agregar escenario sigue siendo: guardar mapa en la carpeta (+ su cámara).

## Siguientes partes de la serie

- **Parte 3 — Personajes.** Un punto de aparición marcado en cada mapa, `BP_CharacterManager` que hace Spawn del personaje elegido al terminar la carga (**On Level Shown**), y su bloque en el panel.
- **Parte 4 — Animaciones.** Lista de animaciones del personaje actual y reproducirlas.
- **Parte 5 — Iluminación.** Presets de luz intercambiables, mismo patrón gestor + lista + dispatcher.

## Para ampliar cuando esto funcione

- **Varias cámaras por escenario:** hecho en la extensión **Parte 2b** (`guia-DevJam_01-presentador-02b-selector-de-camaras.md`): cada mapa registra su lista de cámaras en el gestor y el panel las cicla con blend.
- **Fundido a negro en el switch:** una animación de opacidad en `WBP_Showcase` alrededor del `ChangeScenario` — oculta el parpadeo y se ve profesional.
- **Cine Camera Actor:** cambia alguna cámara por una CineCamera y juega con **Current Focal Length** y **Focus Settings** para desenfoque de fondo tipo retrato — ideal para cuando haya personajes.
- **Órbita manual:** un Spring Arm + cámara en un actor colocado en el mapa, rotándolo con el mouse, para inspeccionar el escenario en 360°.
