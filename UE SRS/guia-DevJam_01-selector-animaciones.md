# Selector de animaciones con interfaz — Proyecto DevJam_01

**Guía personalizada para tu proyecto real:**

| Dato | Valor |
|---|---|
| Proyecto | `DevJam_01` |
| Ruta | `D:\Steamroller\pipeline_dev_jam\DevJam_01` |
| Motor | **Unreal Engine 5.7** |
| IDE | Visual Studio 2022 Community |
| Código C++ | `D:\Steamroller\pipeline_dev_jam\DevJam_01\Source\DevJam_01\` |
| Macro de exportación | `DEVJAM_01_API` |
| Carpeta de animaciones (a crear) | `Content/AnimLibrary` |

**Qué vamos a construir:** un maniquí en escena que reproduce animaciones de Mixamo, y un menú desplegable (dropdown) en pantalla que se llena solo con todas las animaciones disponibles. Seleccionas una en la lista → el maniquí la reproduce. Si mañana agregas más animaciones a la carpeta, aparecen en la lista sin tocar código.

---

## Conceptos básicos (léelo, te va a ahorrar confusiones)

Como eres nuevo en UE5 y C++, cuatro ideas fundamentales:

**Tu proyecto tiene dos mundos separados.** La carpeta `Source\` del disco contiene el **código C++** (`.h` y `.cpp`): texto que se compila con Visual Studio. La carpeta `Content\` contiene los **assets** (mallas, animaciones, Blueprints, interfaces): archivos `.uasset` que solo se ven desde el Content Browser del editor. El código C++ **nunca** va dentro de `Content`, y los assets nunca van en `Source`. (Este fue el origen de uno de los errores que ya arreglamos.)

**Blueprint vs C++.** Todo Blueprint hereda de una clase C++. El C++ es el molde con la maquinaria interna; el Blueprint es la versión configurable donde ajustas perillas desde el editor sin recompilar. Nuestro patrón: la lógica en C++ (`AnimPreviewActor`, `AnimSelectorWidget`), la configuración en Blueprints (`BP_AnimPreview`, `WBP_AnimSelector`).

**Compilar.** Cuando cambias un `.cpp` o `.h` tienes que compilar en Visual Studio (menú **Build**) para que Unreal vea el cambio. Los Blueprints no necesitan eso: se compilan al instante con su propio botón *Compile* dentro del editor.

**Archivos `.h` y `.cpp`.** El `.h` (header) declara *qué* tiene una clase (sus funciones y variables); el `.cpp` implementa *cómo* funciona. Siempre van en pareja.

---

## Parte 0 — Estado actual: lo que ya está hecho ✅

En la sesión de troubleshooting ya dejamos esto resuelto (no tienes que repetir nada):

- ✅ Proyecto convertido a C++ (se creó `Source\DevJam_01\` con sus clases).
- ✅ Los 4 archivos del sistema están en su lugar correcto:
  `Source\DevJam_01\AnimPreviewActor.h/.cpp` y `AnimSelectorWidget.h/.cpp`, con el macro correcto `DEVJAM_01_API`.
- ✅ `DevJam_01.Build.cs` corregido (la clase interna se llama `DevJam_01`, como exige UnrealBuildTool) y con los módulos `UMG`, `Slate` y `SlateCore` agregados.
- ✅ Eliminado el plugin roto `VisualStudioTools` del `.uproject` (causaba el error `RulesError` que impedía todo build). No afecta en nada al desarrollo.
- ✅ Archivos duplicados/incorrectos movidos a `D:\...\DevJam_01\_to_delete\`.

**Pendiente tuyo:** cuando el proyecto compile y funcione, borra la carpeta `_to_delete` (yo no puedo borrar archivos en tu disco, solo moverlos ahí).

### Paso 0.1 — El build que falta

1. Abre `DevJam_01.sln` (está en la raíz del proyecto) con Visual Studio.
2. Arriba, verifica los dos combos: **Development Editor** y **Win64**.
3. Abre el Solution Explorer si no lo ves: **Ctrl + Alt + L**.
4. En el árbol: `Games → DevJam_01` → clic derecho → **Build**.
5. Primera compilación: varios minutos, es normal. Éxito = `Build succeeded` o `========== Build: 1 succeeded, 0 failed ==========`.
6. Abre `DevJam_01.uproject` (doble clic). Ya no debe pedir "rebuild manually".

> **Si falla:** copia el bloque de error de la ventana *Output* (View → Output) y pásamelo. Con el módulo ya limpio, lo que salga será un error normal de código, mucho más fácil de arreglar.

### Paso 0.2 — Verificar que tus clases existen

En el editor de Unreal, en el Content Browser, activa la vista de carpetas de C++: clic en **Settings** (engranaje del Content Browser) → marca **Show C++ Classes**. Aparecerá una carpeta `C++ Classes/DevJam_01` con `AnimPreviewActor` y `AnimSelectorWidget`. Si las ves, todo el C++ está listo y **ya no volvemos a tocar Visual Studio en el resto de la guía**.

---

## Parte 1 — Traer el maniquí de UE5

Tu proyecto en blanco no incluye el maniquí. Se agrega en un minuto:

1. En el **Content Browser**, botón **+ Add** → **Feature or Content Pack…**
2. Pestaña **Blueprint** → selecciona **Third Person** → **Add to Project**.
3. Esto crea `Content/Characters/Mannequins/` con:
   - `SKM_Quinn` y `SKM_Manny` — las **mallas** (el cuerpo 3D del maniquí femenino y masculino)
   - `SK_Mannequin` — el **esqueleto** (la jerarquía de huesos que mueve la malla)
   - Los Blueprints del personaje jugable que vienen en el pack los puedes ignorar.

También necesitas un nivel con suelo y luz: **File → New Level → Basic**, y guárdalo (Ctrl+S) como `L_AnimViewer` por ejemplo.

> **Malla vs esqueleto:** la malla es la "piel" 3D; el esqueleto es la estructura de huesos que la deforma. Las animaciones pertenecen a un esqueleto — una animación hecha para el esqueleto de Mixamo NO funciona directo en `SK_Mannequin`. Por eso existe el paso de **retargeting** (Parte 3): traducir la animación de un esqueleto a otro.

---

## Parte 2 — Descargar animaciones de Mixamo

1. Entra a [mixamo.com](https://www.mixamo.com) (cuenta gratuita de Adobe).
2. Pestaña **Characters**: elige **X Bot** (proporciones similares al maniquí).
3. Pestaña **Animations**: busca las que quieras (Idle, Walking, Dancing, Punching…).
4. Para cada animación pulsa **Download** con estos ajustes:
   - **Format:** FBX Binary (.fbx)
   - **Skin:** *With Skin* solo la **primera** vez (trae el personaje completo). Las demás: **Without Skin** (mucho más ligeras).
   - **FPS:** 30 — **Keyframe Reduction:** None
5. Si la animación avanza por el espacio (caminar, correr), marca **In Place** cuando la opción exista. Sin eso el maniquí "patinaría" por el nivel, porque Mixamo no trae hueso raíz que registre el desplazamiento.

Guarda todo en una carpeta local, por ejemplo `D:\Steamroller\MixamoDownloads\`.

---

## Parte 3 — Importar a Unreal y retarget al maniquí

### 3.1 Importar el personaje de Mixamo (el FBX con skin)

1. En el Content Browser crea las carpetas `Content/Mixamo/Character` y `Content/Mixamo/Anims`.
2. Arrastra el FBX **con skin** dentro de `Mixamo/Character`. En el diálogo de importación:
   - **Skeletal Mesh** ✔ y **Import Animations** ✔
   - **Skeleton:** *None* (le dice a Unreal "crea un esqueleto nuevo para esto")
3. Pulsa Import. Resultado: la malla del X Bot, su esqueleto y su primera animación.

### 3.2 Importar el resto de animaciones (sin skin)

1. Arrastra los demás FBX a `Mixamo/Anims`.
2. En el diálogo, esta vez en **Skeleton** selecciona el **esqueleto del X Bot** que se creó en el paso anterior (así Unreal sabe a qué huesos pertenecen estas animaciones).
3. Import All.

### 3.3 Retarget: traducir las animaciones al esqueleto del maniquí

Desde UE 5.4 esto es casi automático (tu 5.7 lo tiene):

1. En `Mixamo/Anims`, selecciona **todas** las animaciones (clic + Shift).
2. Clic derecho → **Retarget Animations**.
3. En la ventana:
   - **Source Skeletal Mesh:** el X Bot de Mixamo
   - **Target Skeletal Mesh:** `SKM_Quinn`
   - El motor empareja los huesos automáticamente y te muestra una preview lado a lado. Revisa que el maniquí imite bien al X Bot.
4. Pulsa **Export Animations** y elige como destino la carpeta **`Content/AnimLibrary`** (créala ahí mismo). Ponles un prefijo si quieres orden: `MX_Idle`, `MX_Dance`…

> **`Content/AnimLibrary` no es decorativa:** es la carpeta que nuestro código C++ escanea al iniciar el juego. Todo lo que esté ahí (y sea una animación del maniquí) aparecerá en el dropdown. Si usas otra ruta, tendrías que cambiarla en la propiedad *AnimationsFolder* del actor (se puede desde el editor, sin tocar código).

Si alguna animación sale con los brazos cruzados o pose rara: abre el asset *IK Retargeter* que se generó, y usa **Auto Align** / ajusta la pose de retarget. (Causa: Mixamo usa T-pose y el maniquí A-pose; el auto-align casi siempre lo resuelve solo.)

---

## Parte 4 — Entender el código que ya tienes instalado

No tienes que escribir nada — ya está en `Source\DevJam_01\`. Pero te explico qué hace cada clase para que el resto de la guía tenga sentido:

### `AnimPreviewActor` (el actor del maniquí)

Un **Actor** es cualquier cosa que puede colocarse en un nivel. El nuestro:

- Tiene un **SkeletalMeshComponent** (`PreviewMesh`): el "slot" donde va la malla del maniquí.
- Al iniciar el juego (`BeginPlay`), ejecuta `DiscoverAnimations()`: usa el **Asset Registry** (el índice interno de assets de Unreal) para escanear `Content/AnimLibrary` y guarda cada animación encontrada en un mapa nombre → animación.
- `GetAnimationNames()` devuelve la lista de nombres ordenada (esto llena el dropdown).
- `PlayAnimationByName("MX_Dance")` busca esa animación en el mapa y la reproduce en el maniquí con `PlayAnimation()`, que **no necesita Animation Blueprint ni máquina de estados** — reproduce el asset directo, ideal para un visor.

### `AnimSelectorWidget` (la interfaz)

Un **Widget** es un elemento de interfaz (UI). El nuestro:

- Declara un `ComboBoxString` llamado `AnimComboBox` con la etiqueta `BindWidget`. Esto significa: "en el diseñador visual habrá un ComboBox que se llame **exactamente** `AnimComboBox`, y esta variable se conectará a él automáticamente". Si el nombre no coincide, el Blueprint no compila — el error se ve de inmediato, que es preferible a un fallo silencioso.
- `InitializeWithActor(actor)` recibe el actor del maniquí y llena el dropdown con `GetAnimationNames()`.
- Cuando el usuario selecciona una opción, se dispara `HandleSelectionChanged`, que llama a `PlayAnimationByName` del actor. Ese es todo el circuito: dropdown → actor → maniquí.

---

## Parte 5 — Crear el Blueprint del maniquí

1. En el Content Browser, ve a `C++ Classes/DevJam_01`, clic derecho sobre **AnimPreviewActor** → **Create Blueprint class based on AnimPreviewActor**. Nómbralo `BP_AnimPreview` y guárdalo en `Content/` (o una carpeta `Content/Blueprints`).
2. Se abre el editor de Blueprint. En el panel izquierdo (*Components*) selecciona **PreviewMesh**.
3. En el panel derecho (*Details*), busca **Skeletal Mesh Asset** y asigna **`SKM_Quinn`**.
4. **Compile** (botón arriba a la izquierda) y **Save**.
5. Arrastra `BP_AnimPreview` desde el Content Browser al nivel. Colócalo sobre el suelo, de frente hacia donde estará la cámara.
6. Con el actor seleccionado, revisa en *Details* → sección *Animations* que **Animations Folder** diga `/Game/AnimLibrary`.

> **`/Game/` = `Content/`**: en las rutas internas de Unreal, la carpeta `Content` del disco se escribe `/Game`. Así que `/Game/AnimLibrary` es `Content/AnimLibrary`.

---

## Parte 6 — Crear la interfaz visual (UMG)

1. Content Browser → clic derecho → **User Interface → Widget Blueprint**. Cuando pregunte la clase padre, elige **AnimSelectorWidget** (búscala por nombre). Nómbralo `WBP_AnimSelector`.
2. Ábrelo. Estás en el **diseñador UMG**: a la izquierda la paleta de controles, al centro el lienzo, a la derecha los detalles.
3. Construye esta jerarquía (arrastra desde la paleta al lienzo):

```
Canvas Panel
└── Vertical Box          (anclado arriba-izquierda, posición ~40,40, tamaño ~320x120)
    ├── Text              → escribe: "Animación:"
    ├── Combo Box (String)  → renómbralo: AnimComboBox   ← ¡EXACTO, respeta mayúsculas!
    └── Text              → renómbralo: CurrentAnimText   (opcional)
