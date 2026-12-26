from fairness import med_unmet_preferences
from worker import PAUSED

STATE_NAMES = ("STARTING", "WORKING", "PAUSED", "FINISHED")


def dem_worker_state(octopus, index):
    process = octopus.workers[index]
    if process.exitcode:
        return "KILLED"
    return STATE_NAMES[octopus.shared["worker_state"][index]]


def dem_show_workers(octopus):
    shared = octopus.shared
    print(f"{'Worker':<24}{'PID':>8}  {'State':<10}{'Task':>6}{'Done':>6}{'Found':>14}")
    for i, process in enumerate(octopus.workers):
        print(f"{process.name:<24}{process.pid:>8}  {dem_worker_state(octopus, i):<10}"
              f"{shared['worker_task'][i]:>6}{shared['worker_done'][i]:>6}"
              f"{shared['worker_found'][i]:>14,}")


def dem_show_status(octopus):
    config = octopus.config
    print(f"Mode:     {config['PEN_GUINE_MODE']} {config['mode_value'] or ''}")
    if not octopus.workers:
        print("State:    NOT STARTED")
        return

    paused = octopus.med_is_running() and octopus.shared["control"].value == PAUSED
    found = octopus.med_found()
    done = sum(octopus.shared["worker_done"])
    total = len(octopus.tasks)
    print(f"State:    {'PAUSED' if paused else octopus.outcome}")
    print(f"Time:     {octopus.elapsed:.1f} s")
    print(f"Found:    {found:,} schedules ({found / max(octopus.elapsed, 0.1):,.0f} per second)")
    print(f"Progress: {done} of {total} tasks ({100 * done / max(total, 1):.0f} %)")
    dem_show_workers(octopus)


def med_show_schedule(octopus, number):
    if not 1 <= number <= len(octopus.schedules):
        raise ValueError(f"Choose a schedule from 1 to {len(octopus.schedules)}")
    print(f"Schedule {number}")
    med_print_schedule(octopus, octopus.schedules[number - 1])


def med_show_best(octopus):
    if octopus.best is None:
        raise ValueError("No schedule has been found yet")
    penalty, teams = octopus.best
    unmet = sum(med_unmet_preferences(octopus.plan, slot, team)
                for slot, team in zip(octopus.plan["slots"], teams))
    print(f"Fairest of {octopus.med_found():,} found schedules, penalty {penalty} "
          f"(shift difference {penalty - unmet}, unmet preferences {unmet})")
    med_print_schedule(octopus, teams)


def med_print_schedule(octopus, teams):
    slots = octopus.plan["slots"]
    shifts = [shift["name"] for shift in octopus.config["shifts"]]
    width = max(len(", ".join(team)) for team in teams) + 3

    print(f"{'Date':<16}" + "".join(f"{shift:<{width}}" for shift in shifts))
    for i in range(0, len(slots), len(shifts)):
        row = "".join(f"{', '.join(team):<{width}}" for team in teams[i:i + len(shifts)])
        print(f"{slots[i].weekday} {slots[i].date}  {row}")

    print("\nShifts per doctor")
    for doctor in octopus.plan["qualifications"]:
        counts = [sum(1 for slot, team in zip(slots, teams)
                      if slot.shift == shift and doctor in team) for shift in shifts]
        details = ", ".join(f"{count} {shift}" for count, shift in zip(counts, shifts))
        print(f"{doctor:<16}{sum(counts):>3}  ({details})")