import os
from datetime import datetime
from pathlib import Path

LOG_ROOT = Path("logs")


def med_new_run():
    folder = LOG_ROOT / f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}_{os.getpid()}"
    folder.mkdir(parents=True)
    return folder


def med_log(folder, who, event, detail=""):
    line = f"{datetime.now().isoformat(timespec='milliseconds')} | {who} | {event} | {detail}\n"
    with open(folder / f"{who}.log", "a", encoding="utf-8") as file:
        file.write(line)
        file.flush()
        os.fsync(file.fileno())


def med_read_run(folder):
    entries = []
    for path in folder.glob("*.log"):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split(" | ", 3)
            if len(parts) == 4:
                entries.append(parts)
    return sorted(entries)


def med_list_runs():
    return sorted(LOG_ROOT.glob("*_*"), reverse=True)


def med_run_result(entries):
    for _, _, event, detail in entries:
        if event == "END":
            return detail
    return "UNFINISHED (interrupted or still running)"


def med_show_history():
    for number, folder in enumerate(med_list_runs()[:10], start=1):
        print(f"{number:>3}  {folder.name[:19]}  {med_run_result(med_read_run(folder))}")


def med_show_run(number):
    runs = med_list_runs()
    if not 1 <= number <= len(runs):
        raise ValueError(f"Choose a run from 1 to {len(runs)}")
    entries = med_read_run(runs[number - 1])

    print(f"Run {runs[number - 1].name}\nResult: {med_run_result(entries)}\n")
    for who in sorted({entry[1] for entry in entries}):
        own = [entry for entry in entries if entry[1] == who]
        done = sum(1 for entry in own if entry[2] == "TASK_DONE")
        time, _, event, detail = own[-1]
        print(f"{who:<24}{done:>5} tasks done, last: {time[11:]} {event} {detail[:50]}")

    print("\nLast 20 events")
    for time, who, event, detail in entries[-20:]:
        print(f"{time[11:]}  {who:<24}{event:<12}{detail[:70]}")