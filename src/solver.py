from itertools import combinations

from config import med_load_config


def med_build_slots(config):
    slots = []
    for day in range(config["days"]):
        for shift in config["shifts"]:
            slots.append((day, shift["name"], shift["doctors"]))
    return slots


def med_is_allowed(config, schedule, day, team):
    for rule in config["rules"]:
        if rule["type"] == "max_shifts_per_day":
            for doctor in team:
                worked = sum(1 for d, _, t in schedule if d == day and doctor in t)
                if worked >= rule["value"]:
                    return False
        else:
            raise ValueError(f"Unknown rule type: {rule['type']}")
    return True


def med_find_schedules(config, slots, schedule):
    if len(schedule) == len(slots):
        yield list(schedule)
        return

    day, shift, count = slots[len(schedule)]
    names = [doctor["name"] for doctor in config["doctors"]]
    for team in combinations(names, count):
        if med_is_allowed(config, schedule, day, team):
            schedule.append((day, shift, team))
            yield from med_find_schedules(config, slots, schedule)
            schedule.pop()


if __name__ == "__main__":
    config = med_load_config("config/vo1.json")
    found = 0
    for result in med_find_schedules(config, med_build_slots(config), []):
        found += 1
        print(found, result)
    print("Found:", found)