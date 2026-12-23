# Presentador de personajes — Parte 2b: Varias cámaras por escenario, seleccionables desde el panel

**Serie "Presentador de personajes" — Guía paso a paso, 100 % Blueprints. Extensión directa de la Parte 2.**

| Dato | Valor |
|---|---|
| Proyecto | `DevJam_01` |
| Motor | **Unreal Engine 5.8** |
| Serie | Parte **2b** → extiende la Parte 2 (cámara por escenario). Después: 3) personajes · 4) animaciones · 5) iluminación |
| Requisito | Partes 1 y 2 funcionando: el switch carga mapas y cada mapa aplica su `ShowcaseCam` |
| Qué se toca | Los **mapas** (más cámaras + su Level Blueprint), `BP_ScenarioManager` (nuevas variables/funciones/dispatcher), `WBP_Showcase` (bloque de cámaras) y `PC_Showcase` (teclas ↑ ↓) |
| Idiomas | Prosa en español; nombres de assets, variables y nodos en inglés |

**Qué vamos a construir:** cada mapa tendrá **las cámaras que quiera** — `L_Corridor` puede tener 2 y `L_Scifi_Mechanic` 4 — y el panel mostrará un bloque nuevo: `Cam 2 / 4` con botones **◀ ▶** (y flechas **↑ ↓** del teclado). Al cambiar de cámara *dentro* del mismo escenario, la vista **vuela suavemente** de un encuadre a otro (blend), porque ambas cámaras existen a la vez. Al cambiar de escenario, el nuevo mapa entrega su propia lista y el contador se ajusta solo.

**La idea (y por qué es bonita):** en la Parte 2, el Level Blueprint de cada mapa decía "usa esta cámara". Ahora dirá algo mejor: **"gestor, aquí están MIS cámaras"** — le entrega la lista completa. El gestor las guarda y desde ahí todo es el patrón que ya construiste dos veces: array + índice + módulo para ciclar, una función `ChangeCamera`, y un dispatcher para avisar al panel. El mapa sigue siendo autosuficiente (él decide cuántas cámaras y dónde), y el gestor sigue siendo el único que habla con la UI.

---

## Conceptos básicos (léelo primero)

**Pasar un array como parámetro.** Hasta ahora tus funciones recibían un Integer. Un input de función puede ser también **una lista completa** (array de Camera Actor): el Level Blueprint arma la lista y se la pasa entera a `RegisterCameras` en una sola llamada.

**Make Array.** Nodo que fabrica una lista "a mano" a partir de pines sueltos: le conectas tus 2–3 referencias de cámara y sale un array. Tiene un botón **Add pin ⊕** para agregar entradas.

**Push, no pull.** El gestor *podría* buscar las cámaras del mapa (pull), pero tendría que adivinar *cuándo* — el mapa carga asíncrono. En cambio, el Level Blueprint ya corre exactamente cuando el mapa está listo (lo aprendiste en la Parte 2), así que es el mapa quien **empuja** su lista al gestor en el momento perfecto. Timing resuelto gratis.

**Blend entre cámaras vivas.** En la Parte 2 dejamos `Blend Time = 0` porque la cámara anterior moría con su mapa. Entre cámaras **del mismo mapa** ambas existen, y `Set View Target with Blend` con `Blend Time = 0.5` interpola posición y rotación: la vista literalmente viaja de un encuadre al otro. Es el toque más cinematográfico del presentador hasta ahora.

**El guardia `Is Valid`.** Si cambias de escenario y el nuevo mapa olvidara registrar cámaras, el gestor se quedaría con referencias a cámaras **destruidas** (murieron con el mapa anterior). Un `Is Valid?` antes de usar cada cámara evita el error "Accessed None" — el mismo guardia que ya usas con `CurrentInstance`.

### Mapa mental del sistema

