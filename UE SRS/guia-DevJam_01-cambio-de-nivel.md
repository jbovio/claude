# Selector de escenario con Level Streaming — Proyecto DevJam_01

**Guía paso a paso, 100 % Blueprints (sin tocar C++ ni Visual Studio).**

| Dato | Valor |
|---|---|
| Proyecto | `DevJam_01` |
| Motor | **Unreal Engine 5.8** (todo funciona igual en 5.7) |
| Tu personaje | Tu propio Blueprint de personaje — aquí lo llamo **`BP_MiPersonaje`**; sustitúyelo por el nombre real del tuyo |
| Técnica | **Level Streaming**: el personaje se queda, solo cambia el escenario a su alrededor |
| Carpeta nueva para este sistema | `Content/LevelSwitcher` |
| Carpeta de mapas | `Content/Maps` |

**Qué vamos a construir:** presionas **Tab** durante el juego y aparece un panel con dos listas desplegables: *Escenario* (todos los disponibles) y *Punto de aparición* (los puntos de ese escenario: "Entrada", "Azotea"…). Pulsas **Ir** → el escenario actual desaparece, se carga el nuevo y tu personaje se teletransporta al punto elegido. **Sin pantalla de carga, sin perder el personaje ni su estado.** Si mañana agregas un escenario o un punto, solo lo escribes en una tabla.

---

## Conceptos básicos (léelo primero, son 5 minutos)

**Nivel / Mapa / Level.** En Unreal son la misma palabra: un asset `.umap`. Normalmente un mapa es "todo": suelo, edificios, luz, cielo. Con Level Streaming vamos a repartir ese "todo" en varios mapas que se apilan.

**Nivel persistente (Persistent Level).** El mapa "contenedor". Es el que abres y el que se juega. Estará casi vacío: solo un punto de inicio para el personaje. Todo lo que vive aquí **nunca se destruye**: por eso el personaje, el controlador y el menú viven aquí.

**Sub-nivel (Streaming Level).** Un mapa normal (con su suelo, sus props, su luz) que se **carga y descarga dentro** del persistente mientras el juego corre, sin cortar nada. Cada uno de tus escenarios/environments va a ser un sub-nivel. Se registran en la ventana **Levels** del persistente.

**Cargar / descargar (Load / Unload Stream Level).** Los nodos que traen y quitan un sub-nivel. Son nodos **latentes** (tienen un relojito en la esquina): tardan un poco y avisan cuando terminan. Regla del motor: **los nodos latentes solo se pueden usar en el Event Graph, no dentro de Funciones.** Lo verás reflejado en cómo organizamos el widget.

**Player Start.** Actor del motor: una cápsula con una flecha que marca posición y dirección. Tiene una casilla **Player Start Tag** (una etiqueta). Vamos a usarlo como *punto de aparición* dentro de cada escenario: cuando el sub-nivel se carga, buscamos el Player Start con la etiqueta elegida y ponemos ahí al personaje.

**Teletransportar.** `Set Actor Location And Rotation` con la casilla *Teleport* marcada: mueve al personaje de golpe a otra posición, ignorando lo que haya en medio.

**Game Mode / Player Controller.** El Game Mode decide qué personaje crear (`BP_MiPersonaje`) y qué controlador usar. El Player Controller representa al jugador: recibe el teclado (ahí va "Tab abre el menú") y es el dueño de la interfaz.

**Widget (UMG).** Una pantalla de interfaz. Pestaña **Designer** para colocar botones y textos; pestaña **Graph** para lo que pasa al hacer clic.

**Data Table + Struct.** Una Data Table es una hoja de cálculo dentro del editor; un Struct define sus columnas. Tendremos una fila por escenario: qué sub-nivel es y qué puntos de aparición tiene.

**Soft Object Reference (referencia "suave").** Referencia a un asset que **no** lo carga en memoria hasta que hace falta. En el selector de tipos de UE 5.8 aparece con el nombre del tipo delante: para mapas se llama **Soft World Reference**. Es obligatoria para apuntar a mapas: una referencia normal cargaría el mapa entero solo por mencionarlo.

### Mapa mental del sistema

