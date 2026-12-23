# Presentador de personajes — Parte 1: Selector de escenarios desde la carpeta `SwitchMaps`

**Serie "Presentador de personajes" — Guía paso a paso, 100 % Blueprints.**

| Dato | Valor |
|---|---|
| Proyecto | `DevJam_01` |
| Motor | **Unreal Engine 5.8** |
| Serie | **Parte 1 de 5** → 1) escenarios · 2) cámara por escenario · 3) personajes · 4) animaciones · 5) iluminación |
| Técnica | Los escenarios son **mapas** en `Content/Maps/SwitchMaps`; el sistema **lee la carpeta solo** (Asset Registry), muestra la lista en un panel y carga el elegido con **Load Level Instance** |
| Tus escenarios | `L_Corridor` y `L_Scifi_Mechanic` |
| Carpeta de escenarios | `Content/Maps/SwitchMaps` ← aquí "vive" el contenido |
| Carpeta del sistema | `Content/Showcase` |
| Mapa del presentador | `Content/Maps/L_Showcase` |
| Idiomas | Prosa en español; **nombres de assets, variables, funciones y nodos en inglés** |
| Toca algo de lo anterior | **No.** El sistema de Level Streaming (`LevelSwitcher`) queda intacto; este mapa usa su propio Game Mode |

**Qué vamos a construir:** abres `L_Showcase`, das Play y una cámara fija te muestra el primer escenario. A la derecha hay un panel con **un botón por cada mapa que exista en `SwitchMaps`** (la lista se arma sola: no la escribes tú), el nombre del escenario actual, un contador `1 / 2` y botones **◀ ▶** (también flechas ← → del teclado). Pulsas un botón de la lista → el escenario actual se descarga y se carga el elegido. **Agregar un escenario nuevo = guardar un mapa en la carpeta. Nada más.** Ni tablas, ni listas a mano, ni registrar sub-niveles.

**En qué se diferencia de la guía de Level Streaming que ya hiciste:** allá cada escenario había que *registrarlo a mano* como sub-nivel en la ventana Levels y escribirlo en una Data Table. Aquí no hay registro ni tabla: un nodo (**Get Assets by Path**) pregunta al motor "¿qué mapas hay en esta carpeta?" y otro (**Load Level Instance**) puede cargar **cualquier mapa** del proyecto en marcha, sin prepararlo antes. Es el patrón "data-driven" llevado un paso más lejos: el dato es la propia carpeta.

---

## Conceptos básicos (léelo primero)

**Ruta `/Game`.** Dentro del motor, la carpeta `Content` de tu proyecto se llama `/Game`. Así que `Content/Maps/SwitchMaps` es, para los nodos, **`/Game/Maps/SwitchMaps`**. Lo verás al configurar la búsqueda.

**Asset Registry (el "índice de la biblioteca").** El motor mantiene un catálogo de todos los assets del proyecto: nombre, ruta y tipo de cada uno, sin cargarlos. Con el nodo **Get Asset Registry** obtienes el catálogo y con **Get Assets by Path** le preguntas "¿qué hay en esta carpeta?". Devuelve una lista de **AssetData**.

**AssetData.** La "ficha" de un asset dentro del catálogo: su **Asset Name** (nombre del archivo, p. ej. `L_Corridor`), su **Package Name** (ruta completa, `/Game/Maps/SwitchMaps/L_Corridor`) y su **Asset Class Path** (de qué tipo es; los mapas son de clase **World**). Con **Break AssetData** la desempaquetas. Filtraremos por clase para quedarnos solo con mapas, por si algún día cae otra cosa en la carpeta.

**Load Level Instance.** Nodo que carga **cualquier mapa** dentro del mundo actual, en tiempo de juego, como una "instancia": no hace falta registrarlo como sub-nivel (a diferencia de *Load Stream Level*, que solo carga lo que esté en la ventana Levels). Devuelve un objeto **Level Streaming Dynamic**: el "recibo" de esa carga. Guardando el recibo puedes descargar el mapa después con **Set Should Be Loaded** (desmarcado). Detalle importante: **no es un nodo latente** (no tiene relojito): dispara la carga y sigue; el mapa termina de aparecer unos frames después. Por eso, al contrario que en la guía anterior, aquí sí podemos meter la carga dentro de una **Función**.

**Array (lista) e índice.** Una variable puede ser una lista. Cada elemento tiene posición (*índice*) **que empieza en 0**. `Length` = cuántos hay. "Siguiente" es índice + 1.

**Módulo (`%`).** El resto de una división: `4 % 3 = 1`. Sirve para "dar la vuelta": con 3 escenarios (índices 0, 1, 2), `(2 + 1) % 3 = 0` → del último vuelves al primero, sin ifs.

**Struct.** Un paquete de variables con nombre. `S_Scenario` tendrá `DisplayName` (lo que se lee en el panel) y `MapPath` (lo que se le pasa al Load). **Break** desempaqueta, **Make** empaqueta.

**Event Dispatcher (el "avisador").** Un Blueprint puede *anunciar* que algo pasó ("cambié de escenario") sin saber quién escucha; otros se *suscriben* con **Bind Event** y reaccionan. Lo usaremos dos veces: el gestor avisa al panel, y cada botón de la lista avisa al panel que lo pulsaron. Es la forma correcta de comunicar Blueprints sin cablearlos entre sí.

