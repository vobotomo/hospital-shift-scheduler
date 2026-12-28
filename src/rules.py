WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def med_applies(rule, slot):
    return (slot.weekday in rule.get("weekdays", WEEKDAYS)
            and slot.week in rule.get("weeks", [slot.week])
            and slot.shift in rule.get("shifts", [slot.shift])
            and slot.date in rule.get("dates", [slot.date])
            and slot.date not in rule.get("except_dates", []))


def med_same_period(rule, a, b):
    if rule["per"] == "day":
        return a.day == b.day
    if rule["per"] == "week":
        return a.week == b.week
    return True


def med_count_shifts(rule, schedule, slot, doctor):
    count = 0
    for s, team in schedule:
        if doctor in team and med_same_period(rule, s, slot) and med_applies(rule, s):
            count += 1
    return count


def med_unavailable(rule, plan, schedule, slot, team):
    for doctor in rule["doctors"]:
        if doctor in team:
            return False
    return True


def med_max_shifts(rule, plan, schedule, slot, team):
    for doctor in team:
        if doctor in rule.get("doctors", team):
            if med_count_shifts(rule, schedule, slot, doctor) >= rule["value"]:
                return False
    return True


def med_min_shifts(rule, plan, schedule, slot, team):
    remaining = 0
    for s in plan["slots"][len(schedule) + 1:]:
        if med_same_period(rule, s, slot) and med_applies(rule, s):
            remaining += 1

    for doctor in rule["doctors"]:
        possible = med_count_shifts(rule, schedule, slot, doctor) + remaining
        if doctor in team:
            possible += 1
        if possible < rule["value"]:
            return False
    return True


def med_forbidden_sequence(rule, plan, schedule, slot, team):
    if slot.shift != rule["then"]:
        return True
    for s, previous_team in schedule:
        if s.day == slot.day - 1 and s.shift == rule["first"]:
            for doctor in team:
                if doctor in previous_team and doctor in rule.get("doctors", team):
                    return False
    return True


def med_qualification(rule, plan, schedule, slot, team):
    qualified = 0
    for doctor in team:
        if rule["qualification"] in plan["qualifications"][doctor]:
            qualified += 1
    return qualified >= rule["value"]


def med_forbidden_together(rule, plan, schedule, slot, team):
    present = 0
    for doctor in rule["doctors"]:
        if doctor in team:
            present += 1
    return present <= 1


def med_only_with(rule, plan, schedule, slot, team):
    for partner in rule["partners"]:
        if partner in team:
            return True
    for doctor in rule["doctors"]:
        if doctor in team:
            return False
    return True


def med_max_consecutive_days(rule, plan, schedule, slot, team):
    for doctor in team:
        if doctor in rule.get("doctors", team):
            worked_days = {s.day for s, previous in schedule if doctor in previous}
            streak = 1
            while slot.day - streak in worked_days:
                streak += 1
            if streak > rule["value"]:
                return False
    return True


def med_prefer(rule, plan, schedule, slot, team):
    return True


# rule type: (function, required keys)
RULES = {
    "unavailable": (med_unavailable, {"doctors"}),
    "max_shifts": (med_max_shifts, {"value", "per"}),
    "min_shifts": (med_min_shifts, {"value", "per", "doctors"}),
    "forbidden_sequence": (med_forbidden_sequence, {"first", "then"}),
    "qualification": (med_qualification, {"qualification", "value"}),
    "forbidden_together": (med_forbidden_together, {"doctors"}),
    "only_with": (med_only_with, {"doctors", "partners"}),
    "max_consecutive_days": (med_max_consecutive_days, {"value"}),
    "prefer": (med_prefer, {"doctors", "shifts"}),
}
OPTIONAL_KEYS = {"type", "doctors", "weekdays", "weeks", "shifts", "dates", "except_dates"}


def med_check_rule(rule, names, shifts):
    if rule.get("type") not in RULES:
        raise ValueError(f"Unknown rule type: {rule}")
    required = RULES[rule["type"]][1]
    if required - rule.keys() or rule.keys() - required - OPTIONAL_KEYS:
        raise ValueError(f"Missing or unknown key in rule: {rule}")
    if rule.get("per", "day") not in ("day", "week", "period"):
        raise ValueError(f"per must be day, week or period: {rule}")

    used_shifts = list(rule.get("shifts", []))
    if "first" in rule:
        used_shifts.append(rule["first"])
    if "then" in rule:
        used_shifts.append(rule["then"])
    if (set(rule.get("doctors", []) + rule.get("partners", [])) - set(names)
            or set(rule.get("weekdays", [])) - set(WEEKDAYS)
            or set(used_shifts) - set(shifts)):
        raise ValueError(f"Unknown doctor, weekday or shift in rule: {rule}")


def med_is_allowed(plan, schedule, slot, team):
    for rule in plan["rules"]:
        if med_applies(rule, slot):
            check = RULES[rule["type"]][0]
            if not check(rule, plan, schedule, slot, team):
                return False
    return True