```
L_Persistente  (siempre cargado: personaje, PC_Principal, menú)
 ├── L_Escenario_A   ┐ sub-niveles: solo uno cargado a la vez
 ├── L_Escenario_B   ┘ cada uno con su suelo, sus props, su luz y sus Player Start etiquetados
 │
Tab ─► PC_Principal ─► muestra WBP_SelectorNivel
                          │ lee DT_Niveles
                          │ botón "Ir":
                          │   1) Unload Stream Level (escenario actual)
                          │   2) Load Stream Level (escenario nuevo)
                          │   3) buscar Player Start con tag == punto elegido
                          │   4) teletransportar BP_MiPersonaje ahí
```

Piezas nuevas (los prefijos son la convención de Unreal):

| Pieza | Nombre | Tipo |
|---|---|---|
| Mapa contenedor | `L_Persistente` | Level (Empty Level) |
| Escenarios | `L_Escenario_A`, `L_Escenario_B`… | Level (sub-niveles) |
| Columnas de la tabla | `S_InfoNivel` | Structure |
| Tabla de escenarios | `DT_Niveles` | Data Table |
| Reglas (qué personaje, qué controlador) | `GM_Principal` | Blueprint de Game Mode Base |
| Teclado y dueño del menú | `PC_Principal` | Blueprint de Player Controller |
| El panel en pantalla y la lógica de carga | `WBP_SelectorNivel` | Widget Blueprint |

> **Regla de oro:** cada vez que termines de editar un Blueprint, pulsa **Compile** (arriba a la izquierda) y luego **Ctrl+S**. Si Compile marca errores en rojo, léelos antes de seguir: casi siempre es un pin sin conectar.

> **World Partition, NO.** Al crear mapas, usa las plantillas **Basic** o **Empty Level**. Las plantillas **Open World** activan *World Partition*, que es otro sistema de streaming incompatible con la ventana Levels que usamos aquí.

---

## Parte 0 — Los mapas

### Paso 0.1 — Carpetas

1. En el **Content Browser**, clic derecho sobre `Content` → **New Folder** → `LevelSwitcher`.
2. Si no existe, crea también `Content/Maps`.

### Paso 0.2 — Los escenarios (sub-niveles)

Cada escenario es un mapa normal y **autosuficiente**: trae su propio suelo, sus props **y su propia iluminación** (así puedes tener un escenario de día y otro de noche). Si ya tienes tus environments hechos, sirven tal cual.

Si no los tienes:

1. **File → New Level** → **Basic** (viene con suelo, luz direccional, cielo) → **Create**.
2. **Ctrl+S** → guárdalo en `Content/Maps` como `L_Escenario_A`.
3. Repite para `L_Escenario_B`. Para distinguirlos, cambia algo: arrastra cubos desde **Window → Place Actors**, cambia el color del suelo o la intensidad de la **DirectionalLight**.

> Todos los escenarios pueden estar en la misma posición del mundo (alrededor del origen 0,0,0). No se pisan porque nunca hay dos cargados a la vez.

### Paso 0.3 — Colocar los puntos de aparición en cada escenario

En **cada** escenario (ábrelo con doble clic desde el Content Browser):

1. **Window → Place Actors** → pestaña **Basic** → arrastra **Player Start** al viewport. Ponlo **un poco por encima del suelo** (10–20 cm), nunca enterrado.
2. Con el Player Start seleccionado, en **Details** busca **Player Start Tag** (categoría *Object*) y escribe la etiqueta, por ejemplo `Entrada`.
3. Rota la flecha hacia donde quieres que mire el personaje.
4. Repite con 2 o 3 puntos en lugares distintos: `Centro`, `Azotea`, etc. **Usa etiquetas distintas entre todos los escenarios** (no repitas `Entrada` en A y en B; usa `A_Entrada`, `B_Entrada` o nombres propios de cada lugar). La búsqueda es por etiqueta, y si dos coinciden podría elegir la equivocada.
5. **Ctrl+S**.

> **Anota las etiquetas exactas de cada escenario** (mayúsculas incluidas): las escribirás igual en la tabla de la Parte 1. Si un Player Start muestra un letrero rojo **BADsize**, choca con algo: súbelo o muévelo.