**Widgets dinámicos.** Hasta ahora tus widgets se diseñaban completos en el Designer. Hoy el panel **fabricará un botón por cada mapa encontrado** con `Create Widget` dentro de un bucle, y los meterá en un **Scroll Box** (una caja con scroll). Es el patrón de cualquier lista real (inventarios, menús de guardado…).

**Expose on Spawn.** Casilla de las variables: hace que aparezcan como pin en el nodo `Create Widget`, para pasarle datos al widget en el momento de nacer (al panel le pasaremos el gestor; a cada botón, su nombre y su índice).

**Get Actor Of Class.** Busca en el mundo el primer actor de una clase. El Player Controller lo usará para encontrar al gestor colocado en el mapa.

**Game Mode / Player Controller / Pawn.** El Game Mode dice qué *Pawn* (cuerpo controlable) crear y qué Player Controller usar. En el presentador **no queremos cuerpo**: Default Pawn Class = None, y una cámara fija dentro del gestor toma la vista (casilla *Auto Activate for Player*). El Game Mode se asigna **solo a este mapa** (World Settings), así no toca nada de lo que ya tienes.

### Mapa mental del sistema

```
Content/Maps/SwitchMaps/          ← tú solo guardas mapas aquí
 ├── L_Corridor.umap                  (cada mapa: autosuficiente, con su suelo,
 └── L_Scifi_Mechanic.umap             sus props y SU PROPIA iluminación)

L_Showcase (Empty Level, GameMode Override = GM_Showcase)
 │
 ├── BP_ScenarioManager  (colocado en 0,0,0)
 │     · ShowcaseCamera (Auto Activate for Player = Player 0)   ← la vista
 │     · FindScenarios(): Asset Registry ▸ Get Assets by Path("/Game/Maps/SwitchMaps")
 │     ·                  → llena  Scenarios : [ {DisplayName, MapPath}, … ]
 │     · ChangeScenario(Index): descarga la instancia actual → Load Level Instance(MapPath)
 │     ·                  → avisa  OnScenarioChanged(DisplayName, Index)
 │     · NextScenario / PreviousScenario  (con módulo)
 │
 └── PC_Showcase ─► crea WBP_Showcase (le pasa el gestor)
                       │ Construct: FindScenarios → un botón por escenario → ChangeScenario(0)
                       │ botón de la lista pulsado ─► ScenarioManager ▸ ChangeScenario(su índice)
                       │ ◀ ▶ y flechas ─► ScenarioManager ▸ PreviousScenario / NextScenario
                       │ al recibir OnScenarioChanged ─► actualiza nombre y contador
```

Piezas (los prefijos son la convención de Unreal):

| Pieza | Nombre | Tipo | Parte |
|---|---|---|---|
| Carpeta de escenarios | `Content/Maps/SwitchMaps` | carpeta con mapas | 0 |
| Mapa del presentador | `L_Showcase` | Level (Empty Level) | 0.3 |
| Fila de la lista | `S_Scenario` | Structure | 1 |
| El switch | `BP_ScenarioManager` | Blueprint Class → Actor | 2 |
| Un botón de la lista | `WBP_ScenarioItem` | Widget Blueprint | 3 |
| El panel | `WBP_Showcase` | Widget Blueprint | 4 |
| Reglas del mapa | `GM_Showcase` | Blueprint Class → Game Mode Base | 5 |
| Dueño del panel y teclado | `PC_Showcase` | Blueprint Class → Player Controller | 5 |

> **Regla de oro:** al terminar de editar cualquier Blueprint: **Compile** y **Ctrl+S**. Si Compile marca errores, léelos: casi siempre es un pin sin conectar o un tipo equivocado.

> **El orden importa:** el gestor necesita el struct; el panel necesita el gestor y el botón; el Player Controller necesita el panel. Sigue las partes en orden.

> **¿Empezaste alguna versión anterior de esta guía?** Si ya creaste Blueprints con nombres en español (`BP_GestorEscenarios`, `WBP_Presentador`, `GM_Presentador`…), lo más limpio es borrarlos y construir de cero con los nombres en inglés de esta versión; o renómbralos (F2 en el Content Browser) y rehaz por dentro lo que no coincida.

---

## Parte 0 — Carpetas y mapas

### Paso 0.1 — Carpetas

1. En el **Content Browser**: clic derecho sobre `Content/Maps` → **New Folder** → `SwitchMaps`.
2. Clic derecho sobre `Content` → **New Folder** → `Showcase`.

### Paso 0.2 — Poner escenarios en `SwitchMaps`

Cada escenario es un mapa normal y **autosuficiente**: su suelo, sus props y **su propia iluminación** (luz direccional, cielo…).

**Tu caso — usar `L_Corridor` y `L_Scifi_Mechanic`:** localízalos en el Content Browser (la lupa de búsqueda arriba: escribe `L_Corridor`). Para cada uno: clic derecho → **Duplicate** → y arrastra la copia a `Content/Maps/SwitchMaps` (elige **Move** en el menú que aparece). Renombra las copias si quedaron como `L_Corridor2` (F2 → `L_Corridor`; dentro de `SwitchMaps` no chocan con los originales). *Duplica en vez de mover:* así, si esos mapas están referenciados por otro sistema (p. ej. registrados como sub-niveles en el `LevelSwitcher`), nada se rompe. Duplicar un mapa no duplica sus meshes ni texturas — solo el archivo `.umap`, que es ligero.