```
L_Corridor (al cargarse)                      BP_ScenarioManager
 Level Blueprint ▸ BeginPlay                    · Cameras : [CamA, CamB, …]   ← lo que entregó el mapa actual
   └─► Make Array (Cam1, Cam2)                  · CurrentCameraIndex
        └─► ScenarioManager ▸ RegisterCameras   · RegisterCameras(InCameras): guarda → ChangeCamera(0)
                                                · ChangeCamera(Index): Set View Target (blend 0.5)
                                                       └─► avisa OnCameraChanged(Index, Total)
                                                · NextCamera / PreviousCamera (módulo)
                                                          ▲                    │
                                     Btn_PrevCam/Btn_NextCam, teclas ↑ ↓      ▼
                                                WBP_Showcase ▸ "Cam 1 / 2" (Txt_CameraCounter)
```

Piezas que cambian:

| Pieza | Qué se le agrega |
|---|---|
| Cada mapa de `SwitchMaps` | 1+ cámaras extra y, en su Level Blueprint, `Make Array → RegisterCameras` (reemplaza al *Set View Target* de la Parte 2) |
| `BP_ScenarioManager` | Vars `Cameras`, `CurrentCameraIndex` · dispatcher `OnCameraChanged(Index, Total)` · funciones `RegisterCameras`, `ChangeCamera`, `NextCamera`, `PreviousCamera` |
| `WBP_Showcase` | Bloque "CAMERA": `Txt_CameraCounter`, `Btn_PrevCam`, `Btn_NextCam` + bind al nuevo dispatcher |
| `PC_Showcase` | Teclas **Up** / **Down** |

> **Regla de oro de siempre:** Compile + Ctrl+S en cada Blueprint al terminar. Y el orden importa: primero el gestor (Parte 1 de esta guía), porque los Level Blueprints y el widget llaman a sus funciones nuevas.

---

## Parte 1 — Lo nuevo en `BP_ScenarioManager`

### Paso 1.1 — Variables

En **My Blueprint → Variables → +**:

| Variable | Tipo | Para qué |
|---|---|---|
| `Cameras` | **Camera Actor → Object Reference** → pulsa el icono junto al tipo → **Array** | las cámaras del escenario actual |
| `CurrentCameraIndex` | **Integer**, Default `0` | en cuál estamos |

### Paso 1.2 — Dispatcher `OnCameraChanged`

**Event Dispatchers → +** → `OnCameraChanged`. En Details → **Inputs → +** dos veces: `Index` (**Integer**) y `Total` (**Integer**). *(Cuidado con la lección aprendida: dispatcher en su sección, no en Functions.)*

### Paso 1.3 — Función `ChangeCamera`

**Functions → +** → `ChangeCamera`. Inputs: `Index` (**Integer**) y `BlendTime` (**Float**).

```
ChangeCamera (Index, BlendTime)
 └─► Branch  [Condition = Cameras ▸ Is Valid Index (Index)]
      └─ True ─► Is Valid?  [Input Object = Cameras ▸ Get (a copy) [Index]]
                   └─ Is Valid ─► Set View Target with Blend
                                    [Target = Get Player Controller (0),
                                     New View Target = Cameras ▸ Get (a copy) [Index],
                                     Blend Time = BlendTime]
                                    └─► Set CurrentCameraIndex  [= Index]
                                         └─► Call OnCameraChanged  [Index = Index,  Total = Cameras ▸ Length]
```

- **Get (a copy)**: arrastra desde `Cameras` (Get); su pin **Index** ← el `Index` del nodo morado de entrada. Su salida alimenta tanto al **Input Object** del *Is Valid?* como al **New View Target** (dos cables del mismo pin).
- **Is Valid?**: el de icono **?** — es el guardia contra cámaras destruidas de un mapa anterior.
- **Set View Target with Blend**: arrastra desde el Return Value de **Get Player Controller** y escríbelo. Su **Blend Time** viene del input `BlendTime` (pin del nodo morado): así quien llama decide — `0` para el corte seco al cargar un escenario, `0.5` para el paseo suave entre cámaras. Sin este parámetro, al cargar un nivel se vería a la cámara *viajar* desde su posición anterior hasta el primer encuadre.
- Cierre igual que siempre: Set del índice y **Call** del dispatcher con `Total = Length`.

### Paso 1.4 — Función `RegisterCameras`