> **Sobre tu personaje:** en los escenarios **no** debe haber una copia de `BP_MiPersonaje` colocada a mano. El personaje vive en el nivel persistente y lo crea el Game Mode. Si tienes uno colocado en algún escenario, bórralo.

### Paso 0.4 — El nivel persistente

1. **File → New Level** → **Empty Level** → **Create**. Está vacío y oscuro: es normal.
2. **Ctrl+S** → `Content/Maps/L_Persistente`.
3. **Place Actors → Basic → Player Start**: arrástralo y en Details ponle **Location** `0, 0, 200` (flotando; al arrancar cargaremos el primer escenario y lo teletransportaremos enseguida). Etiqueta: `Inicio`.
4. **Ctrl+S**.

### Paso 0.5 — Registrar los escenarios como sub-niveles

Con `L_Persistente` abierto:

1. **Window → Levels**. Verás una lista con solo `Persistent Level`.
2. Arriba a la izquierda de esa ventana, desplegable **Levels ▾** → **Add Existing…** → elige `L_Escenario_A` → **Open**. Repite con `L_Escenario_B`.
3. Los escenarios aparecen ahora en la lista, debajo del persistente, y **se ven en el viewport** superpuestos (dos suelos, dos cielos). Es normal en el editor: el icono del **ojo** a la izquierda de cada uno lo oculta/muestra *solo en el editor*, úsalo para trabajar cómodo. No afecta al juego.
4. Clic derecho sobre `L_Escenario_A` → **Change Streaming Method** → verifica que esté en **Blueprint** (es lo que permite cargarlo desde nodos; *Always Loaded* lo dejaría fijo). Igual para B.
5. Selecciona `L_Escenario_A` en la lista y pulsa el botón **Level Details** de la barra de la ventana Levels (icono de detalles, junto a **Levels ▾**). Se abre un panel: en la sección **Level Streaming** **desmarca** **Initially Loaded** e **Initially Visible**. Repite para B.

   Sin este paso, al dar Play arrancarían **todos** los escenarios cargados uno encima de otro.

6. **Ctrl+S** (guarda el persistente; la lista de sub-niveles se guarda con él).

> **"Current level" (negrita).** En la ventana Levels, el nivel en negrita es el *actual*: cualquier actor que arrastres al viewport cae en ese nivel. Para no meter cosas por accidente en el escenario equivocado, edita cada escenario abriéndolo directamente desde el Content Browser (Paso 0.3), y usa el persistente solo para jugar.

---

## Parte 1 — La tabla de escenarios (`S_InfoNivel` + `DT_Niveles`)

### Paso 1.1 — El struct (las columnas)

1. En `Content/LevelSwitcher`, clic derecho → **Blueprints → Structure** → `S_InfoNivel` → ábrelo.
2. Verás una variable por defecto `MemberVar_0`. Renómbrala a **`Nivel`** y cambia su tipo: abre el desplegable de tipo, escribe `World`, **pasa el ratón por encima de "World"** (sin hacer clic) y en el submenú de la derecha elige **Soft World Reference** (en versiones anteriores se llama *Soft Object Reference*). El pin se vuelve azul claro.
3. **+ Add Variable** → **`PuntosSpawn`** → tipo **Name**. Pulsa el cuadradito a la izquierda del tipo y elige **Array** (icono de 9 cuadros): ahora es una *lista* de nombres.
4. **Save**.

> **Name vs String vs Text.** `Name` es una etiqueta corta y rápida de comparar (ideal para tags), `String` es texto manipulable, `Text` es texto traducible. El *Player Start Tag* es un `Name`, por eso nuestra lista también. Cuando conectes un String a un Name (o al revés), Unreal inserta solo un nodo de conversión: es solo un cambio de formato.

### Paso 1.2 — La tabla (las filas)