> **Revisa que no usen World Partition:** abre cada mapa y mira **Window → World Settings → World Partition**. Si **Enable Streaming** está activo (mapas creados con plantilla *Open World*), ese mapa no se puede cargar como instancia con el método de esta guía. Los mapas de plantilla *Basic* están bien; los packs descargados casi siempre también, pero vale confirmar.

Si quieres crear escenarios extra:

1. **File → New Level** → **Basic** (trae suelo, luz, cielo) → **Create**.
2. **Ctrl+S** → guárdalo **dentro de `Content/Maps/SwitchMaps`** con un buen nombre (`L_Studio`, `L_Night`…).
3. Decóralo distinto a los demás (cubos desde **Window → Place Actors**, color del suelo, intensidad de la **DirectionalLight**…).

Reglas para estos mapas:

- **El nombre del archivo es lo que se leerá en el panel.** Ponles nombres presentables.
- **Guárdalos** (Ctrl+S). Un mapa nunca guardado no está en el disco y el catálogo no lo verá.
- Que **no** tengan GameMode Override en sus World Settings, ni copias de tu personaje colocadas a mano.
- **No** los registres en la ventana Levels de ningún mapa. Esa era la técnica anterior; aquí no se usa.
- Todos alrededor del origen (0,0,0): se cargan uno a la vez y en el mismo sitio, así que no se pisan.

### Paso 0.3 — El mapa del presentador

1. **File → New Level** → **Empty Level** → **Create**. Negro y vacío: perfecto, cada escenario trae su propia luz y cielo.
2. **Ctrl+S** → `Content/Maps/L_Showcase`.

> No toques **Project Settings → Maps & Modes**: el mapa de arranque del proyecto sigue siendo el de antes. Para trabajar aquí, abre `L_Showcase` con doble clic.

---

## Parte 1 — La fila de la lista (`S_Scenario`)

1. `Content/Showcase` → clic derecho → **Blueprints → Structure** → `S_Scenario` → ábrelo.
2. Renombra `MemberVar_0` a **`DisplayName`** → tipo **Text**.
3. **+ Add Variable** → **`MapPath`** → tipo **String**.
4. **Save**.

> **Por qué estos tipos:** `DisplayName` es **Text** porque se pinta en pantalla (los widgets hablan Text). `MapPath` es **String** porque el nodo *Load Level Instance* pide el nombre del mapa como String. Y no llamamos "Name" a la primera variable para no confundirla con el **tipo** `Name` de Unreal.

---

## Parte 2 — El switch (`BP_ScenarioManager`)

### Paso 2.1 — Crear y ponerle cámara

1. `Content/Showcase` → clic derecho → **Blueprint Class** → **Actor** → `BP_ScenarioManager` → ábrelo.
2. **+ Add → Camera** → nómbralo `ShowcaseCamera`. En **Details**:
   - **Transform → Location** `-700, 0, 220` · **Rotation** `0, -10, 0` (a 7 m del origen, algo elevada, mirando un poco hacia abajo — ajústala luego a tus mapas).
   - Busca **Auto Activate for Player** (usa la lupa del panel Details) → **Player 0**. Esto hace que, al dar Play, la vista del jugador sea esta cámara, sin pawn y sin nodos.
3. **Compile**, **Ctrl+S**.

### Paso 2.2 — Variables

En **My Blueprint → Variables → +**, crea cuatro:

| Variable | Tipo | Detalles | Para qué |
|---|---|---|---|
| `FolderPath` | **Name** | Default: `/Game/Maps/SwitchMaps` · ✔ **Instance Editable** | qué carpeta escanear (recuerda: `Content` = `/Game`) |
| `Scenarios` | **S_Scenario** → pulsa el icono a la izquierda del tipo → **Array** (9 cuadros) | — | la lista de escenarios encontrados |
| `CurrentInstance` | **Level Streaming Dynamic** → **Object Reference** | — | el "recibo" de la carga actual, para poder descargarla |
| `CurrentIndex` | **Integer** | Default `0` | posición del escenario vivo |

> Para el Default de `FolderPath`: **Compile** primero y escribe el valor abajo, en **Default Value**, sin comillas y sin barra final.

### Paso 2.3 — El Event Dispatcher

1. **My Blueprint → Event Dispatchers → +** → **`OnScenarioChanged`**.
2. Con él seleccionado, **Details → Inputs → +** dos veces: `DisplayName` (**Text**) e `Index` (**Integer**).
3. **Compile**.

### Paso 2.4 — Función `FindScenarios` (leer la carpeta)

**My Blueprint → Functions → +** → `FindScenarios` (sin inputs).

```
FindScenarios
 └─► Scenarios ▸ Clear
      └─► Get Asset Registry
           └─► Get Assets by Path  [Package Path = FolderPath,  Recursive = ☐]
                └─► For Each Loop  (Array = Out Asset Data)
                      └─ Loop Body ─► Break AssetData  (Array Element)
                                       └─► Branch
                                             Condition: (Asset Class Path ▸ Break TopLevelAssetPath ▸ Asset Name) == World
                                             True ─► Scenarios ▸ Add
                                                       [ Make S_Scenario:
                                                           DisplayName = Asset Name     (conversión To Text (Name) automática)
                                                           MapPath     = Package Name   (conversión To String (Name) automática) ]
```

Cómo obtener cada nodo:

- **Clear**: arrastra `Scenarios` (Get) al grafo; desde su pin escribe `Clear`.
- **Get Asset Registry**: clic derecho en el grafo → escríbelo (si no aparece, desmarca *Context Sensitive*). Devuelve el catálogo.
- **Get Assets by Path**: arrastra desde el pin de salida de *Get Asset Registry* y escríbelo. Conecta `FolderPath` (Get) a **Package Path**. Deja **Recursive** desmarcado (no queremos subcarpetas) y lo demás por defecto.
- **For Each Loop**: arrastra desde **Out Asset Data** y escríbelo.
- **Break AssetData**: arrastra desde **Array Element** y escríbelo. Sus pines útiles: **Asset Name**, **Package Name**, **Asset Class Path**.
- **El filtro "solo mapas":** desde **Asset Class Path** arrastra → **Break TopLevelAssetPath** → te da otro *Asset Name*. Desde ese pin arrastra → escribe `Equal` → **Equal (Name)** → en el segundo campo escribe `World` (los mapas son de la clase World). Conecta el resultado al **Condition** del Branch. Así, si algún día guardas en la carpeta algo que no sea un mapa (o el motor genera un asset `_BuiltData`), la lista lo ignora.
- **Make S_Scenario**: clic derecho → escríbelo. Al conectar **Asset Name** (Name) al pin `DisplayName` (Text), Unreal inserta solo **To Text (Name)**; al conectar **Package Name** al pin `MapPath` (String), inserta **To String (Name)**.
- **Add**: arrastra desde `Scenarios` (Get) → escribe `Add` (icono con un +). Conecta la salida de *Make* a su pin de entrada.

> **Asset Name vs Package Name:** `Asset Name` = solo el nombre (`L_Corridor`) → para leerlo en el panel. `Package Name` = ruta completa (`/Game/Maps/SwitchMaps/L_Corridor`) → lo que necesita el Load para no confundirse aunque hubiera dos mapas con el mismo nombre en carpetas distintas — que es exactamente tu caso si duplicaste `L_Corridor` y el original sigue en su carpeta.

### Paso 2.5 — Función `ChangeScenario` (el corazón)

**Functions → +** → `ChangeScenario`. Input: `Index` (**Integer**).

```
ChangeScenario (Index)
 └─► Branch  [Condition = Scenarios ▸ Is Valid Index (Index = Index)]
      ├─ False ─► (nada; opcional Print String "Index out of range")
      └─ True  ─► Is Valid?  [Input Object = CurrentInstance]
                    ├─ Is Valid     ─► CurrentInstance ▸ Set Should Be Loaded [Should Be Loaded = ☐] ─► ⓐ
                    └─ Is Not Valid ─► ⓐ

 ⓐ Load Level Instance (by Name)
      [Level Name = MapPath,   Location = 0,0,0,   Rotation = 0,0,0]
      (MapPath sale de:  Scenarios ▸ Get (a copy) [Index = Index] ▸ Break S_Scenario)
      └─► Set CurrentInstance  [= Return Value]
           └─► Set CurrentIndex  [= Index]
                └─► Call OnScenarioChanged  [DisplayName = DisplayName (del Break),  Index = Index]
```

Detalles:

- **Is Valid Index** y **Get (a copy)**: arrastra desde `Scenarios` (Get) y escríbelos; conecta `Index` (pin del nodo morado de entrada) a los pines **Index** de ambos.
- **Is Valid?**: la forma fácil de encontrarlo: arrastra un cable **desde el pin de salida** del Get de `CurrentInstance`, suéltalo en el vacío y escribe `isvalid` (junto). Bajo **Utilities** salen dos: elige **Is Valid** con **icono de ?** y salidas de ejecución *Is Valid / Is Not Valid* (el otro, verde y sin pines de ejecución, solo devuelve un booleano). Al arrastrar desde el pin, **Input Object** queda conectado solo. Si buscas con clic derecho en el vacío y no aparece, desmarca **Context Sensitive** (arriba a la derecha del buscador). *Alternativa equivalente:* el Is Valid verde + un **Branch** (True → Set Should Be Loaded ☐ → Load; False → directo al Load).
- **Set Should Be Loaded**: arrastra desde el Get de `CurrentInstance` y escríbelo. **Deja la casilla desmarcada**: "ya no debe estar cargado" = descargar. Es la pareja de *Load Level Instance*: descarga la instancia sin importar cómo se llame por dentro.
- **Dos cables a un mismo pin (ⓐ):** la salida del *Set Should Be Loaded* y la rama *Is Not Valid* entran los dos al pin de ejecución del *Load*. Está permitido.
- **Load Level Instance (by Name)**: clic derecho → escribe `Load Level Instance` → elige la variante **(by Name)**. Conecta `MapPath` (del **Break S_Scenario**) a **Level Name**. Deja Location y Rotation en ceros: el mapa aparece tal como fue construido.
- **Set CurrentInstance / Set CurrentIndex**: arrastra las variables → **Set**. El **Return Value** del Load es el nuevo "recibo".
- **Call OnScenarioChanged**: arrastra el dispatcher desde My Blueprint al grafo → **Call**. Conecta `DisplayName` (del Break) e `Index`.

> Fíjate: todo esto vive dentro de una **Función**, cosa que con *Load/Unload Stream Level* (latentes) era imposible. *Load Level Instance* dispara la carga y sigue; el mapa aparece unos frames después. Para esta parte nos da igual; en la Parte 2 de la serie usaremos el aviso **On Level Shown** del recibo para colocar al personaje justo cuando el mapa esté listo.

