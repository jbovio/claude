# Breakdown del código C++ — DevJam_01 explicado desde cero

Este documento desmenuza los 5 archivos C++ de tu sistema de animaciones, pensado para alguien que **nunca ha escrito C++**. Los conceptos se explican la primera vez que aparecen, así que conviene leerlo en orden.

---

## Antes de empezar: 8 conceptos que lo desbloquean todo

**1. Clase.** Una clase es un molde que define un "tipo de cosa": qué datos guarda (variables) y qué sabe hacer (funciones). De un molde puedes crear muchas copias vivas — cada copia se llama *instancia* u *objeto*. `AnimPreviewActor` es la clase; cada maniquí que arrastras al nivel es una instancia.

**2. Herencia.** Una clase puede *heredar* de otra: "soy como mi padre, más lo mío". `AAnimPreviewActor : public AActor` se lee "AnimPreviewActor **es un** Actor, con extras". Hereda gratis todo lo que un Actor sabe hacer (existir en el nivel, tener posición, etc.) y solo escribimos lo nuevo. Es la misma relación que tienen tus Blueprints con las clases C++.

**3. Puntero (`*`).** Un puntero no ES el objeto — es la **dirección donde vive** el objeto, como la dirección de una casa en un papelito. `UAnimSequence*` se lee "puntero a una animación". ¿Por qué usarlos? Porque copiar el papelito es barato y copiar la casa entera es carísimo. El peligro clásico: un papelito sin dirección escrita (`nullptr` — el "Accessed None" que ya viste en Blueprints es exactamente esto). En Unreal moderno se envuelven en `TObjectPtr<>`, que es lo mismo con protecciones extra.

**4. `#include`.** C++ no conoce nada por defecto. `#include "algo.h"` significa "pega aquí las declaraciones de ese archivo para que yo pueda usarlas". Es como importar módulos.

**5. Tipos.** En C++ toda variable declara su tipo por adelantado y no puede cambiar: `bool` (verdadero/falso), `float` (número decimal), `FString` (texto, versión Unreal), `TArray<FString>` (lista de textos), `TMap<A, B>` (diccionario: buscas por A y te da B).

**6. Funciones.** `bool PlayAnimationByName(const FString& AnimName)` se lee de fuera hacia adentro: devuelve un `bool` (¿funcionó?), se llama `PlayAnimationByName`, y recibe un texto llamado `AnimName`. El `const ... &` del parámetro es una optimización: "préstame el texto para leerlo, sin copiarlo ni modificarlo".

**7. `public` / `protected` / `private`.** Controlan quién puede tocar cada cosa: `public` = cualquiera; `protected` = esta clase y sus hijas (¡los Blueprints hijos cuentan!); `private` = solo esta clase. Es diseño defensivo: lo que no expones, nadie te lo puede romper.

**8. Los macros de Unreal (las palabras EN MAYÚSCULAS).** `UCLASS()`, `UPROPERTY()`, `UFUNCTION()`, `GENERATED_BODY()` no son C++ estándar — son marcas para el *Unreal Header Tool*, un programa que lee tus headers antes de compilar y genera código extra (los archivos `.generated.h`). Son las que hacen la magia de que tu C++ aparezca en Blueprints, en el editor, etc. Regla mental: **el macro de arriba le cuenta a Unreal sobre la línea de abajo**.

**Convención de prefijos de Unreal** (te dice qué es cada cosa con solo ver el nombre):

| Prefijo | Significa | Ejemplos |
|---|---|---|
| `A` | Clase de Actor (algo colocable en el nivel) | `AActor`, `AAnimPreviewActor` |
| `U` | Clase de UObject (assets, componentes, widgets) | `UAnimSequence`, `UUserWidget` |
| `F` | Struct/tipo simple (texto, vector, datos) | `FString`, `FAssetData` |
| `T` | Plantilla/contenedor (lista de, mapa de…) | `TArray`, `TMap`, `TObjectPtr` |
| `E` | Enum (opción entre valores fijos) | `ESelectInfo` |
| `b` | Variable booleana | `bLoop`, `bRecursive` |

---

## Archivo 1: `DevJam_01.Build.cs` — la receta de compilación

Este ni siquiera es C++ — es C# y no forma parte del juego. Es la **receta** que UnrealBuildTool lee para saber cómo compilar tu módulo.