1. En `Content/LevelSwitcher`, clic derecho → **Miscellaneous → Data Table** → *Row Structure* = **`S_InfoNivel`** → **OK** → nómbrala `DT_Niveles` → ábrela.
2. Pulsa **+ Add**: aparece una fila `NewRow`. Con ella seleccionada, escribe en el campo **Row Name** (arriba, junto al botón **Rename**) el nombre **tal como quieres que se lea en el menú**, por ejemplo `Escenario A`, y pulsa **Rename**. (El nombre de la fila es lo que verá el jugador.)
3. Abajo, en **Row Editor**:
   - **Nivel** → desplegable → `L_Escenario_A`.
   - **PuntosSpawn** → pulsa **+** una vez por cada Player Start de ese escenario y escribe **exactamente** su etiqueta.
4. **+ Add** otra fila `Escenario B` con su mapa y sus etiquetas.
5. **Save**.

| Row Name | Nivel | PuntosSpawn |
|---|---|---|
| Escenario A | L_Escenario_A | A_Entrada, A_Centro |
| Escenario B | L_Escenario_B | B_Entrada, B_Azotea, B_Sotano |

> El orden de las filas importa un poco: **la primera fila es el escenario que se carga al arrancar**, y su primer punto es donde aparece el personaje.

---

## Parte 2 — Game Mode y Player Controller (`GM_Principal`, `PC_Principal`)

> Si tu proyecto ya tiene un Game Mode propio (mira **Project Settings → Maps & Modes → Default GameMode**), haz estos ajustes en él en vez de crear uno nuevo.

### Paso 2.1 — `PC_Principal`

1. `Content/LevelSwitcher` → clic derecho → **Blueprint Class** → **Player Controller** → `PC_Principal` → ábrelo.
2. Lo terminaremos en la Parte 4 (necesita que exista el widget). Por ahora solo **Compile**, **Ctrl+S**.

### Paso 2.2 — `GM_Principal`

1. `Content/LevelSwitcher` → clic derecho → **Blueprint Class** → **Game Mode Base** → `GM_Principal` → ábrelo.
2. **Class Defaults** (botón de arriba; el panel Details de la derecha lo muestra) → sección **Classes**:
   - **Default Pawn Class** = `BP_MiPersonaje`.
   - **Player Controller Class** = `PC_Principal`.
3. **Compile**, **Ctrl+S**.

### Paso 2.3 — Registrarlos en el proyecto

**Edit → Project Settings → Maps & Modes**:

- **Default GameMode** = `GM_Principal`. Despliega **Selected GameMode** y confirma que muestra tu personaje y `PC_Principal`.
- **Editor Startup Map** y **Game Default Map** = `L_Persistente`.

Y en `L_Persistente`: **Window → World Settings → Game Mode → GameMode Override = None** (para que use el del proyecto). Ctrl+S.

---

## Parte 3 — El panel y la lógica de carga (`WBP_SelectorNivel`)

### Paso 3.1 — Crear el widget y diseñarlo

1. `Content/LevelSwitcher` → clic derecho → **User Interface → Widget Blueprint** → **User Widget** → `WBP_SelectorNivel` → ábrelo (se abre en **Designer**).
2. Desde el panel **Palette** arrastra a la **Hierarchy** estos elementos, anidados así:

```
[Canvas Panel]                      ← ya viene creado
 └─ Border                (fondo del panel)       nómbralo: Fondo
     └─ Vertical Box
         ├─ Text          "Cambiar de escenario"
         ├─ Text          "Escenario"
         ├─ ComboBox (String)                     nómbralo: Combo_Nivel   ✔ Is Variable
         ├─ Text          "Punto de aparición"
         ├─ ComboBox (String)                     nómbralo: Combo_Spawn   ✔ Is Variable
         └─ Horizontal Box
             ├─ Button                            nómbralo: Btn_Ir        ✔ Is Variable
             │   └─ Text  "Ir"
             └─ Button                            nómbralo: Btn_Cerrar    ✔ Is Variable
                 └─ Text  "Cerrar"
```

   Para renombrar: selecciona el elemento y edita el nombre arriba del panel **Details**; al lado está **Is Variable**: márcala en los dos ComboBox y los dos Button. Los textos se editan en Details → **Content → Text**.