### Paso 2.6 — Funciones `NextScenario` y `PreviousScenario`

**Functions → +** → `NextScenario` (sin inputs):

```
NextScenario
 └─► ChangeScenario  [Index = ( CurrentIndex + 1 ) % ( Scenarios ▸ Length )]
```

**Functions → +** → `PreviousScenario`:

```
PreviousScenario
 └─► ChangeScenario  [Index = ( CurrentIndex − 1 + Scenarios ▸ Length ) % ( Scenarios ▸ Length )]
```

- **+**, **−**, **%**: arrastra desde el pin de `CurrentIndex` (Get) y escribe `+` (**Add**), `-` (**Subtract**), `%` (**Modulo**).
- **Length**: arrastra desde `Scenarios` (Get) y escríbelo.
- En `PreviousScenario` sumamos `Length` antes del módulo para que `−1` no dé negativo: con 3 mapas, `(0 − 1 + 3) % 3 = 2` → del primero saltas al último.

**Compile**, **Ctrl+S**.

### Paso 2.7 — Colocarlo en el mapa

1. Abre `L_Showcase`. Arrastra `BP_ScenarioManager` desde el Content Browser al viewport (caerá donde sea; corrígelo).
2. En Details → **Transform → Location** `0, 0, 0` · **Rotation** `0, 0, 0`.
3. **Ctrl+S**.

---

## Parte 3 — Un botón de la lista (`WBP_ScenarioItem`)

Este widget pequeño es la plantilla de cada renglón. El panel fabricará uno por mapa.

### Paso 3.1 — Diseño

1. `Content/Showcase` → clic derecho → **User Interface → Widget Blueprint** → **User Widget** → `WBP_ScenarioItem` → ábrelo.
2. La Hierarchy trae un Canvas Panel: **bórralo** (clic derecho → Delete). Un widget-plantilla no necesita lienzo; su tamaño lo dará la lista.
3. Desde **Palette** arrastra un **Button** a la Hierarchy (raíz) → nómbralo `Btn_Item` → ✔ **Is Variable**.
4. Dentro del botón, un **Text** → nómbralo `Txt_Item` → ✔ **Is Variable**. Texto por defecto: `Scenario`. **Font → Size** `16`.
5. **Compile**, **Ctrl+S**.

### Paso 3.2 — Variables y dispatcher

Pestaña **Graph**:

1. **Variables → +** → **`DisplayName`** → tipo **Text** → ✔ **Instance Editable**, ✔ **Expose on Spawn**.
2. **Variables → +** → **`ItemIndex`** → tipo **Integer** → ✔ **Instance Editable**, ✔ **Expose on Spawn**.
3. **Event Dispatchers → +** → **`OnSelected`** → en Details → **Inputs → +** → `Index` (**Integer**).

### Paso 3.3 — Lógica (dos cables)

```
Event Construct
 └─► Txt_Item ▸ Set Text (Text)  [In Text = DisplayName]

On Clicked (Btn_Item)
 └─► Call OnSelected  [Index = ItemIndex]
```

- **Set Text (Text)**: arrastra `Txt_Item` (Get) y desde su pin escríbelo; conecta la variable `DisplayName`.
- **On Clicked**: **Designer** → selecciona `Btn_Item` → Details → **Events → On Clicked +**.
- **Call OnSelected**: arrastra el dispatcher al grafo → **Call**; conecta la variable `ItemIndex` a su pin `Index`.

**Compile**, **Ctrl+S**. El botón no sabe nada de mapas ni de gestores: solo grita "¡me pulsaron, soy el índice N!". Quien escuche, decide.

---

## Parte 4 — El panel (`WBP_Showcase`)

### Paso 4.1 — Diseño

1. `Content/Showcase` → clic derecho → **User Interface → Widget Blueprint** → **User Widget** → `WBP_Showcase` → ábrelo.
2. Desde **Palette**, anidado así:

```
[Canvas Panel]                        ← ya viene creado
 └─ Border                 (fondo)                   nómbralo: Background
     └─ Vertical Box
         ├─ Text           "SCENARIOS"               (etiqueta fija, tamaño 12)
         ├─ Text           "—"                       nómbralo: Txt_ScenarioName  ✔ Is Variable  (tamaño 24)
         ├─ Text           "0 / 0"                   nómbralo: Txt_Counter       ✔ Is Variable  (tamaño 14)
         ├─ Scroll Box                               nómbralo: ScenarioList      ✔ Is Variable
         └─ Horizontal Box
             ├─ Button                               nómbralo: Btn_Previous      ✔ Is Variable
             │   └─ Text   "◀"
             └─ Button                               nómbralo: Btn_Next          ✔ Is Variable
                 └─ Text   "▶"
```

   Renombrar: selecciona el elemento y edita el nombre arriba del panel **Details**; marca **Is Variable** donde se indica.

3. Panel a la derecha, centrado verticalmente: selecciona **Background** → Details → **Slot (Canvas Panel Slot)** → **Anchors** = punto **derecha-centro** → **Alignment** `1.0, 0.5` → **Position X** `-40`, **Position Y** `0` → **Size X** `300`, **Size Y** `520` (aquí *sin* Size To Content: el Scroll Box necesita un alto fijo para poder hacer scroll). **Appearance → Brush Color**: oscuro semitransparente (A = 0.75). **Padding** `12`.
4. Selecciona **ScenarioList** (el Scroll Box) → **Slot (Vertical Box Slot) → Size = Fill** (así ocupa todo el alto sobrante y el scroll funciona). En los demás hijos del Vertical Box, **Slot → Horizontal Alignment = Center**; en los dos botones ◀ ▶, **Slot (Horizontal Box Slot) → Padding** `8`.
5. **Compile**, **Ctrl+S**.

