# Hospital Shift Scheduler

Aplikace pro plánování služeb lékařů v nemocnici. Paralelně hledá rozpisy, které splňují zadaná pravidla, a umí vybrat ten nejspravedlivější.

Školní projekt, Střední průmyslová škola elektrotechnická, Praha 2, Ječná 30.
Autor: Tomáš Voborný, C4a, vobornyt@gmail.com

## Spuštění

Je potřeba Python 3.10 nebo novější, žádné další knihovny. V kořenové složce projektu:

```bash
python src/main.py config/vo1.json
```

## Základní použití

| Příkaz | Význam |
|---|---|
| `start` | Spustí výpočet |
| `status` | Zobrazí stav výpočtu a procesů |
| `pause`, `resume` | Pozastaví a obnoví výpočet |
| `show 1` | Zobrazí první nalezený rozpis |
| `best` | Zobrazí nejspravedlivější nalezený rozpis |
| `load config/vt2.json` | Načte jinou konfiguraci |
| `help` | Vypíše všechny příkazy |
| `quit` | Ukončí aplikaci |

## Testy

```bash
python -m unittest discover -s test -v
```

## Struktura

| Složka | Obsah |
|---|---|
| `src` | Zdrojový kód |
| `config` | Příklady konfigurací |
| `test` | Automatické testy |
| `doc` | Dokumentace |
| `logs` | Záznamy o činnosti, vznikají za běhu |

Podrobnosti včetně popisu konfigurace jsou v [dokumentaci](doc/documentation.md).