3. Centrar el panel: selecciona **Fondo** → Details → **Slot (Canvas Panel Slot)** → **Anchors** = el punto **central** de la cuadrícula → **Alignment** `0.5, 0.5` → **Position X/Y** `0` → marca **Size To Content**. En **Appearance → Brush Color** pon un color oscuro semitransparente (A = 0.8) y **Padding** = `20`.
4. En cada ComboBox: **Slot (Vertical Box Slot) → Padding** = `5`.
5. **Compile**, **Ctrl+S**.

### Paso 3.2 — Variables del widget

Pestaña **Graph**. En **My Blueprint → Variables → +**, crea:

| Variable | Tipo | Para qué |
|---|---|---|
| `NivelActual` | **World → Soft World Reference** (escribe `World`, pasa el ratón sobre World, elige *Soft World Reference*) | recordar qué escenario está cargado para poder descargarlo |
| `HayEscenarioCargado` | **Boolean** | saber si hay algo que descargar (al arrancar no hay nada) |

### Paso 3.3 — Función `TeleportarA` (mover al personaje al punto elegido)

**My Blueprint → Functions → +** → nómbrala `TeleportarA`. Con la función seleccionada, en Details → **Inputs → +** → nómbralo `Etiqueta`, tipo **Name**.

```
TeleportarA (Etiqueta)
 └─► Get All Actors Of Class  [Actor Class = Player Start]
      └─► For Each Loop with Break  (Array = Out Actors)
            └─ Loop Body ─► Branch
                  Condition: (Array Element ▸ Get Player Start Tag)  ==  Etiqueta
                  True ─► Get Player Pawn [Player Index 0]
                           ▸ Set Actor Location And Rotation
                               [New Location = Array Element ▸ Get Actor Location,
                                New Rotation = Array Element ▸ Get Actor Rotation,
                                Teleport ✔]
                          ─► Get Player Controller [0] ▸ Set Control Rotation
                               [New Rotation = Array Element ▸ Get Actor Rotation]
                          ─► Break   (pin "Break" del propio loop)
```

Detalles:

- **Get Player Start Tag**: arrastra desde **Array Element** y escríbelo.
- **==**: arrastra desde el pin de *Player Start Tag* → escribe `Equal` → **Equal (Name)**. El otro pin va a `Etiqueta` (arrástrala desde el nodo morado de entrada de la función).
- **Set Actor Location And Rotation**: arrastra desde la salida de **Get Player Pawn** y escríbelo. Marca la casilla **Teleport**.
- **Set Control Rotation** hace que la cámara también mire hacia la flecha del Player Start (en personajes en tercera persona la cámara sigue la rotación del controlador, no la del cuerpo).
- **Break**: conecta la salida de *Set Control Rotation* al pin de entrada **Break** del loop; detiene la búsqueda al encontrarlo.

### Paso 3.4 — Funciones `Abrir` y `Cerrar` (las usará el Player Controller)

**Functions → +** → `Abrir`:

```
Abrir
 └─► Set Visibility  [Target = Self, In Visibility = Visible]
      └─► Set Input Mode Game And UI  [Player Controller = Get Owning Player, In Widget To Focus = Self]
           └─► Set Show Mouse Cursor  [Target = Get Owning Player, Show Mouse Cursor = ✔]
```

**Functions → +** → `Cerrar`:

```
Cerrar
 └─► Set Visibility  [Target = Self, In Visibility = Collapsed]
      └─► Set Input Mode Game Only  [Player Controller = Get Owning Player]
           └─► Set Show Mouse Cursor  [Target = Get Owning Player, Show Mouse Cursor = ☐]
```

- **Self**: clic derecho → `Self` → *Get a reference to self*. **Get Owning Player**: clic derecho → escríbelo; devuelve el Player Controller dueño del widget.
- **Set Show Mouse Cursor**: arrastra desde la salida de **Get Owning Player** y escríbelo (es una variable del Player Controller). Si no aparece, desmarca *Context Sensitive* en el buscador.
- **Collapsed** oculta y además no ocupa espacio ni recibe clics.