### Paso 4.2 — Variable `ScenarioManager`

Pestaña **Graph** → **Variables → +** → **`ScenarioManager`** → tipo: escribe `BP_ScenarioManager` → **Object Reference**. ✔ **Instance Editable**, ✔ **Expose on Spawn**.

### Paso 4.3 — Función `UpdatePanel`

**Functions → +** → `UpdatePanel`. Inputs: `DisplayName` (**Text**) e `Index` (**Integer**).

```
UpdatePanel (DisplayName, Index)
 └─► Txt_ScenarioName ▸ Set Text (Text)  [In Text = DisplayName]
      └─► Txt_Counter ▸ Set Text (Text)
             [In Text = Format Text  "{Current} / {Total}"
                        Current = Index + 1
                        Total   = ScenarioManager ▸ Scenarios ▸ Length ]
```

- **Format Text**: clic derecho → escríbelo. En su campo **Format** escribe literalmente `{Current} / {Total}`: aparecen dos pines nuevos con esos nombres. Al conectarles enteros, Unreal inserta solo **To Text (Integer)**.
- **Index + 1**: los índices empiezan en 0, la gente cuenta desde 1.
- **ScenarioManager ▸ Scenarios**: arrastra desde el Get de `ScenarioManager` → escribe `Scenarios` → luego `Length`.

### Paso 4.4 — Construct: buscar, armar la lista y arrancar

Todo en el **Event Graph** (los *Assign* crean eventos, y los eventos no pueden vivir en funciones).

1. Arrastra `ScenarioManager` (Get) al grafo; desde su pin escribe **`Assign OnScenarioChanged`**. Aparecen dos nodos conectados: **Bind Event to OnScenarioChanged** y un evento nuevo con pines `DisplayName` e `Index` → renómbralo **`HandleScenarioChanged`**.
2. Construye la cadena principal:

```
Event Construct
 └─► ScenarioManager ▸ FindScenarios
      └─► Bind Event to OnScenarioChanged  [Target = ScenarioManager,  Event = HandleScenarioChanged]
           └─► ScenarioList ▸ Clear Children
                └─► For Each Loop  [Array = ScenarioManager ▸ Scenarios]
                      ├─ Loop Body ─► Create Widget
                      │                 [Class = WBP_ScenarioItem,  Owning Player = Get Owning Player,
                      │                  DisplayName = (Array Element ▸ Break S_Scenario ▸ DisplayName),
                      │                  ItemIndex = Array Index]
                      │                 └─► ScenarioList ▸ Add Child  [Content = Return Value]
                      │                      └─► Bind Event to OnSelected
                      │                            [Target = Return Value (del Create Widget),  Event = HandleItemSelected]
                      └─ Completed ─► ScenarioManager ▸ ChangeScenario  [Index = 0]

HandleScenarioChanged (DisplayName, Index)
 └─► UpdatePanel  [DisplayName = DisplayName,  Index = Index]

HandleItemSelected (Index)
 └─► ScenarioManager ▸ ChangeScenario  [Index = Index]
```

Cómo obtener cada nodo:

- **ScenarioManager ▸ FindScenarios / ChangeScenario**: arrastra desde el pin de `ScenarioManager` y escríbelos.
- **ScenarioList ▸ Clear Children / Add Child**: arrastra `ScenarioList` (Get) y desde su pin escríbelos. *Clear Children* vacía la lista (por si Construct corriera dos veces).
- **Create Widget**: clic derecho → escríbelo → **Class = WBP_ScenarioItem**. En cuanto eliges la clase aparecen los pines **DisplayName** e **ItemIndex** (gracias a *Expose on Spawn*). `DisplayName` sale de hacer **Break S_Scenario** sobre **Array Element**; `ItemIndex` se conecta directo a **Array Index** (el pin entero del propio For Each: la posición del elemento).
- **Bind Event to OnSelected**: desde el **Return Value** del *Create Widget* arrastra → escribe **`Assign OnSelected`** → crea el Bind y un evento nuevo → renómbralo **`HandleItemSelected`**. El Bind queda dentro del bucle (se ejecuta una vez por botón, apuntando cada botón al mismo evento); el evento queda fuera, suelto en el grafo.
- El orden importa: **FindScenarios** antes que nada (llena la lista de datos), el **Bind** del gestor antes del `ChangeScenario [0]` del pin **Completed** (así el primer aviso ya nos encuentra escuchando y el panel arranca con el nombre correcto).

3. **Compile**, **Ctrl+S**.

### Paso 4.5 — Los botones ◀ ▶

**Designer** → **Btn_Previous** → Details → **Events → On Clicked +**. Igual con **Btn_Next**.

```
On Clicked (Btn_Previous) ─► ScenarioManager ▸ PreviousScenario
On Clicked (Btn_Next)     ─► ScenarioManager ▸ NextScenario
```

**Compile**, **Ctrl+S**. Fíjate en el patrón: ni los botones de la lista ni ◀ ▶ tocan textos ni mapas. Todos *piden* al gestor; el gestor hace el cambio y *avisa* por el dispatcher; el panel se entera y se actualiza. Una sola dirección de datos: por eso mañana el teclado, un mando o la Parte 2 podrán cambiar escenarios sin tocar el panel.