```csharp
public class DevJam_01 : ModuleRules
```
La clase DEBE llamarse igual que tu módulo (ya viviste en carne propia el `RulesError` cuando no coincidía).

```csharp
PublicDependencyModuleNames.AddRange(new string[] {
    "Core", "CoreUObject", "Engine", "InputCore", "UMG"
});
```
La lista de **módulos del motor que tu código usa**. Unreal está partido en cientos de módulos y solo enlazas los que necesitas: `Core`/`CoreUObject`/`Engine` son el paquete básico (todo proyecto los lleva), y `UMG` es el sistema de interfaces — lo agregamos nosotros porque `AnimSelectorWidget` usa widgets. Si usas algo de un módulo que no está en esta lista, el error es un "unresolved external symbol" al compilar — ahora ya sabes qué significa: falta declararle la dependencia.

---

## Archivo 2: `AnimPreviewActor.h` — QUÉ es el actor del maniquí

Recuerda: el `.h` es el índice del libro; el `.cpp` son los capítulos.

```cpp
#pragma once
```
"Si me incluyen dos veces, cuenta solo una". Protección estándar, va en todo header, no pienses más en ella.

```cpp
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AnimPreviewActor.generated.h"
```
Los básicos de Unreal, la definición de `AActor` (necesaria porque heredamos de él), y el archivo que genera el Unreal Header Tool (**siempre va al último** — es una regla, y si la rompes hay errores crípticos).

```cpp
class USkeletalMeshComponent;
class UAnimSequence;
```
**Forward declarations** ("declaraciones adelantadas"): le decimos al compilador "estas clases existen, confía" sin incluir sus headers completos. ¿Por qué? Velocidad de compilación. En el `.h` solo usamos *punteros* a estas clases (papelitos con direcciones), y para un papelito no necesitas saber cómo es la casa por dentro. El include completo va en el `.cpp`, donde sí las usamos de verdad. Es una buena práctica que verás en todo código Unreal profesional.

```cpp
UCLASS()
class DEVJAM_01_API AAnimPreviewActor : public AActor
{
    GENERATED_BODY()
```
Tres cosas: `UCLASS()` registra la clase en el sistema de Unreal (sin esto no puedes hacer Blueprints hijos ni verla en el editor). `DEVJAM_01_API` marca la clase como "visible fuera de este módulo" — es un tecnicismo de Windows, cópialo y ya. `GENERATED_BODY()` es el hueco donde el Header Tool inyecta su código generado; siempre es la primera línea dentro de la clase.

```cpp
public:
    AAnimPreviewActor();
```
El **constructor**: una función especial que se llama al *crear* cada instancia (fíjate: se llama igual que la clase y no declara tipo de retorno). Aquí se arma la estructura del actor — verás qué hace en el `.cpp`.

```cpp
    UFUNCTION(BlueprintCallable, Category = "Animations")
    TArray<FString> GetAnimationNames() const;
```
`UFUNCTION(BlueprintCallable)` = "esta función existe también como nodo de Blueprint". ¡Por eso pudiste usar *Initialize With Actor* y compañía en el Level Blueprint! Sin ese macro, la función sería invisible para Blueprints. `Category` solo agrupa los nodos en el buscador. La función devuelve una lista de textos (`TArray<FString>`) y el `const` del final promete "no modifico nada del actor, solo leo" — el compilador te regaña si rompes la promesa.

```cpp
    UFUNCTION(BlueprintCallable, Category = "Animations")
    bool PlayAnimationByName(const FString& AnimName, bool bLoop = true);
```
El `= true` es un **valor por defecto**: si nadie especifica `bLoop`, vale `true`. Por eso el nodo de Blueprint muestra la casilla ya marcada.

```cpp
protected:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Animations")
    TObjectPtr<USkeletalMeshComponent> PreviewMesh;
```
`UPROPERTY` es a las variables lo que `UFUNCTION` a las funciones: las registra con Unreal. Sus parámetros controlan cómo se ve en el editor: `VisibleAnywhere` = aparece en el panel Details pero no se puede cambiar por cuál componente es (aunque SÍ puedes editar sus propiedades internas — así asignaste `SKM_Quinn` en el Blueprint); `BlueprintReadOnly` = los Blueprints pueden leerla pero no reasignarla. Además `UPROPERTY` tiene un efecto invisible crucial: le dice al *recolector de basura* de Unreal "este objeto está en uso, no lo destruyas". Un puntero a un UObject **sin** UPROPERTY puede quedarse apuntando a memoria destruida — fuente clásica de crashes.