> **Game And UI** deja que el teclado siga llegando al juego con el menú abierto (así **Tab** también lo cierra). Si prefieres que el personaje se quede quieto mientras eliges, usa **Set Input Mode UI Only** en `Abrir`; entonces solo el botón **Cerrar** lo cierra.

### Paso 3.5 — El evento `CargarEscenario` (el corazón del sistema)

Aquí van los nodos latentes, por eso es un **Custom Event** en el Event Graph y no una función.

1. En el **Event Graph**, clic derecho en un espacio vacío → escribe `Add Custom Event` → nómbralo **`CargarEscenario`**.
2. Con el nodo seleccionado, en Details → **Inputs → +** dos veces:
   - `Nivel` → tipo **World → Soft World Reference**.
   - `Punto` → tipo **Name**.
3. Construye:

```
CargarEscenario (Nivel, Punto)
 └─► Branch  [Condition = HayEscenarioCargado]
      ├─ True  ─► Unload Stream Level (by Object Reference)
      │              [Level = NivelActual, Should Block On Unload ✔]
      │              └─► (cuando termina) ─► ⓐ
      └─ False ─► ⓐ

 ⓐ Load Stream Level (by Object Reference)
      [Level = Nivel, Make Visible After Load ✔, Should Block On Load ✔]
      └─► (cuando termina) ─► Set NivelActual [= Nivel]
                              └─► Set HayEscenarioCargado [= ✔]
                                   └─► TeleportarA [Etiqueta = Punto]
                                        └─► Cerrar
```

Detalles:

- **Unload / Load Stream Level**: clic derecho → escríbelos y elige la variante **(by Object Reference)**, no *by Name*. Su pin **Level** acepta directamente nuestras referencias suaves a World.
- Los dos nodos tienen un relojito: son latentes. Su **único pin de salida de ejecución se dispara cuando terminan** de cargar/descargar, no antes. Por eso lo que va después (teletransportar) ya encuentra los Player Start del escenario nuevo.
- **Dos cables a un mismo pin (ⓐ):** tanto la salida del *Unload* como la rama *False* del Branch entran al mismo pin de ejecución del *Load*. Está permitido.
- **Should Block On Load** hace que la carga sea inmediata (escenarios pequeños: no notarás nada). Si algún día un escenario es enorme, desmárcalo y acepta que tarde unos frames.
- `Set NivelActual`, `Set HayEscenarioCargado`: arrastra las variables desde My Blueprint → **Set**.
- `TeleportarA` y `Cerrar`: arrástralas desde **Functions** al grafo.

### Paso 3.6 — Llenar la lista de escenarios y cargar el primero (al crearse el widget)

El nodo **Event Construct** ya está en el Event Graph (se ejecuta cuando el widget aparece, una sola vez, porque el widget nunca se destruye).

```
Event Construct
 └─► Combo_Nivel ▸ Clear Options
      └─► Get Data Table Row Names   [Table = DT_Niveles]
           └─► For Each Loop  (Array = Out Row Names)
                 ├─ Loop Body ─► Combo_Nivel ▸ Add Option  [Option = Array Element]
                 └─ Completed ─► Combo_Nivel ▸ Set Selected Index  [Index = 0]
                                  └─► Get Data Table Row  [DT_Niveles, Row Name = Combo_Nivel ▸ Get Selected Option]
                                        └─ Row Found ─► Break S_InfoNivel (Out Row)
                                                         └─► CargarEscenario  [Nivel = Nivel,  Punto = PuntosSpawn ▸ Get (index 0)]
```

Cómo obtener cada nodo:

- **Combo_Nivel**: arrástrala desde **Variables** → **Get**; desde su pin azul arrastra y escribe `Clear Options`, `Add Option`, `Set Selected Index`, `Get Selected Option`.
- **Get Data Table Row Names**: clic derecho → escríbelo; en el pin **Table** elige `DT_Niveles`.
- **For Each Loop**: arrastra desde **Out Row Names** y escríbelo.
- **Add Option** pide String y `Array Element` es Name: conecta igual; Unreal mete solo **To String (Name)**.
- **Get Data Table Row**: elige `DT_Niveles` en **Data Table**; su pin **Row Name** (Name) se conecta a **Get Selected Option** (String) con conversión automática.
- **Break S_InfoNivel**: arrastra desde **Out Row** y escríbelo. Te da `Nivel` y `PuntosSpawn`.
- **Get (index 0)**: arrastra desde `PuntosSpawn` → escribe `Get` → **Get (a copy)**; deja el índice en `0`. Es el primer punto de la lista.
- **CargarEscenario**: clic derecho → escribe `CargarEscenario` (aparece como *Call* de tu Custom Event).