---

## Parte 5 — Game Mode y Player Controller

### Paso 5.1 — `PC_Showcase`

1. `Content/Showcase` → clic derecho → **Blueprint Class** → **Player Controller** → `PC_Showcase` → ábrelo.
2. Variable **`ScenarioManager`** → tipo `BP_ScenarioManager` → **Object Reference**.
3. **Event Graph**:

```
Event BeginPlay
 └─► Set Show Mouse Cursor  [Target = Self,  Show Mouse Cursor = ✔]
      └─► Set Input Mode Game And UI  [Player Controller = Self,  Hide Cursor During Capture = ☐]
           └─► Get Actor Of Class  [Actor Class = BP_ScenarioManager]
                └─► Set ScenarioManager  [= Return Value]
                     └─► Create Widget  [Class = WBP_Showcase,  Owning Player = Self,  Scenario Manager = ScenarioManager]
                          └─► Add to Viewport  [Target = Return Value]

Right (teclado) ─ Pressed ─► ScenarioManager ▸ NextScenario
Left  (teclado) ─ Pressed ─► ScenarioManager ▸ PreviousScenario
```

- **Set Show Mouse Cursor**: clic derecho → escríbelo (si no aparece, desmarca *Context Sensitive*).
- **Set Input Mode Game And UI**: deja **In Widget To Focus** vacío y **desmarca Hide Cursor During Capture** (si no, el cursor desaparece al hacer clic en el fondo).
- **Create Widget**: al elegir **Class = WBP_Showcase** aparece el pin **Scenario Manager**; conéctalo al Get de la variable.
- **Right / Left**: clic derecho → escribe `Right` → **Input ▸ Keyboard Events ▸ Right**; igual con `Left`.

4. **Compile**, **Ctrl+S**.

### Paso 5.2 — `GM_Showcase`

1. `Content/Showcase` → clic derecho → **Blueprint Class** → **Game Mode Base** → `GM_Showcase` → ábrelo.
2. **Class Defaults** → **Classes**:
   - **Default Pawn Class** = **None** (elígelo arriba de la lista). Sin cuerpo: la cámara del gestor es la vista.
   - **Player Controller Class** = `PC_Showcase`.
3. **Compile**, **Ctrl+S**.

### Paso 5.3 — Asignarlo solo a este mapa

Con `L_Showcase` abierto: **Window → World Settings** → **Game Mode → GameMode Override = `GM_Showcase`**. Despliega **Selected GameMode** y confirma *Default Pawn Class = None* y *Player Controller Class = PC_Showcase*. **Ctrl+S**.

---

## Parte 6 — Probar

1. Con `L_Showcase` abierto, **Play** (Alt+P). Deberías ver el primer escenario en orden alfabético — `L_Corridor` —, el cursor, y a la derecha el panel con dos botones (`L_Corridor`, `L_Scifi_Mechanic`), el nombre actual y `1 / 2`.
2. Pulsa **L_Scifi_Mechanic**: el corredor desaparece, se carga el taller sci-fi con su propia iluminación, y el panel dice `L_Scifi_Mechanic · 2 / 2`.
3. **◀ ▶** y las flechas **← →**: recorren la lista en círculo (del último salta al primero).
4. **Esc** para salir.

**La prueba importante:** para el juego, crea un mapa nuevo (**File → New Level → Basic**), decóralo en 30 segundos y guárdalo en `Content/Maps/SwitchMaps` como `L_Test`. Da Play otra vez: **hay un botón más, el contador dice `1 / 3` y el ciclo lo incluye.** No tocaste ni un solo Blueprint. Eso es lo que compramos con el Asset Registry.

> **Depurar en vivo:** con el juego corriendo, abre `BP_ScenarioManager`; en el desplegable **Debug Filter** de la barra superior elige la instancia del mapa y verás `Scenarios`, `CurrentIndex` y `CurrentInstance` en tiempo real, y los nodos iluminándose al pulsar botones.

---

## Si algo falla

