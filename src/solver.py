from collections import namedtuple
from datetime import date, timedelta
from itertools import combinations

from fairness import med_fairest_first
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


def med_possible_teams(plan, schedule):
    slot = plan["slots"][len(schedule)]
    teams = combinations(plan["qualifications"], slot.count)
    for team in med_fairest_first(plan, schedule, slot, teams):
        if med_is_allowed(plan, schedule, slot, team):
            yield slot, team


def med_find_schedules(plan, schedule, checkpoint=lambda: None):
    checkpoint()
    if len(schedule) == len(plan["slots"]):
        yield list(schedule)
        return

    for assignment in med_possible_teams(plan, schedule):
        schedule.append(assignment)
        yield from med_find_schedules(plan, schedule, checkpoint)
        schedule.pop()


def med_split_work(plan, minimum):
    tasks = [[]]
    for _ in plan["slots"]:
        if len(tasks) >= minimum:
            break
        longer_tasks = []
        for task in tasks:
            for assignment in med_possible_teams(plan, task):
                longer_tasks.append(task + [assignment])
        tasks = longer_tasks
    return tasks


def med_find_blocked_days(plan):
    rules = []
    for rule in plan["rules"]:
        if rule["type"] != "min_shifts":
            rules.append(rule)

    slots_by_day = {}
    for slot in plan["slots"]:
        if slot.day not in slots_by_day:
            slots_by_day[slot.day] = []
        slots_by_day[slot.day].append(slot)

    blocked = []
    for slots in slots_by_day.values():
        day_plan = {"slots": slots, "qualifications": plan["qualifications"], "rules": rules}
        first_schedule = next(med_find_schedules(day_plan, []), None)
        if first_schedule is None:
            blocked.append(f"{slots[0].weekday} {slots[0].date}")
    return blocked