### Paso 3.7 — Al cambiar el escenario elegido, llenar sus puntos

1. **Designer** → selecciona **Combo_Nivel** → Details → **Events** → **+** de **On Selection Changed**. Vuelves al Graph con un nodo con pines **Selected Item** y **Selection Type**.
2. Construye:

```
On Selection Changed (Combo_Nivel)
 └─► Combo_Spawn ▸ Clear Options
      └─► Get Data Table Row   [DT_Niveles, Row Name = Selected Item]
           └─ Row Found ─► Break S_InfoNivel (Out Row)
                            └─► For Each Loop  (Array = PuntosSpawn)
                                  ├─ Loop Body ─► Combo_Spawn ▸ Add Option  [Option = Array Element]
                                  └─ Completed ─► Combo_Spawn ▸ Set Selected Index [Index = 0]
```

### Paso 3.8 — Los botones

1. **Designer** → **Btn_Cerrar** → Details → Events → **+** de **On Clicked**:

```
On Clicked (Btn_Cerrar) ─► Cerrar
```

2. **Designer** → **Btn_Ir** → **+** de **On Clicked**:

```
On Clicked (Btn_Ir)
 └─► Get Data Table Row  [DT_Niveles, Row Name = Combo_Nivel ▸ Get Selected Option]
      └─ Row Found ─► Break S_InfoNivel (Out Row)
                       └─► CargarEscenario  [Nivel = Nivel,
                                             Punto = Combo_Spawn ▸ Get Selected Option → (To Name)]
```

3. **Compile**, **Ctrl+S**. Si hay error, casi seguro es un *Load/Unload* de la variante equivocada (*by Name*) o un pin `Level` sin conectar.

---

## Parte 4 — Terminar `PC_Principal` (Tab abre y cierra el menú)

Abre `PC_Principal`:

1. Variable nueva: **`Menu`** → tipo: escribe `WBP_SelectorNivel` → **Object Reference**.
2. **Event Graph**:

```
Event BeginPlay
 └─► Create Widget  [Class = WBP_SelectorNivel, Owning Player = Self]
      └─► Set Menu  [= Return Value]
           └─► Add to Viewport  [Target = Menu]
```

   (No hace falta cerrarlo: el propio `CargarEscenario` del arranque termina en `Cerrar`.)

```
Tab   (clic derecho → escribe "Tab" → Input ▸ Keyboard Events ▸ Tab)
 └─ Pressed ─► Branch
       Condition: Menu ▸ Is Visible
       True  ─► Menu ▸ Cerrar
       False ─► Menu ▸ Abrir
```

   - **Is Visible**: arrastra desde `Menu` y escríbelo.

3. **Compile**, **Ctrl+S**.

---

## Parte 5 — Probar

1. Abre `L_Persistente` y pulsa **Play** (Alt+P). Debería cargarse solo `Escenario A` y tu personaje aparecer en su primer punto (`A_Entrada`), mirando hacia la flecha.
2. **Tab**: aparece el panel con el cursor. La primera lista muestra `Escenario A` y `Escenario B`; la segunda, los puntos del escenario seleccionado.
3. Elige `Escenario B` → `B_Azotea` → **Ir**. El escenario A desaparece, aparece el B y tu personaje está en la azotea. Sin corte, sin pantalla negra, con la misma cámara y el mismo estado.
4. **Tab** → `Escenario A` → `A_Centro` → **Ir**. Si vuelve, terminaste.

> **Truco para depurar:** con el juego corriendo, en la barra del Blueprint `WBP_SelectorNivel` hay un desplegable **Debug Filter**; elige la instancia en juego y verás `NivelActual` y `HayEscenarioCargado` en tiempo real, y los nodos iluminándose al ejecutarse.