| Síntoma | Causa más probable | Solución |
|---|---|---|
| La lista está vacía y el panel dice `— · 0 / 0` | `FolderPath` mal escrita (debe empezar por `/Game`, sin barra final), o los mapas no están **guardados** en disco, o no están en esa carpeta | Paso 2.2 y 0.2 |
| La lista ignora un mapa concreto | Nunca se guardó (Ctrl+S en ese mapa), o quedó fuera de la carpeta | Paso 0.2 |
| Botones aparecen pero al pulsarlos no pasa nada | Falta el **Bind Event to OnSelected** dentro del bucle, o su Target no es el Return Value del Create Widget | Paso 4.4 |
| Al pulsar un botón el log dice *"Failed to load"* o Success = false | Al pin **Level Name** le llega el `DisplayName` en vez del `MapPath` (Package Name) | Paso 2.5: Level Name = `MapPath` |
| Los escenarios se apilan uno sobre otro | Falta el *Set Should Be Loaded* (☐) o `CurrentInstance` no guarda el Return Value del Load | Paso 2.5 |
| Un mapa concreto nunca aparece (Success = false) y en sus World Settings **World Partition → Enable Streaming** está activo | Los mapas con World Partition (plantilla *Open World*) no se cargan como instancia | Paso 0.2: usa mapas sin World Partition, o recrea ese escenario en un mapa *Basic* |
| El escenario carga pero la cámara ve una pared o un lugar sin interés | La posición fija de la cámara no le queda a ese mapa (cada environment tiene su propio centro) | Abre `BP_ScenarioManager` y ajusta Location/Rotation de `ShowcaseCamera`, o mueve/rota el gestor colocado en `L_Showcase` hasta encuadrar |
| Todo negro al dar Play | La cámara no tiene **Auto Activate for Player = Player 0**, el gestor no está colocado en el mapa, o la lista está vacía (nada que cargar) | Paso 2.1, 2.7 y 2.2 |
| Aparece el personaje de tercera persona y puedo caminar | El mapa usa el Game Mode del proyecto | Paso 5.3: **GameMode Override** con **Default Pawn Class = None** |
| No hay panel | *Create Widget / Add to Viewport* sin conectar, o el controlador que corre no es `PC_Showcase` | Paso 5.1 y 5.3 |
| Log: *"Accessed None trying to read property ScenarioManager"* | El gestor no está en el mapa, o el pin **Scenario Manager** del Create Widget quedó sin conectar | Paso 2.7 y 5.1 |
| El escenario cambia pero el nombre/contador no | El **Bind** del gestor está después del `ChangeScenario [0]`, o falta el *Call OnScenarioChanged* al final de la función | Paso 4.4 y 2.5 |
| El mapa aparece desplazado o girado | **Location/Rotation** del *Load Level Instance* no están en cero | Paso 2.5 |
| Doble cielo / doble suelo | `L_Showcase` no es **Empty Level**, o registraste los mapas en la ventana **Levels** (aquí no se hace) | Paso 0.3 y 0.2 |
| En la lista sale un asset raro (`..._BuiltData`) | Falta el filtro por clase **World** | Paso 2.4 |
| Aviso *"Modulo by zero"* en el log | Lista vacía al pulsar ◀ ▶ | Arregla primero la fila 1 de esta tabla |
| El cursor desaparece al hacer clic fuera de los botones | *Hide Cursor During Capture* marcado | Paso 5.1 |
| Las flechas del teclado no hacen nada pero los botones sí | `Set ScenarioManager` no se ejecutó (revisa la cadena del BeginPlay) | Paso 5.1 |
| Al empaquetar (build), la lista sale vacía o los mapas no cargan | Los mapas no están en la lista de empaquetado | **Project Settings → Packaging → List of maps to include in a packaged build** → agrega `L_Showcase` y todos los de `SwitchMaps` |

---

## Lo que aprendiste (y vas a reutilizar)

- **Asset Registry** (`Get Assets by Path` + filtro por clase) → contenido descubierto solo; en la Parte 2 haremos lo mismo con una carpeta de personajes.
- **Load Level Instance + el "recibo" Level Streaming Dynamic** → cargar/descargar cualquier mapa sin registrarlo, y sin nodos latentes.
- **Array de structs + índice + módulo** → la mecánica de cualquier selector cíclico.
- **Widgets dinámicos** (`Create Widget` en bucle + `Add Child` a un Scroll Box) → cualquier lista de UI real.
- **Event Dispatchers en las dos direcciones** → los botones avisan hacia arriba, el gestor avisa hacia el panel; nadie conoce a nadie de más.
- **Expose on Spawn / Get Actor Of Class / GameMode por mapa / cámara con Auto Activate** → el andamiaje de un modo "presentador" que no toca el resto del proyecto.

## Siguientes partes de la serie

- **Parte 2 — Cámara por escenario.** Un Camera Actor encuadrado dentro de cada mapa y su Level Blueprint aplicándolo al cargar (ver `guia-DevJam_01-presentador-02-camara-por-escenario.md`).
- **Parte 3 — Personajes.** Carpeta `Content/Showcase/Characters` escaneada igual; `BP_CharacterManager` que hace Spawn del personaje elegido cuando el escenario termina de cargar (ahí usaremos **On Level Shown** del recibo) sobre un punto marcado en cada mapa. Segundo bloque en el panel.
- **Parte 4 — Animaciones.** Lista de animaciones del personaje actual y reproducirlas (`Play Animation` / Animation Blueprint).
- **Parte 5 — Iluminación.** Presets de luz intercambiables sobre el escenario cargado, con el mismo patrón gestor + lista + dispatcher.

## Para ampliar cuando esto funcione

- **Nombres bonitos en el panel:** para que `L_Scifi_Mechanic` se lea `Scifi Mechanic`, antes del *Make S_Scenario* convierte el Asset Name con **To String (Name)** y encadena **Replace** (`From = L_`, `To =` vacío) y otro **Replace** (`From = _`, `To =` espacio).
- **Marcar el botón activo:** en `HandleScenarioChanged`, recorre los hijos de `ScenarioList` (`Get All Children`) y cambia el color del que coincida con el índice (`Set Background Color` / `Set Color and Opacity`).
- **Esperar la carga para reaccionar:** desde el Return Value del Load, **Assign On Level Shown** → un evento que se dispara cuando el mapa ya es visible. Lo usaremos en la Parte 2.
- **Subcarpetas por categoría:** marca **Recursive** en *Get Assets by Path* y organiza `SwitchMaps/Interiors`, `SwitchMaps/Exteriors`…
- **Transición suave:** un fundido a negro (animación de opacidad del widget) alrededor del cambio.