```cpp
    UPROPERTY(EditAnywhere, Category = "Animations")
    FString AnimationsFolder = TEXT("/Game/AnimLibrary");
```
`EditAnywhere` = editable en el panel Details (por eso puedes cambiar la carpeta sin recompilar). `TEXT("...")` envuelve todo texto literal en Unreal — asegura el formato de caracteres correcto en cualquier plataforma; costumbre obligatoria.

```cpp
private:
    void DiscoverAnimations();

    UPROPERTY()
    TMap<FString, TObjectPtr<UAnimSequence>> AnimationsByName;
```
Lo privado: la función de escaneo (nadie de fuera necesita llamarla) y el **diccionario** nombre → animación. `TMap<FString, TObjectPtr<UAnimSequence>>` se lee de adentro hacia afuera: "mapa que asocia un texto con un puntero a animación". Cuando el dropdown pide "MX_Dance", este mapa la encuentra al instante. El `UPROPERTY()` vacío es solo por la protección del recolector de basura.

---

## Archivo 3: `AnimPreviewActor.cpp` — CÓMO funciona

```cpp
#include "AnimPreviewActor.h"
#include "Animation/AnimSequence.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/SkeletalMeshComponent.h"
```
Primero nuestro propio header (siempre), y luego los headers *completos* de las clases que adelantamos en el `.h` — aquí sí las usamos de verdad.

```cpp
AAnimPreviewActor::AAnimPreviewActor()
{
```
El `AAnimPreviewActor::` antes del nombre significa "esta función pertenece a la clase AAnimPreviewActor". Todo el `.cpp` usa este patrón: el `.h` declaró `PlayAnimationByName`, el `.cpp` define `AAnimPreviewActor::PlayAnimationByName`.

```cpp
    PrimaryActorTick.bCanEverTick = false;
```
El *Tick* es la función que Unreal llama **cada frame** (60+ veces por segundo). Nuestro actor no necesita hacer nada por frame, así que lo apagamos — buena costumbre de rendimiento: todo lo que no necesites, apágalo.

```cpp
    PreviewMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("PreviewMesh"));
    SetRootComponent(PreviewMesh);
```
Aquí nace el componente de malla. `CreateDefaultSubobject<X>` es "crea un componente de tipo X como parte de mí" (los `<>` son *plantillas*: la misma función sirve para crear cualquier tipo de componente; tú le dices cuál entre los ángulos). `SetRootComponent` lo hace la raíz del actor: su posición ES la posición del actor. Nota: los componentes SOLO pueden crearse en el constructor.

```cpp
void AAnimPreviewActor::BeginPlay()
{
    Super::BeginPlay();
    DiscoverAnimations();
```
`BeginPlay` es un **evento del ciclo de vida**: Unreal lo llama solo cuando el juego arranca (es el mismo *Event BeginPlay* que usaste en el Level Blueprint — ahora sabes de dónde viene). `Super::BeginPlay()` llama primero a la versión del padre — **siempre** se hace al sobrescribir eventos de Unreal, porque el padre tiene su propia lógica que no debe saltarse. Luego, nuestro escaneo.

```cpp
    if (AnimationsByName.Num() > 0)
    {
        TArray<FString> Names;
        AnimationsByName.GetKeys(Names);
        PlayAnimationByName(Names[0]);
    }
```
Si el escaneo encontró algo (`.Num()` = cuántos elementos hay), saca los nombres y reproduce el primero (`Names[0]` — en C++ las listas empiezan en 0). Por eso el maniquí ya está bailando cuando aparece la UI.

```cpp
void AAnimPreviewActor::DiscoverAnimations()
{
    AnimationsByName.Empty();

    const FAssetRegistryModule& AssetRegistryModule =
        FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry"));
```
Vacía el mapa (por si se llama dos veces) y pide acceso al **Asset Registry**: el índice que Unreal mantiene de todos los assets del proyecto — como el catálogo de una biblioteca: puedes consultar qué libros hay sin abrir ninguno.