**Functions → +** → `RegisterCameras`. Input: `InCameras` → tipo **Camera Actor → Object Reference** → conviértelo en **Array** con el icono junto al tipo.

```
RegisterCameras (InCameras)
 └─► Set Cameras  [= InCameras]
      └─► Branch  [Condition = Cameras ▸ Length > 0]
            ├─ True  ─► ChangeCamera  [Index = 0,  Blend Time = 0.0]
            └─ False ─► Call OnCameraChanged  [Index = -1,  Total = 0]
```

- **Blend Time = 0.0** aquí a propósito: este es el momento "el nivel acaba de cargar" — la vista debe *aparecer* ya plantada en la primera cámara, no viajar hasta ella.

- **> (Greater)**: arrastra desde `Length` → escribe `>` → compara contra `0`.
- Rama **True**: hay cámaras → aplica la primera, y el `ChangeCamera` ya avisa al panel por dentro.
- Rama **False**: el mapa no registró cámaras → avisamos "0 cámaras" (el `-1` hará que el contador diga `Cam 0 / 0`, verás por qué en el widget) y la vista se queda en el respaldo (`ShowcaseCamera`).

### Paso 1.5 — `NextCamera` y `PreviousCamera`

El mismo truco del módulo, por tercera vez — ya te lo sabes:

```
NextCamera      └─► ChangeCamera [Index = ( CurrentCameraIndex + 1 ) % ( Cameras ▸ Length ),  Blend Time = 0.5]
PreviousCamera  └─► ChangeCamera [Index = ( CurrentCameraIndex − 1 + Cameras ▸ Length ) % ( Cameras ▸ Length ),  Blend Time = 0.5]
```

**Compile**, **Ctrl+S**.

---

## Parte 2 — Los mapas: más cámaras y la entrega de la lista

Haz esto en **cada** mapa de `SwitchMaps` (recuerda: las copias de esa carpeta):

### Paso 2.1 — Colocar cámaras extra

1. Abre `L_Corridor`. Ya tienes `ShowcaseCam`; agrega 1 o 2 más: **Place Actors → Camera Actor**, nómbralas `ShowcaseCam2`, `ShowcaseCam3`…
2. Encuadra cada una con **Pilot → Eject** (Parte 2, Paso 1.2): una general, un detalle, un contrapicado — encuadres que cuenten algo distinto del mismo escenario.

### Paso 2.2 — Reemplazar la lógica del Level Blueprint

1. Abre el **Level Blueprint** del mapa (barra de herramientas → **Blueprints → Open Level Blueprint**).
2. **Borra** la cadena de la Parte 2 (`Get Player Controller → Set View Target with Blend`) — el gestor hace ahora ese trabajo. Conserva el `Event BeginPlay`.
3. En el **Outliner**, selecciona **todas** las cámaras del mapa (clic + Ctrl-clic). En el grafo, clic derecho → **Create References to selected actors** → aparece un nodo de referencia por cámara.
4. Construye:

```
Event BeginPlay
 └─► Get Actor Of Class  [Actor Class = BP_ScenarioManager]
      └─► Register Cameras  [Target = Return Value,
                             In Cameras = Make Array (ShowcaseCam, ShowcaseCam2, …)]
```

- **Get Actor Of Class**: el gestor vive en `L_Showcase` (el mundo persistente), así que el mapa streameado lo encuentra sin problema.
- **Make Array**: arrastra **hacia atrás** desde el pin **In Cameras** del *Register Cameras* y escribe `Make Array` — así nace ya con el tipo correcto. Conecta cada referencia de cámara a un pin; **Add pin ⊕** para agregar más. **El orden de los pines es el orden en el panel**: la del pin [0] es la vista inicial del escenario.
- **Register Cameras**: arrastra desde el Return Value del *Get Actor Of Class* y escríbelo.

5. **Compile** → cierra → **Ctrl+S** en el mapa.
6. Repite todo en `L_Scifi_Mechanic` con **sus** cámaras (pueden ser más o menos — cada mapa decide).

> Checklist actualizado para escenarios futuros: guardar el mapa en `SwitchMaps` + colocar sus cámaras + `Make Array → RegisterCameras` en su Level Blueprint.