```

4. Para renombrar un control: selecciónalo y arriba del panel *Details* está su nombre — bórralo y escribe `AnimComboBox`. Marca también la casilla **Is Variable**.
5. Pulsa **Compile**. Si el nombre está bien, compila en verde. Si te sale error de *binding*, el nombre no coincide — revisa mayúsculas y espacios.
6. **Save**.

---

## Parte 7 — Conectar todo (Level Blueprint)

El **Level Blueprint** es un Blueprint que pertenece al nivel — perfecto para lógica de "cuando arranque este nivel, haz X".

1. Selecciona `BP_AnimPreview` en el nivel (clic sobre él en el viewport).
2. Toolbar → icono de **Blueprints** → **Open Level Blueprint**.
3. En el grafo, clic derecho → *Create a Reference to BP_AnimPreview* (aparece porque lo tenías seleccionado).
4. Ahora arma esta cadena de nodos (clic derecho para buscar cada uno):

```
Event BeginPlay
   │
   ▼
Create Widget ────────── Class: WBP_AnimSelector
   │                     Owning Player: Get Player Controller
   ▼
Initialize With Actor ── Target: Return Value (del Create Widget)
   │                     In Preview Actor: la referencia a BP_AnimPreview
   ▼
Add to Viewport ──────── Target: Return Value (del Create Widget)
   │
   ▼