```cpp
    TArray<FAssetData> AssetDataList;
    AssetRegistryModule.Get().GetAssetsByPath(
        FName(*AnimationsFolder), AssetDataList, /*bRecursive=*/true);
```
"Dame las fichas de catálogo (`FAssetData` — datos SOBRE el asset, no el asset) de todo lo que hay en `/Game/AnimLibrary`". La lista `AssetDataList` se pasa vacía y la función la llena — patrón muy común en C++: en vez de devolver una lista gigante, te la rellenan. `bRecursive=true` incluye subcarpetas.

```cpp
    for (const FAssetData& AssetData : AssetDataList)
    {
```
Un **bucle for-each**: "para cada ficha en la lista, haz lo siguiente". El `const ... &` otra vez: préstamela para leer, sin copiar.

```cpp
        if (AssetData.AssetClassPath != UAnimSequence::StaticClass()->GetClassPathName())
        {
            continue;
        }
```
Filtro: ¿esta ficha es de una Animation Sequence? Si no (podría ser una textura perdida, un material…), `continue` = "salta al siguiente elemento del bucle".

```cpp
        if (UAnimSequence* Anim = Cast<UAnimSequence>(AssetData.GetAsset()))
        {
            AnimationsByName.Add(Anim->GetName(), Anim);
        }
```
`GetAsset()` carga el asset de verdad a memoria (aquí se abre el libro). `Cast<UAnimSequence>` intenta convertir el resultado al tipo animación — si no lo es, da `nullptr`. El truco del `if` con la asignación adentro: "si el cast funcionó, agrégalo al diccionario" — cast fallido simplemente no entra. Fíjate en `Anim->GetName()`: la **flecha `->`** es como se accede a lo que hay del otro lado de un puntero ("ve a esta dirección y llama GetName").

```cpp
    UE_LOG(LogTemp, Log, TEXT("AnimPreviewActor: %d animaciones encontradas en %s"), ...);
```
Escribe en el **Output Log** del editor (Window → Output Log). `%d` se sustituye por un número y `%s` por un texto. Es tu mejor amigo para depurar: cuando el dropdown salga vacío, este mensaje te dice si el escaneo encontró 0 o 12 animaciones — y eso parte el problema a la mitad.

```cpp
bool AAnimPreviewActor::PlayAnimationByName(const FString& AnimName, bool bLoop)
{
    if (const TObjectPtr<UAnimSequence>* Found = AnimationsByName.Find(AnimName))
    {
        PreviewMesh->PlayAnimation(*Found, bLoop);
        return true;
    }
```
`.Find()` busca en el diccionario: devuelve un puntero a la animación si existe, `nullptr` si no. Mismo patrón if-con-asignación. `PlayAnimation` es la joya: pone el componente en modo "reproduce este asset directo", **sin Animation Blueprint ni máquina de estados** — perfecto para un visor. `return true` = "sí la encontré" (por eso la función es `bool`).

```cpp
    UE_LOG(LogTemp, Warning, TEXT("Animación no encontrada: %s"), *AnimName);
    return false;
```
El camino triste: warning amarillo en el log y `return false`. Detalle curioso: el `*` en `*AnimName` no es puntero aquí — es como `FString` se convierte al formato que `UE_LOG` espera. Mismo símbolo, otro significado según contexto (C++ hace esto; te acostumbras).

---

## Archivo 4: `AnimSelectorWidget.h` — QUÉ es la interfaz

```cpp
UCLASS()
class DEVJAM_01_API UAnimSelectorWidget : public UUserWidget
```
Igual que antes, pero hereda de `UUserWidget` (la base de todo widget UMG) — prefijo `U` porque no es un actor: no se coloca en el nivel, se dibuja en pantalla.

```cpp
    UFUNCTION(BlueprintCallable, Category = "Animations")
    void InitializeWithActor(AAnimPreviewActor* InPreviewActor);
```
El puente widget ↔ actor. Recibe un puntero al actor del maniquí ("aquí está la dirección del maniquí que vas a controlar"). `void` = no devuelve nada. La convención `In` del parámetro (`InPreviewActor`) marca "esto viene de fuera".

