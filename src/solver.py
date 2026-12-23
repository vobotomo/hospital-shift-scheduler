import sys
from collections import namedtuple
from datetime import date, timedelta
from itertools import combinations, islice

from config import med_load_config
from rules import WEEKDAYS, med_check_rule, med_is_allowed

Slot = namedtuple("Slot", "day date weekday week shift count")


def med_build_plan(config):
    start = date.fromisoformat(config["start_date"])
    slots = []
    for day in range(config["days"]):
        current = start + timedelta(days=day)
        week = (day + start.weekday()) // 7 + 1
        for shift in config["shifts"]:
            count = shift["doctors"]
            if current.weekday() >= 5:
                count = shift.get("weekend_doctors", count)
            slots.append(Slot(day, current.isoformat(), WEEKDAYS[current.weekday()],
                              week, shift["name"], count))

    qualifications = {doctor["name"]: doctor["qualifications"] for doctor in config["doctors"]}
    for rule in config["rules"]:
        med_check_rule(rule, qualifications, [shift["name"] for shift in config["shifts"]])
    return {"slots": slots, "qualifications": qualifications, "rules": config["rules"]}


def med_find_schedules(plan, schedule):
    if len(schedule) == len(plan["slots"]):
        yield list(schedule)
        return

    slot = plan["slots"][len(schedule)]
    for team in combinations(plan["qualifications"], slot.count):
        if med_is_allowed(plan, schedule, slot, team):
            schedule.append((slot, team))
            yield from med_find_schedules(plan, schedule)
            schedule.pop()


def med_find_blocked_days(plan):
    rules = [rule for rule in plan["rules"] if rule["type"] != "min_shifts"]
    blocked = []
    for day in sorted({slot.day for slot in plan["slots"]}):
        slots = [slot for slot in plan["slots"] if slot.day == day]
        day_plan = {**plan, "slots": slots, "rules": rules}
        if next(med_find_schedules(day_plan, []), None) is None:
            blocked.append(f"{slots[0].weekday} {slots[0].date}")
    return blocked


if __name__ == "__main__":
    config = med_load_config(sys.argv[1])
    plan = med_build_plan(config)
    limit = config["mode_value"] if config["PEN_GUINE_MODE"] == "LIMIT" else None
    blocked = med_find_blocked_days(plan)
    if blocked:
        print("No valid schedule, these days cannot be staffed:", ", ".join(blocked))
    else:
        found = 0
        for result in islice(med_find_schedules(plan, []), limit):
            found += 1
            if found <= 3:
                print(f"--- Schedule {found} ---")
                for slot, team in result:
                    print(slot.date, slot.weekday, slot.shift, ", ".join(team))
        print("Found:", found)