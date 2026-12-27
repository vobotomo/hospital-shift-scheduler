# Hospital Shift Scheduler

Dokumentace školního projektu

| | |
|---|---|
| Název projektu | Hospital Shift Scheduler (plánování služeb lékařů) |
| Autor | Tomáš Voborný, třída C4a |
| Kontakt | vobornyt@gmail.com |
| Škola | Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30 |
| Datum vypracování | 27. 12. 2026 |
| Verze | 1.0.0 |

Tento software vznikl jako školní projekt.

## Obsah

1. [Účel aplikace](#1-účel-aplikace)
2. [Požadavky](#2-požadavky)
3. [Architektura](#3-architektura)
4. [Paralelní zpracování](#4-paralelní-zpracování)
5. [Běh aplikace](#5-běh-aplikace)
6. [Konfigurace](#6-konfigurace)
7. [Instalace a spuštění](#7-instalace-a-spuštění)
8. [Ovládání](#8-ovládání)
9. [Záznam činnosti](#9-záznam-činnosti)
10. [Chybové stavy](#10-chybové-stavy)
11. [Testování a validace](#11-testování-a-validace)
12. [Závislosti a rozhraní](#12-závislosti-a-rozhraní)
13. [Právní a licenční informace](#13-právní-a-licenční-informace)
14. [Verze a známá omezení](#14-verze-a-známá-omezení)

## 1. Účel aplikace

Aplikace hledá přípustné rozpisy služeb lékařů v nemocnici. Uživatel popíše směny, lékaře a pravidla v konfiguračním souboru. Aplikace pak paralelně prochází možnosti a vrací jen ty rozpisy, které splňují všechna závazná pravidla. Z nalezených rozpisů umí vybrat ten nejspravedlivější.

Pravidla jsou modelová. Aplikace nekontroluje soulad se zákoníkem práce ani se zdravotnickými předpisy.

## 2. Požadavky

### 2.1 Funkční požadavky

| ID | Požadavek |
|---|---|
| F1 | Načíst popis nemocnice, lékařů, směn a pravidel ze souboru |
| F2 | Najít všechny přípustné rozpisy (režim `ALL`) |
| F3 | Najít nejvýše N různých rozpisů (režim `LIMIT`) |
| F4 | Hledat nejvýše po zadanou dobu (režim `TIMEOUT`) |
| F5 | Nezačít výpočet bez pokynu uživatele |
| F6 | Výpočet pozastavit, obnovit, restartovat a ukončit kdykoli za běhu |
| F7 | Zobrazit stav výpočtu a činnost jednotlivých pracovních procesů |
| F8 | Zobrazit rozpis srozumitelně i pro lékaře |
| F9 | Oznámit, že rozpis neexistuje, a určit den, který nelze obsadit |
| F10 | Zaznamenat činnost procesů tak, aby šla zpětně analyzovat i po pádu |
| F11 | Vybrat nejspravedlivější nalezený rozpis s ohledem na preference |

### 2.2 Nefunkční požadavky

| ID | Požadavek |
|---|---|
| N1 | Výpočet běží fyzicky paralelně na více jádrech procesoru |
| N2 | Žádná část práce se neprovede dvakrát a výpočet se nezablokuje |
| N3 | Nová situace se zadává konfigurací, bez zásahu do kódu |
| N4 | Aplikaci lze spustit bez vývojového prostředí |
| N5 | Lze spustit více instancí najednou |

### 2.3 Případy užití

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart LR
    user["Uživatel"]
    subgraph app["Hospital Shift Scheduler"]
        load(["Načíst konfiguraci"])
        settings(["Změnit režim a počet procesů"])
        run(["Spustit a řídit výpočet"])
        status(["Zobrazit stav"])
        result(["Zobrazit rozpis"])
        best(["Zobrazit nejspravedlivější rozpis"])
        history(["Prohlédnout záznam běhů"])
    end
    user --- load
    user --- settings
    user --- run
    user --- status
    user --- result
    user --- best
    user --- history
```

## 3. Architektura

### 3.1 Moduly

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart TD
    main["main.py<br/>ovládání"] --> config["config.py<br/>načtení a kontrola"]
    main --> display["display.py<br/>výpis stavu a rozpisů"]
    main --> octopus["octopus.py<br/>koordinace procesů"]
    main --> logbook["logbook.py<br/>záznam činnosti"]
    octopus --> worker["worker.py<br/>pracovní proces"]
    octopus --> solver["solver.py<br/>hledání rozpisů"]
    octopus --> logbook
    worker --> solver
    worker --> fairness["fairness.py<br/>hodnocení rozpisů"]
    worker --> logbook
    solver --> fairness
    solver --> rules["rules.py<br/>pravidla"]
    fairness --> rules
    display --> fairness
    display --> worker
```

Šipka znamená „používá“.

| Modul | Odpovědnost |
|---|---|
| `main.py` | Čte příkazy uživatele a volá ostatní moduly |
| `config.py` | Načte JSON a zkontroluje povinné položky |
| `rules.py` | Obsahuje všechna pravidla a kontrolu jejich zápisu |
| `solver.py` | Sestaví seznam směn, hledá rozpisy a dělí práci na úkoly |
| `fairness.py` | Počítá trestné body a řadí týmy podle vytížení |
| `worker.py` | Kód pracovního procesu |
| `octopus.py` | Třída `HospitalOctopus`, spouští a řídí procesy |
| `display.py` | Vypisuje stav (`dem_`) a rozpisy |
| `logbook.py` | Zapisuje a čte záznamy o činnosti |

### 3.2 Třídy

```mermaid
%%{init: {"theme": "neutral"}}%%
classDiagram
    class HospitalOctopus {
        +config
        +plan
        +tasks
        +shared
        +workers
        +supervisor
        +schedules
        +best
        +elapsed
        +outcome
        +med_start()
        +med_pause()
        +med_resume()
        +med_stop()
        +med_restart()
        +med_found()
        +med_is_running()
        -_med_supervise()
        -_med_signal_stop()
        -_med_log_progress()
    }
    class Slot {
        +day
        +date
        +weekday
        +week
        +shift
        +count
    }
    class StopSearch
    class Process
    class Thread
    class Exception
    HospitalOctopus "1" *-- "1..*" Slot : plan
    HospitalOctopus "1" *-- "1..*" Process : workers
    HospitalOctopus "1" *-- "1" Thread : supervisor
    Exception <|-- StopSearch
```

`Slot` je jedna směna, kterou je potřeba obsadit. `StopSearch` je výjimka, kterou pracovní proces opustí rozpracované hledání, když má skončit.

### 3.3 Použité návrhové principy

| Princip | Použití |
|---|---|
| Master/Worker | `HospitalOctopus` rozděluje práci, procesy ji vykonávají |
| Strategy | Každé pravidlo je samostatná funkce se stejnými parametry, slovník `RULES` ji vybírá podle `type` |
| Producer/Consumer | Procesy vkládají výsledky do fronty, vlákno `supervisor` je odebírá |
| Callback | Po skončení výpočtu se zavolá funkce `on_finish` předaná při vytvoření |

### 3.4 Pojmenování

| Název | Význam |
|---|---|
| `med_` | Prefix vlastních funkcí |
| `dem_` | Prefix funkcí pro zobrazení stavu |
| `PEN_GUINE_MODE` | Režim výpočtu |
| `nocturnalCounter` | Počítadlo nalezených rozpisů |
| `_stethoscope_worker` | Prefix pracovních procesů |
| `hospitalOctopus` | Hlavní koordinátor |
| `Parallel Hippocrates Protocol` | Komentář u hlavní synchronizační části v `octopus.py` |

## 4. Paralelní zpracování

### 4.1 Proč procesy

V běžném Pythonu vykonává kód jazyka v jednom procesu vždy jen jedno vlákno najednou (GIL). Vlákna by proto výpočet nezrychlila. Každý proces má vlastní interpret, takže procesy běží skutečně paralelně na různých jádrech.

Vlákna aplikace používá jen tam, kde se převážně čeká: `supervisor` v hlavním procesu a hlídání rodičovského procesu v každém pracovním procesu.

### 4.2 Hledání a rozdělení práce

Rozpis se hledá metodou backtracking. Směny se obsazují jedna po druhé. Jakmile tým poruší pravidlo, celá větev se přeskočí.

Funkce `med_split_work` nejdřív obsadí prvních několik směn všemi přípustnými způsoby. Každý takový začátek je jeden úkol. Úkoly se liší alespoň v jedné obsazené směně, takže se nemohou překrývat a žádný rozpis se nenajde dvakrát. Úkolů se připraví alespoň 50 na proces, pokud jich tolik existuje. Rychlejší procesy tak berou další práci a nečekají na pomalejší.

### 4.3 Sdílené objekty

| Objekt | Typ | Účel | Zámek |
|---|---|---|---|
| `next_task` | `Value` | Číslo dalšího volného úkolu | Ano, úkol si vezme právě jeden proces |
| `nocturnalCounter` | `Value` | Počet nalezených rozpisů | Ano, žádný přírůstek se neztratí a limit N je přesný |
| `best_penalty` | `Value` | Nejnižší dosažený počet trestných bodů | Ano, posílá se jen lepší rozpis |
| `control` | `Value` | Povel: běž, pozastav, skonči | Ne, čte se velmi často a stačí jedno číslo |
| `resume_event` | `Event` | Uspání procesů během pauzy | Vlastní synchronizace |
| `results` | `Queue` | Předání rozpisů hlavnímu procesu | Vlastní synchronizace |
| `worker_state`, `worker_task`, `worker_done`, `worker_found` | `Array` | Stav procesů pro výpis | Ne, každý proces zapisuje jen do své buňky |

### 4.4 Jak se předchází problémům

| Problém | Řešení |
|---|---|
| Dvojí výpočet | Úkoly se nepřekrývají a číslo úkolu se přiděluje pod zámkem |
| Uváznutí (deadlock) | Proces nikdy nedrží dva z těchto zámků současně |
| Zdržování na zámku | Počítadlo se zvyšuje po dávkách 500 rozpisů, v režimu `LIMIT` po jednom |
| Zatížení procesoru při pauze | Procesy spí na `resume_event` |
| Pád pracovního procesu | `supervisor` ho zjistí, ukončí ostatní a označí výsledek jako neúplný |
| Násilné ukončení hlavního procesu | Pracovní procesy to zjistí a ukončí se také |
| Zaplnění paměti | Ukládá se prvních 1000 rozpisů, ostatní se jen počítají a hodnotí |

### 4.5 Hodnocení spravedlnosti

```
trestné body = (nejvíc služeb jednoho lékaře − nejméně služeb jednoho lékaře)
             + počet služeb proti preferencím
```

Méně bodů je lepší. Hodnotí se každý nalezený rozpis. Při hledání se navíc nejdřív zkoušejí týmy, které zatím sloužily nejméně. Mění se tím jen pořadí, ne množina výsledků.

## 5. Běh aplikace

### 5.1 Stavy výpočtu

```mermaid
%%{init: {"theme": "neutral"}}%%
stateDiagram-v2
    [*] --> Nespuštěno : load
    Nespuštěno --> Běží : start
    Běží --> Pozastaveno : pause
    Pozastaveno --> Běží : resume
    Běží --> Ukončeno : dokončení, limit, čas, stop, chyba
    Pozastaveno --> Ukončeno : stop, chyba
    Ukončeno --> Běží : start
    Ukončeno --> [*] : quit
```

Příkazy `quit` a `restart` lze použít v každém stavu. `restart` běžící nebo pozastavený výpočet ukončí a začne znovu od začátku.

### 5.2 Průběh výpočtu

```mermaid
%%{init: {"theme": "neutral"}}%%
sequenceDiagram
    actor U as Uživatel
    participant M as main
    participant H as hospitalOctopus
    participant S as supervisor
    participant W as _stethoscope_worker
    U->>M: start
    M->>H: med_start()
    H->>H: kontrola neobsaditelných dnů
    H->>H: rozdělení práce na úkoly
    H->>W: spuštění procesů
    H->>S: spuštění vlákna
    H-->>M: návrat, lze zadávat příkazy
    loop dokud zbývají úkoly
        W->>W: vzít číslo úkolu pod zámkem
        W->>W: hledat rozpisy
        W->>W: zvýšit nocturnalCounter
        W-->>S: rozpisy přes frontu results
    end
    W-->>S: konec procesu
    S->>S: určení výsledku a zápis do záznamu
    S-->>U: oznámení o dokončení
```

### 5.3 Pozastavení a obnovení

```mermaid
%%{init: {"theme": "neutral"}}%%
sequenceDiagram
    actor U as Uživatel
    participant H as hospitalOctopus
    participant W as _stethoscope_worker
    U->>H: pause
    H->>W: resume_event.clear(), control = PAUSED
    W->>W: med_checkpoint zjistí pauzu a usne
    U->>H: resume
    H->>W: control = RUNNING, resume_event.set()
    W->>W: pokračuje na stejném místě
```

### 5.4 Činnost pracovního procesu

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart TD
    start([Start]) --> take["Vzít další úkol pod zámkem"]
    take --> any{"Zbývá úkol?"}
    any -- ne --> finish([Konec])
    any -- ano --> check["Kontrola povelu"]
    check --> command{"Povel"}
    command -- stop --> report["Nahlásit zbytek dávky"]
    report --> finish
    command -- pauza --> sleep["Čekat na resume_event"]
    sleep --> check
    command -- běž --> search["Obsadit další směnu podle pravidel"]
    search --> found{"Rozpis je úplný?"}
    found -- ano --> batch["Přidat do dávky, plnou dávku nahlásit"]
    found -- ne --> more{"Zbývají možnosti?"}
    batch --> more
    more -- ano --> check
    more -- ne --> done["Nahlásit dávku, úkol hotov"]
    done --> take
```

## 6. Konfigurace

Aplikace importuje konfiguraci ze souboru JSON v kódování UTF-8. Příklady jsou ve složce `config`.

### 6.1 Hlavní položky

Všechny položky jsou povinné.

| Položka | Typ | Přípustné hodnoty |
|---|---|---|
| `PEN_GUINE_MODE` | text | `ALL`, `LIMIT`, `TIMEOUT` |
| `mode_value` | celé číslo nebo `null` | `LIMIT`: počet rozpisů, `TIMEOUT`: počet sekund, obojí větší než 0. `ALL`: `null` |
| `workers` | celé číslo | Počet pracovních procesů, alespoň 1. Doporučený je počet jader procesoru |
| `start_date` | text | První den ve formátu `RRRR-MM-DD` |
| `days` | celé číslo | Počet dnů, alespoň 1 |
| `shifts` | seznam | Směny jednoho dne v pořadí, jak jdou za sebou |
| `doctors` | seznam | Lékaři |
| `rules` | seznam | Pravidla, může být prázdný |

### 6.2 Směny a lékaři

| Objekt | Položka | Povinná | Význam |
|---|---|---|---|
| Směna | `name` | ano | Název, například `day` nebo `night` |
| Směna | `doctors` | ano | Přesný počet lékařů na směně |
| Směna | `weekend_doctors` | ne | Počet lékařů v sobotu a v neděli, jinak platí `doctors` |
| Lékař | `name` | ano | Jedinečné jméno |
| Lékař | `qualifications` | ano | Seznam atestací, může být prázdný |

### 6.3 Pravidla

| `type` | Význam | Povinné položky |
|---|---|---|
| `unavailable` | Lékaři nemohou sloužit | `doctors` |
| `max_shifts` | Nejvyšší počet služeb za období | `value`, `per` |
| `min_shifts` | Nejnižší počet služeb za období | `value`, `per`, `doctors` |
| `forbidden_sequence` | Po směně `first` nesmí následující den přijít směna `then` | `first`, `then` |
| `qualification` | Na směně musí být alespoň `value` lékařů s atestací | `qualification`, `value` |
| `forbidden_together` | Z uvedených lékařů smí být na směně nejvýše jeden | `doctors` |
| `only_with` | Lékaři smějí sloužit jen s někým z `partners` | `doctors`, `partners` |
| `max_consecutive_days` | Nejvyšší počet pracovních dnů za sebou | `value` |
| `prefer` | Nezávazná preference směn, ovlivňuje jen hodnocení | `doctors`, `shifts` |

`per` může být `day`, `week` nebo `period` (celé období).

U každého pravidla lze přidat nepovinné položky, které určují, kdy a pro koho platí:

| Položka | Význam |
|---|---|
| `doctors` | Jen pro uvedené lékaře. Bez ní platí `max_shifts`, `max_consecutive_days` a `forbidden_sequence` pro všechny. Pravidlo `qualification` ji nevyužívá |
| `weekdays` | Jen v uvedené dny: `Mon`, `Tue`, `Wed`, `Thu`, `Fri`, `Sat`, `Sun` |
| `weeks` | Jen v uvedených týdnech. Týden 1 obsahuje `start_date`, další začíná pondělím |
| `shifts` | Jen na uvedených směnách |
| `dates` | Jen v uvedená data |
| `except_dates` | Kromě uvedených dat |

### 6.4 Příklady převodu zadání

| Zadání | Zápis |
|---|---|
| Nejvýše jedna služba denně | `{"type": "max_shifts", "per": "day", "value": 1}` |
| Adam nemůže v pondělí a ve středu | `{"type": "unavailable", "doctors": ["Adam"], "weekdays": ["Mon", "Wed"]}` |
| Cyril může jen v noci | `{"type": "unavailable", "doctors": ["Cyril"], "shifts": ["day"]}` |
| Po noční nesmí následovat denní | `{"type": "forbidden_sequence", "first": "night", "then": "day"}` |
| Adam má druhý týden dovolenou | `{"type": "unavailable", "doctors": ["Adam"], "weeks": [2]}` |
| Eva a Filip spolu jen o víkendu | `{"type": "forbidden_together", "doctors": ["Eva", "Filip"], "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"]}` |
| Hana má každý týden alespoň jednu denní | `{"type": "min_shifts", "doctors": ["Hana"], "per": "week", "value": 1, "shifts": ["day"]}` |

### 6.5 Úplný příklad

```json
{
  "PEN_GUINE_MODE": "ALL",
  "mode_value": null,
  "workers": 4,
  "start_date": "2027-01-04",
  "days": 2,
  "shifts": [
    {"name": "day", "doctors": 1},
    {"name": "night", "doctors": 1}
  ],
  "doctors": [
    {"name": "Adam", "qualifications": []},
    {"name": "Barbora", "qualifications": []}
  ],
  "rules": [
    {"type": "max_shifts", "per": "day", "value": 1}
  ]
}
```

## 7. Instalace a spuštění

### 7.1 Spuštění ze zdrojového kódu

Aplikace potřebuje Python 3.10 nebo novější. Další knihovny se neinstalují.

1. Stáhněte repozitář a otevřete terminál v jeho kořenové složce.
2. Ověřte verzi příkazem `python --version`.
3. Spusťte aplikaci:

```bash
python src/main.py config/vo1.json
```

Cesta ke konfiguraci je nepovinná, soubor lze načíst i později příkazem `load`. Aplikace se spouští z kořenové složky, protože složka `logs` a cesty ke konfiguracím se vztahují k aktuální složce.

### 7.2 Samostatná aplikace pro Windows

Aplikaci lze zabalit do složky s `.exe`, která nepotřebuje nainstalovaný Python. Příkazy se zadávají v PowerShellu v kořenové složce projektu:

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --name HospitalShiftScheduler --distpath bin src/main.py
Copy-Item -Recurse config bin\HospitalShiftScheduler\
```

Aplikace se spouští souborem `bin\HospitalShiftScheduler\HospitalShiftScheduler.exe`. Složka `_internal` musí zůstat vedle něj. Konfigurace se načte příkazem `load config/vo1.json`.

## 8. Ovládání

Příkazy se píší do terminálu a fungují i během výpočtu.

| Příkaz | Význam |
|---|---|
| `load SOUBOR` | Načte konfiguraci. Předchozí výpočet zastaví, jen pokud je nová konfigurace v pořádku |
| `mode ALL` | Nastaví hledání všech rozpisů |
| `mode LIMIT N` | Nastaví hledání nejvýše N rozpisů |
| `mode TIMEOUT X` | Nastaví hledání nejvýše X sekund. Doba pauzy se nepočítá |
| `workers N` | Nastaví počet pracovních procesů |
| `start` | Spustí výpočet |
| `status` | Zobrazí stav výpočtu a všech procesů |
| `pause`, `resume` | Pozastaví a obnoví výpočet |
| `restart` | Spustí výpočet znovu od začátku |
| `stop` | Zastaví výpočet, nalezené rozpisy zůstanou k dispozici |
| `show N` | Zobrazí rozpis číslo N |
| `best` | Zobrazí nejspravedlivější dosud nalezený rozpis |
| `history` | Vypíše posledních 10 běhů |
| `history N` | Zobrazí činnost procesů v běhu číslo N, 1 je nejnovější |
| `help` | Vypíše nápovědu |
| `quit` | Ukončí aplikaci včetně všech procesů |

`mode` a `workers` lze změnit, jen když výpočet neběží. Platí do dalšího načtení konfigurace a soubor nemění.

### Změna zadání během výpočtu

1. Upravte soubor JSON a uložte ho.
2. Zadejte `load` s cestou k souboru.
3. Zadejte `start`.

### Ukázka výstupu

```
Schedule 4
Date            day       night     
Mon 2027-01-04  Barbora   Adam      
Tue 2027-01-05  Barbora   Adam      

Shifts per doctor
Adam              2  (0 day, 2 night)
Barbora           2  (2 day, 0 night)
```

## 9. Záznam činnosti

Každý výpočet má vlastní složku `logs/<datum a čas>_<PID>`. Hlavní vlákno (`main`), vlákno `supervisor` a každý pracovní proces v ní mají svůj soubor, takže na sebe při zápisu nečekají.

Formát řádku:

```
čas | kdo | událost | podrobnosti
2026-12-25T18:28:30.351 | _stethoscope_worker_2 | TASK_START | task 36
```

| Událost | Kdo zapisuje | Význam |
|---|---|---|
| `START` | main, proces | Začátek výpočtu s celou konfigurací, začátek procesu s jeho PID |
| `TASK_START`, `TASK_DONE` | proces | Začátek a konec úkolu, počet nalezených rozpisů |
| `PAUSE`, `RESUME`, `STOP` | main | Příkaz uživatele |
| `PAUSED`, `RESUMED`, `STOPPED` | proces | Reakce procesu |
| `FINISHED` | proces | Konec procesu |
| `ERROR` | proces | Neočekávaná chyba |
| `PROGRESS` | supervisor | Průběžný stav každých 5 sekund |
| `FAILURE` | supervisor | Procesy, které spadly |
| `END` | supervisor | Výsledek výpočtu |

Každý řádek se hned zapisuje na disk (`os.fsync`), takže zůstane čitelný i po náhlém restartu počítače. Pokud v záznamu chybí `END`, výpočet byl přerušen nebo ještě běží a `history` ho označí jako `UNFINISHED`.

## 10. Chybové stavy

Aplikace nepoužívá číselné chybové kódy. Chybu vypíše jako `Error: popis` a dál přijímá příkazy.

| Hlášení | Příčina | Řešení |
|---|---|---|
| `No such file or directory` | Soubor neexistuje nebo aplikace běží z jiné složky | Opravit cestu, spustit z kořenové složky |
| `Illegal trailing comma`, `Expecting ...` | Chybný zápis JSON | Opravit místo podle uvedeného řádku a sloupce |
| `Missing keys in configuration` | Chybí povinná položka | Doplnit vypsané položky |
| `PEN_GUINE_MODE must be one of` | Neznámý režim | Použít `ALL`, `LIMIT` nebo `TIMEOUT` |
| `mode_value must be greater than 0` | Chybí hodnota pro `LIMIT` nebo `TIMEOUT` | Zadat kladné číslo |
| `days and workers must be at least 1` | Hodnota menší než 1 | Zadat alespoň 1 |
| `Every doctor must have a unique name` | Dva lékaři se stejným jménem | Jména rozlišit |
| `Unknown rule type` | Překlep v `type` | Použít typ z kapitoly 6.3 |
| `Missing or unknown key in rule` | Chybějící nebo neznámá položka pravidla | Opravit podle kapitoly 6.3 |
| `Unknown doctor, weekday or shift in rule` | Pravidlo odkazuje na neexistující jméno, den nebo směnu | Opravit překlep |
| `Load a configuration first` | Příkaz vyžaduje načtenou konfiguraci | Použít `load` |
| `The search is already running` | `start` během výpočtu | Použít `restart` |
| `Stop the search before changing the settings` | `mode` nebo `workers` během výpočtu | Nejdřív `stop` |
| `Choose a schedule from 1 to N` | Rozpis s tímto číslem není uložen | Zadat číslo z rozsahu |

Výpočet může skončit těmito výsledky:

| Výsledek | Význam |
|---|---|
| `ALL SCHEDULES FOUND` | Prohledáno vše, výsledek je úplný |
| `LIMIT REACHED` | Nalezen zadaný počet |
| `TIMEOUT REACHED` | Vypršel čas, výsledek nemusí být úplný |
| `STOPPED BY USER` | Zastaveno uživatelem, výsledek nemusí být úplný |
| `NO VALID SCHEDULE EXISTS` | Prohledáno vše, žádný rozpis neexistuje |
| `WORKER FAILED, RESULT IS INCOMPLETE` | Spadl pracovní proces. Příčinu lze hledat v `history`, výpočet spustit znovu |

## 11. Testování a validace

### 11.1 Automatické testy

```bash
python -m unittest discover -s test -v
```

| Soubor | Počet | Co ověřuje |
|---|---|---|
| `test/test_solver.py` | 12 | Ukázky ze zadání, pravidla, odmítnutí chybných vstupů, nepřekrývání úkolů, trestné body |
| `test/test_parallel.py` | 9 | Shodu výsledků pro 1, 2 a 5 procesů, všechny režimy, pauzu, zastavení, pád procesu, dva výpočty najednou |

Výsledek: všech 21 testů prošlo.

### 11.2 Správnost a úplnost

- **VO1:** výsledek se shoduje se čtyřmi rozpisy sestavenými ručně. Každý den má dvě možnosti, tedy 2 × 2 = 4.
- **VT2, první 3 dny:** výsledek se shoduje s nezávislým testem, který vyzkouší všech 5⁶ = 15 625 obsazení a porovná je s podmínkami zapsanými přímo v testu.
- **VT2, celý týden:** aplikace našla 4 066 278 rozpisů. Stejný počet vyšel jednorázovým nezávislým výpočtem pomocí dynamického programování, který rozpisy nevypisuje, jen počítá.

### 11.3 Ukázky ze zadání

| Ukázka | Soubor | Výsledek |
|---|---|---|
| VO1 | `config/vo1.json` | 4 rozpisy |
| VT2 | `config/vt2.json` | 4 066 278 rozpisů |
| VU3 | `config/vu3.json` | 10 různých rozpisů |
| O4V | `config/o4v.json` | 1 rozpis, 6 trestných bodů |
| R5X | `config/r5x.json` | Rozpis neexistuje, nelze obsadit pátek 8. 1. 2027 |

U O4V je 6 bodů nejlepší možný výsledek. Za čtyři týdny je potřeba 132 služeb a David smí mít nejvýše 8. Na zbylých devět lékařů připadá alespoň 124 služeb, takže někdo z nich jich musí mít nejméně 14 a rozdíl nemůže být menší než 6.

### 11.4 Zrychlení

Úplný výpočet VT2:

| Pracovní procesy | Čas | Zrychlení |
|---|---|---|
| 1 | 188 s | 1,0× |
| 2 | 100 s | 1,9× |

Průměr dvou měření na počítači se 2 jádry (Linux, Python 3.13). Zrychlení na jiném počítači závisí na počtu jader a jejich vytížení.

### 11.5 Splnění požadavků

| Požadavek | Stav | Ověření |
|---|---|---|
| F1, F9 | splněno | `test_solver.py` |
| F2, F3, F4 | splněno | `test_parallel.py` |
| F5, F7, F8 | splněno | Ruční kontrola |
| F6 | splněno | `test_parallel.py`, restart ručně |
| F10 | splněno | `test_parallel.py`, ručně násilným ukončením aplikace během výpočtu |
| F11 | splněno | Porovnání s nejlepším ze všech rozpisů v `test_parallel.py` |
| N1 | splněno | Měření v kapitole 11.4 |
| N2 | splněno | `test_tasks_do_not_overlap`, `test_same_result_for_any_number_of_workers` |
| N3 | splněno | Všech pět ukázek řeší stejný kód, liší se jen konfigurací |
| N4 | částečně | Spuštění z terminálu i jako `.exe` ověřeno, na školním PC zatím ne |
| N5 | splněno | `test_two_searches_at_once` |

## 12. Závislosti a rozhraní

| Závislost | Verze | Použití |
|---|---|---|
| Python | 3.10 nebo novější, ověřeno na 3.13 a 3.14 | Běh aplikace |
| PyInstaller | DOPLNIT | Jen pro vytvoření `.exe`, k běhu ze zdrojového kódu není potřeba |

Samotná aplikace používá jen standardní knihovnu Pythonu, žádné knihovny třetích stran ani externí služby. Nepoužívá databázi ani síťovou komunikaci. Procesy spolu komunikují jen v rámci jednoho počítače prostřednictvím modulu `multiprocessing`.

- Dokumentace `multiprocessing`: https://docs.python.org/3/library/multiprocessing.html
- Formát JSON: https://www.rfc-editor.org/rfc/rfc8259
- PyInstaller: https://pyinstaller.org

Vstupem jsou konfigurační soubory JSON (kapitola 6). Aplikace zapisuje jen textové záznamy (kapitola 9), rozpisy zobrazuje v terminálu a do souboru je neexportuje.

## 13. Právní a licenční informace

- Autorem projektu je Tomáš Voborný. Při návrhu, psaní kódu, testů a dokumentace byl použit nástroj AI Claude (Anthropic).
- Projekt slouží ke školnímu hodnocení a není vydán pod veřejnou licencí. Další šíření nebo použití je možné jen se souhlasem autora, pokud zákon nebo školní pravidla nestanoví jinak.
- Python je dostupný pod licencí Python Software Foundation License.
- PyInstaller je dostupný pod licencí GPL 2.0 s výjimkou, která dovoluje šířit vytvořené aplikace pod vlastní licencí.
- Jména lékařů v příkladech jsou smyšlená. Při zadání skutečných osob obsahuje konfigurace i složka `logs` osobní údaje a je nutné s nimi tak zacházet.
- Aplikace není určena pro skutečný provoz nemocnice.

### Etická hlediska

Aplikace hlídá jen pravidla, která uživatel zadá. Bez příslušného pravidla připustí i rozpis, ve kterém lékař slouží denní a noční směnu po sobě nebo mnoho dní bez volna. Pro rozumný rozpis se doporučuje vždy použít `max_shifts` na den, `forbidden_sequence` z noční na denní a `max_consecutive_days`. Pravidla by neměla lékaře znevýhodňovat z důvodů, které nesouvisejí s prací.

## 14. Verze a známá omezení

### 14.1 Verze

| Verze | Datum | Obsah |
|---|---|---|
| 1.0.0 | 27. 12. 2026 | První úplná verze: paralelní hledání, tři režimy, interaktivní ovládání, záznam činnosti, hodnocení spravedlnosti, testy, samostatná aplikace pro Windows |

Podrobná historie změn je v repozitáři Git.

### 14.2 Známá omezení

| Omezení | Důsledek |
|---|---|
| Ukládá se prvních 1000 rozpisů | `show` nezobrazí rozpisy s vyšším číslem, započítané a ohodnocené ale jsou |
| `best` vybírá z nalezených rozpisů | Nejlepší ze všech je zaručeně jen po výsledku `ALL SCHEDULES FOUND` |
| Počet možností roste exponenciálně | U velkých zadání nemusí režim `ALL` skončit v rozumném čase, vhodnější je `LIMIT` nebo `TIMEOUT` |
| Předem se kontrolují jen jednotlivé dny | Pokud zadání nelze splnit kvůli kombinaci více dnů, zjistí se to až prohledáním, které může trvat dlouho |
| `TIMEOUT` začíná až po spuštění procesů | Příprava úkolů před spuštěním se do limitu nepočítá |
| Přerušený výpočet nelze navázat | Po pádu je nutné začít znovu, záznam slouží jen k analýze |
| Záznamy se samy nemažou | Složku `logs` je potřeba občas promazat ručně |
| Více lékařů o víkendu lze určit jen pro sobotu a neděli společně | Jiný počet lékařů v konkrétní den nelze zadat |