---

## Parte 3 — El bloque de cámaras en `WBP_Showcase`

### Paso 3.1 — Diseño

En **Designer**, dentro del **Vertical Box** del panel, debajo del Horizontal Box de ◀ ▶ de escenarios, agrega:

```
├─ Text            "CAMERA"              (etiqueta fija, tamaño 12)
├─ Text            "Cam 0 / 0"           nómbralo: Txt_CameraCounter  ✔ Is Variable  (tamaño 14)
└─ Horizontal Box
    ├─ Button                            nómbralo: Btn_PrevCam        ✔ Is Variable
    │   └─ Text    "◀"
    └─ Button                            nómbralo: Btn_NextCam        ✔ Is Variable
        └─ Text    "▶"
```

Mismos ajustes de siempre: *Horizontal Alignment = Center*, *Padding 8* en los botones. **Compile**.

### Paso 3.2 — Función `UpdateCameraPanel`

**Functions → +** → `UpdateCameraPanel`. Inputs: `Index` (**Integer**) y `Total` (**Integer**).

```
UpdateCameraPanel (Index, Total)
 └─► Txt_CameraCounter ▸ Set Text (Text)
        [In Text = Format Text  "Cam {Current} / {Total}"
                   Current = Index + 1
                   Total   = Total]
```

Aquí está el porqué del `-1` de la Parte 1: cuando no hay cámaras, llega `Index = -1` → `-1 + 1 = 0` → el panel dice `Cam 0 / 0`, honesto y sin nodos extra.

### Paso 3.3 — Suscripción y botones

1. **Event Graph**: arrastra `ScenarioManager` (Get) → desde su pin escribe **`Assign OnCameraChanged`** → renombra el evento nuevo a **`HandleCameraChanged`** y conéctalo:

```
HandleCameraChanged (Index, Total)
 └─► UpdateCameraPanel  [Index = Index,  Total = Total]
```

2. El **Bind Event to OnCameraChanged** insértalo en la cadena del Construct, justo después del *Bind Event to OnScenarioChanged* (y antes del `Clear Children`). La razón es la de siempre: suscribirse **antes** de que el primer mapa cargue y registre sus cámaras — si el bind fuera después, el primer aviso se perdería y el contador arrancaría vacío.
3. **Designer** → `Btn_PrevCam` → **Events → On Clicked +**; igual `Btn_NextCam`:

```
On Clicked (Btn_PrevCam) ─► ScenarioManager ▸ PreviousCamera
On Clicked (Btn_NextCam) ─► ScenarioManager ▸ NextCamera
```

**Compile**, **Ctrl+S**.

---

## Parte 4 — Teclas ↑ ↓ en `PC_Showcase`

En el Event Graph de `PC_Showcase`, junto a Right/Left:

```
Up   (teclado) ─ Pressed ─► ScenarioManager ▸ NextCamera
Down (teclado) ─ Pressed ─► ScenarioManager ▸ PreviousCamera
```

(Clic derecho → `Up` → **Input ▸ Keyboard Events ▸ Up**; igual `Down`. Los calls, arrastrando desde el Get de `ScenarioManager`.) **Compile**, **Ctrl+S**.

---

## Parte 5 — Probar

1. Play en `L_Showcase`. Carga `L_Corridor` → el panel dice **Cam 1 / 2** (o las que hayas puesto) y la vista es la cámara [0] de su Make Array.
2. **▶** del bloque CAMERA (o tecla ↑): la vista **vuela** medio segundo hasta el segundo encuadre. Cicla: de la última vuelve a la primera.
3. Cambia de escenario a `L_Scifi_Mechanic`: el contador se ajusta a **sus** cámaras (`Cam 1 / 4`, por ejemplo) y arranca en su primera.
4. Vuelve a `L_Corridor`: su Level Blueprint corre de nuevo, re-registra, y todo empieza en su Cam 1.
5. Flechas ← → cambian escenario; ↑ ↓ cambian cámara. Dos selectores, un mismo patrón.