---

## Si algo falla

| Síntoma | Causa más probable | Solución |
|---|---|---|
| Al pulsar **Ir** no pasa nada (y en Output Log dice *"Failed to find streaming level"*) | El escenario no está registrado como sub-nivel del persistente | Paso 0.5: **Window → Levels → Add Existing** |
| Al dar Play se ven todos los escenarios superpuestos | *Initially Loaded / Initially Visible* siguen marcados | Paso 0.5, punto 5 |
| El escenario se carga pero el personaje no se mueve al punto | La etiqueta de la tabla no coincide con el **Player Start Tag** | Compara letra por letra; un espacio al final también cuenta |
| Aparece en el punto de **otro** escenario | Dos Player Start comparten etiqueta | Etiquetas únicas en todo el proyecto (Paso 0.3) |
| El personaje cae al vacío al arrancar y no se recupera | `CargarEscenario` del Construct no está conectado, o la primera fila de la tabla no tiene puntos | Paso 3.6; revisa `DT_Niveles` |
| Doble luz / cielo raro en el juego | Dos escenarios cargados a la vez | *Initially Loaded* (Paso 0.5) o `HayEscenarioCargado` nunca se pone en ✔ (Paso 3.5) |
| Doble luz / cielo raro **solo en el editor** | Normal: en el editor se ven todos los sub-niveles | Ocúltalos con el **ojo** en la ventana Levels |
| Error *"latent actions are not allowed in functions"* | Metiste Load/Unload dentro de una función | Deben estar en el Event Graph (Custom Event, Paso 3.5) |
| Tab no hace nada | El controlador que corre no es `PC_Principal` | `GM_Principal → Player Controller Class` y **Project Settings → Default GameMode** |
| El menú aparece pero no hay cursor / no puedo hacer clic | Falta *Set Show Mouse Cursor* o *Set Input Mode* en `Abrir` | Paso 3.4 |
| Las listas están vacías | *Event Construct* sin conectar, o tabla sin filas | Paso 3.6 |
| La segunda lista no se llena al abrir | Falta *Set Selected Index 0* al final del Construct | Paso 3.6, pin *Completed* |
| No aparece la ventana Levels o está deshabilitada | El persistente es un mapa **Open World** (World Partition) | Crea el persistente con **Empty Level** (Paso 0.4) |
| Letrero **BADsize** en un Player Start | Su cápsula choca con el suelo o un objeto | Súbelo unos centímetros |
| Al empaquetar (build) un escenario no carga | No está en la lista de mapas | **Project Settings → Packaging → List of maps to include in a packaged build** → agrega el persistente y todos los escenarios |

---

## Para ampliar después

- **Agregar un escenario nuevo:** crea el mapa con sus Player Start etiquetados, **Add Existing** en la ventana Levels del persistente (y desmarca *Initially Loaded/Visible*), añade una fila a `DT_Niveles`. Nada más.
- **Solo teletransportar si ya estoy en ese escenario:** en `CargarEscenario`, antes del Branch, compara `Nivel` con `NivelActual` (nodo **Equal (Soft Object Reference)**): si son iguales, ve directo a `TeleportarA`. Evita descargar y volver a cargar lo mismo.
- **Iluminación compartida:** si prefieres una sola luz/cielo para todos los escenarios, pon **DirectionalLight, SkyLight, SkyAtmosphere y ExponentialHeightFog** en `L_Persistente` y bórralos de cada escenario. Los escenarios quedan solo con geometría y props.
- **Mostrar el menú siempre (modo herramienta):** quita el `Cerrar` final de `CargarEscenario` y añade `Menu ▸ Abrir` al final del BeginPlay de `PC_Principal`.
- **Transición suave:** un fundido a negro (widget con animación de opacidad) antes del *Unload* y otro al terminar el *Load*. Como el widget nunca se destruye, es fácil de encajar.
- **Botones grandes en vez de desplegables:** el Construct puede crear un botón por fila (widgets hijos + *Event Dispatchers*). Es el siguiente nivel de UMG; pídelo cuando esto funcione.