```cpp
protected:
    virtual void NativeConstruct() override;
```
`NativeConstruct` es el "BeginPlay de los widgets": Unreal lo llama cuando el widget aparece. Las palabras `virtual` y `override` son el mecanismo de C++ para **sobrescribir** funciones del padre: `override` dice "sé que el padre ya tiene esta función; quiero reemplazar su versión con la mía" — y el compilador verifica que no te hayas equivocado en el nombre.

```cpp
    UFUNCTION()
    void HandleSelectionChanged(FString SelectedItem, ESelectInfo::Type SelectionType);
```
La función que reacciona al dropdown. El `UFUNCTION()` vacío no es decorativo: las funciones que se conectan a *eventos* (delegates) DEBEN estar registradas con Unreal o el enlace falla silenciosamente. `ESelectInfo::Type` es un enum que dice *cómo* se seleccionó (con clic, con teclado, por código).

```cpp
    UPROPERTY(meta = (BindWidget))
    TObjectPtr<UComboBoxString> AnimComboBox;
```
La estrella del archivo. `meta = (BindWidget)` crea el **contrato con el diseñador visual**: "en el WBP hijo habrá un widget llamado EXACTAMENTE `AnimComboBox`, y esta variable se conectará a él automáticamente". Si el nombre no coincide, el Blueprint no compila — ya viviste este error, y ahora conoces al responsable. Es un buen diseño: el error aparece al compilar (temprano y claro) en vez de al ejecutar (tarde y confuso).

```cpp
    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> CurrentAnimText;
```
La variante `Optional`: si existe un TextBlock con ese nombre, se conecta; si no, queda en `nullptr` y no pasa nada. Por eso el texto de la animación actual es opcional en el diseño.

```cpp
private:
    UPROPERTY()
    TObjectPtr<AAnimPreviewActor> PreviewActor;
```
Aquí guardamos la dirección del maniquí que nos pasaron en `InitializeWithActor`. Privada: nadie de fuera tiene por qué tocarla.

---

## Archivo 5: `AnimSelectorWidget.cpp` — CÓMO funciona la interfaz

```cpp
void UAnimSelectorWidget::NativeConstruct()
{
    Super::NativeConstruct();

    if (AnimComboBox)
    {
        AnimComboBox->OnSelectionChanged.AddDynamic(
            this, &UAnimSelectorWidget::HandleSelectionChanged);
    }
}
```
Al aparecer el widget: primero el padre (`Super::`, como siempre), y luego la **suscripción al evento**. `OnSelectionChanged` es un *delegate* — una lista de "avísame cuando pase X". `AddDynamic(this, &...::HandleSelectionChanged)` se lee: "cuando el usuario cambie la selección del combo, llama a MI función HandleSelectionChanged" (`this` = "yo, esta instancia"). Es el mismo patrón que los eventos de Blueprint, en versión C++. El `if (AnimComboBox)` es un chequeo de seguridad: "¿el puntero tiene dirección válida?" — un puntero en un `if` es `true` si no es `nullptr`. Este patrón de verificar-antes-de-usar es LA disciplina número uno en Unreal; cada crash de "Access Violation" que veas en tu vida será alguien que no lo hizo.

```cpp
void UAnimSelectorWidget::InitializeWithActor(AAnimPreviewActor* InPreviewActor)
{
    PreviewActor = InPreviewActor;
    PopulateAnimationList();
}
```
Guarda la dirección del actor y llena la lista. Dos líneas — las funciones cortas y de un solo propósito son señal de código sano.

```cpp
void UAnimSelectorWidget::PopulateAnimationList()
{
    if (!AnimComboBox || !PreviewActor)
    {
        return;
    }
```
Lectura: "si NO hay combo O NO hay actor, me salgo". `!` = "no", `||` = "o". Salirse temprano cuando faltan requisitos (*early return*) evita las pirámides de ifs anidados.

```cpp
    AnimComboBox->ClearOptions();

    for (const FString& Name : PreviewActor->GetAnimationNames())
    {
        AnimComboBox->AddOption(Name);
    }
```
Vacía el dropdown y lo rellena: pide los nombres al actor (¡el que los descubrió con el Asset Registry!) y agrega una opción por cada uno. Este bucle es el momento exacto donde "las animaciones aparecen solas en la lista".