> **Depurar:** Debug Filter sobre `BP_ScenarioManager` en Play → observa `Cameras` (cuántas entrega cada mapa) y `CurrentCameraIndex` moviéndose al pulsar.

---

## Si algo falla

| Síntoma | Causa más probable | Solución |
|---|---|---|
| El contador dice `Cam 0 / 0` en un mapa | Su Level Blueprint no llamó `RegisterCameras`: falta la cadena, el mapa no se guardó, o editaste el original y no la copia de `SwitchMaps` | Paso 2.2 |
| El contador arranca vacío pero funciona al pulsar ▶ | El *Bind Event to OnCameraChanged* está fuera de la cadena del Construct o después del `ChangeScenario [0]` | Paso 3.3, punto 2 |
| Los botones de cámara no hacen nada en el segundo mapa, en el primero sí | Al segundo mapa le falta su `RegisterCameras` y el gestor conserva cámaras destruidas (el guardia *Is Valid* las ignora en silencio) | Paso 2.2 en ese mapa |
| "Accessed None" al cambiar de cámara | Falta el **Is Valid?** dentro de `ChangeCamera` | Paso 1.3 |
| La vista salta en seco entre cámaras del mismo escenario | El `Blend Time` de las llamadas en `NextCamera`/`PreviousCamera` quedó en `0` | Paso 1.5: `0.5` en esos calls |
| Al cargar un escenario **se ve a la cámara viajar** desde su posición anterior hasta el primer encuadre | El `ChangeCamera` de `RegisterCameras` está usando blend | Paso 1.4: `Blend Time = 0.0` en ese call |
| Al cambiar de **escenario** el primer encuadre llega sin blend o con un brinco | Normal: la cámara de origen murió con el mapa anterior; el blend necesita dos cámaras vivas | Cosmético; se disimulará con el fundido a negro de más adelante |
| El orden de las cámaras no es el que quiero | El orden lo dictan los pines del **Make Array** | Reordena los cables (o desconecta y reconecta en el orden deseado) |
| Una cámara del ciclo se ve borrosa | Es una **Cine Camera Actor** con enfoque activo | Camera Actor normal, o ajusta Focus Settings |
| `Register Cameras` no aparece al buscar en el Level Blueprint | El gestor no compiló tras crear la función, o arrastraste desde un pin que no es el Return Value del *Get Actor Of Class* | Compile en `BP_ScenarioManager` y reintenta |
| Todo funciona pero la vista inicial del arranque es rara un instante | La `ShowcaseCamera` del gestor cubre los frames antes del primer registro | Normal; reencuadra esa cámara de respaldo si te molesta |

---

## Lo que aprendiste (y vas a reutilizar)

- **Arrays como parámetros de función + Make Array** → pasar colecciones entre Blueprints; en la Parte 3 el panel de personajes usará listas igual.
- **Push desde el Level Blueprint** → el mapa entrega sus cosas al gestor cuando está listo; el mismo canal servirá para que cada mapa entregue su *punto de aparición del personaje*.
- **Blend entre view targets vivos** → transiciones de cámara cinematográficas con un solo número.
- **El guardia Is Valid en datos que pueden morir** → regla general con actores streameados: valida antes de usar.
- Y la confirmación del patrón: tercer selector cíclico (escenarios, cámaras…) con exactamente la misma receta — array + índice + módulo + dispatcher. El de animaciones será el cuarto.

## Para ampliar cuando esto funcione

- **Nombres de cámara en el panel** ("General", "Detalle", "Cenital"): en vez de array de cámaras, un array de un struct `S_CameraInfo {Label: Text, Camera: Camera Actor Ref}` — mismo upgrade que ya viviste al pasar de nombres sueltos a `S_Scenario`.
- **Botones por cámara** en un Scroll Box, como la lista de escenarios — tienes todas las piezas (`WBP_ScenarioItem` es casi reutilizable tal cual).
- **Auto-tour:** un `Timer` (nodo **Set Timer by Event**, cada 4 s → `NextCamera`) que recorre los encuadres solo, modo vitrina.
- **Tecla rápida de reencuadre:** número 1–9 en el PC → `ChangeCamera [Index = tecla − 1]`.