Set Input Mode Game And UI ── Target: Get Player Controller
   │
   ▼
Set Show Mouse Cursor (true) ─ Target: Get Player Controller
```

Qué hace cada nodo: *Create Widget* crea la interfaz en memoria; *Initialize With Actor* le dice al widget cuál es el maniquí (esta función la escribimos nosotros en C++ — por eso aparece); *Add to Viewport* la pone en pantalla; los últimos dos permiten que el mouse funcione sobre la UI.

5. **Compile** y **Save**.

---

## Parte 8 — Probar 🎉

Pulsa **Play** (o Alt+P):

- El maniquí aparece reproduciendo la primera animación de la carpeta.
- El dropdown de arriba a la izquierda lista todas las animaciones, ordenadas.
- Seleccionas otra → el maniquí cambia al instante, en loop.
- En un proyecto en blanco controlas un **pawn espectador volador** con WASD + mouse: te sirve para moverte alrededor del maniquí. Coloca un **Player Start** frente al actor para arrancar bien ubicado.

**La prueba del sistema dinámico:** retargetea una animación nueva a `Content/AnimLibrary`, vuelve a dar Play — aparece sola en la lista. Cero código.

---

## Problemas comunes

| Síntoma | Causa | Solución |
|---|---|---|
| Dropdown vacío | Carpeta equivocada o vacía | Las animaciones retargeteadas (`MX_*`) deben estar en `Content/AnimLibrary`; la propiedad *AnimationsFolder* del actor debe decir `/Game/AnimLibrary` |
| Maniquí en T-pose congelado | Animación sin retarget | Solo van a AnimLibrary las **retargeteadas** al maniquí; las originales de Mixamo se quedan en `Mixamo/Anims` |
| Brazos cruzados / pose rara | T-pose vs A-pose | Abre el IK Retargeter generado → *Auto Align* |
| El maniquí patina por el piso | Animación con desplazamiento | Baja la versión **In Place** de Mixamo |
| Error de binding al compilar el widget | Nombre distinto de `AnimComboBox` | Renómbralo exacto, respeta mayúsculas |
| No puedo hacer clic en el dropdown | Falta modo de input | Verifica los nodos *Set Input Mode Game And UI* y *Show Mouse Cursor* |
| "Rebuild manually" al abrir el proyecto | El C++ no está compilado | Cierra el editor, Build en Visual Studio, reabre |
| El editor no ve cambios de C++ | Falta compilar | Compila en VS con el editor cerrado, o usa Live Coding (Ctrl+Alt+F11) con el editor abierto |

---

## Historial de lo que arreglamos hoy (para tu referencia)

Por si te vuelve a pasar en otro proyecto, estos fueron los tres errores reales y sus causas:

1. **`RulesError: Expecting to find a type... named 'DevJam_01'`** → el `Build.cs` tenía la clase con otro nombre. Regla de oro: dentro de `TuProyecto.Build.cs`, la clase se llama exactamente `TuProyecto`.
2. **Clases duplicadas** → al crear clases C++ desde el editor se guardaron en una subruta equivocada (`Source\DevJam_01\Content\Developers\jbovio\`) y además pegamos los archivos buenos en `Source\DevJam_01\`. Dos clases con el mismo nombre = conflicto. El código C++ va directo en `Source\DevJam_01\`, nunca dentro de rutas tipo `Content`.
3. **`RulesError: ... named 'VisualStudioTools'`** → un plugin de integración con Visual Studio mal instalado, referenciado en el `.uproject`. Se quitó la referencia y todo sigue funcionando igual.

---

## Siguientes pasos (cuando el sistema base funcione)

- **Transiciones suaves** entre animaciones (blend) con Animation Blueprint y montages.
- **Galería con miniaturas**: cambiar el ComboBox por un `ListView`/`TileView` con nombre, duración y botón de play por animación.
- **Controles de reproducción**: slider de posición y velocidad (`SetPosition` / `SetPlayRate` del single node instance).
- **Categorías**: subcarpetas en `AnimLibrary` (Locomotion, Combat, Dance…) + segundo dropdown de categoría — el escaneo ya es recursivo, funcionaría casi solo.