```cpp
void UAnimSelectorWidget::HandleSelectionChanged(FString SelectedItem, ESelectInfo::Type SelectionType)
{
    if (PreviewActor && !SelectedItem.IsEmpty())
    {
        PreviewActor->PlayAnimationByName(SelectedItem, /*bLoop=*/true);

        if (CurrentAnimText)
        {
            CurrentAnimText->SetText(FText::FromString(SelectedItem));
        }
    }
}
```
El clímax del sistema: el usuario elige en el dropdown → el delegate dispara esta función → le pedimos al actor que reproduzca esa animación. `&&` = "y": necesitamos actor válido Y texto no vacío. El `if (CurrentAnimText)` respeta que ese widget era opcional. `FText::FromString` convierte entre los dos tipos de texto de Unreal (`FString` = texto de trabajo, `FText` = texto que se muestra en pantalla, preparado para traducciones).

---

## El viaje completo de un clic (para amarrar todo)

```
1. Usuario elige "MX_Rumba" en el dropdown
2. El ComboBox dispara su delegate OnSelectionChanged
3. → HandleSelectionChanged("MX_Rumba")        [estábamos suscritos desde NativeConstruct]
4. → PreviewActor->PlayAnimationByName(...)     [el widget le habla al actor por su puntero]
5. → AnimationsByName.Find("MX_Rumba")          [búsqueda en el diccionario]
6. → PreviewMesh->PlayAnimation(anim, true)     [el componente reproduce el asset]
7. El maniquí baila rumba 🎉
```

Y el arranque: `BeginPlay` → `DiscoverAnimations` (Asset Registry escanea `/Game/AnimLibrary`) → el Level Blueprint crea el widget → `InitializeWithActor` conecta los dos mundos → `PopulateAnimationList` llena el dropdown.

---

## Glosario rápido (para consultar cuando leas código)

| Cosa | Qué es |
|---|---|
| `::` | "pertenece a" — `AAnimPreviewActor::BeginPlay` = el BeginPlay de esa clase |
| `->` | acceder a algo a través de un puntero |
| `.` | acceder a algo de un objeto directo (no puntero) |
| `&` en parámetro | "préstamelo, no lo copies" |
| `*` en tipo | puntero (dirección de un objeto) |
| `nullptr` | puntero vacío — usarlo sin verificar = crash / Accessed None |
| `const` | promesa de solo-lectura |
| `virtual` / `override` | mecanismo para reemplazar funciones heredadas |
| `Super::` | llamar la versión del padre antes de la tuya |
| `TEXT("...")` | envoltorio obligatorio de textos literales |
| `UE_LOG` | imprimir al Output Log (depuración) |
| `UCLASS/UPROPERTY/UFUNCTION` | registrar clases/variables/funciones con Unreal |
| `GENERATED_BODY()` | hueco para el código autogenerado, primera línea de toda clase U |
| `BindWidget` | contrato: "el diseñador tendrá un widget con este nombre exacto" |
| `AddDynamic` | suscribirse a un evento (delegate) |
| Delegate | lista de funciones a avisar cuando ocurre un evento |
| Asset Registry | el catálogo de todos los assets del proyecto |

---

## Ejercicios para practicar (de más fácil a más difícil)

1. **Cambia el log**: en `DiscoverAnimations`, modifica el texto del `UE_LOG` para que diga algo tuyo. Compila con Live Coding (Ctrl+Alt+F11) y búscalo en el Output Log al dar Play. *Aprendes: el ciclo editar → compilar → ver resultado.*
2. **Reproduce sin loop**: en `HandleSelectionChanged`, cambia el `true` por `false` y observa qué pasa cuando la animación termina. *Aprendes: a leer qué efecto tiene cada parámetro.*
3. **Agrega un contador**: haz que `CurrentAnimText` muestre también cuántas animaciones hay, algo como "MX_Rumba (3 de 12)". Pista: `GetAnimationNames().Num()` y `FString::Printf(TEXT("%s (%d)"), *SelectedItem, Total)`. *Aprendes: formateo de texto y a combinar funciones existentes.*
4. **Nueva función**: agrega al actor una función `UFUNCTION(BlueprintCallable) void PlayRandomAnimation();` que elija una animación al azar (pista: `FMath::RandRange(0, Names.Num() - 1)`), y ponle un botón "Random" al widget en el diseñador con su evento OnClicked en el grafo del WBP. *Aprendes: el ciclo completo — declarar en .h, implementar en .cpp, compilar, usar desde Blueprint.*
