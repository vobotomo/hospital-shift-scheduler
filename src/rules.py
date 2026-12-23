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
    return sum(1 for s, team in schedule
               if doctor in team and med_same_period(rule, s, slot) and med_applies(rule, s))


def med_unavailable(rule, plan, schedule, slot, team):
    return not any(doctor in team for doctor in rule["doctors"])


def med_max_shifts(rule, plan, schedule, slot, team):
    return all(med_count_shifts(rule, schedule, slot, doctor) < rule["value"]
               for doctor in team if doctor in rule.get("doctors", team))


def med_min_shifts(rule, plan, schedule, slot, team):
    remaining = sum(1 for s in plan["slots"][len(schedule) + 1:]
                    if med_same_period(rule, s, slot) and med_applies(rule, s))
    return all(med_count_shifts(rule, schedule, slot, doctor) + (doctor in team) + remaining
               >= rule["value"] for doctor in rule["doctors"])


def med_forbidden_sequence(rule, plan, schedule, slot, team):
    if slot.shift != rule["then"]:
        return True
    return not any(s.day == slot.day - 1 and s.shift == rule["first"] and doctor in previous
                   for s, previous in schedule
                   for doctor in team if doctor in rule.get("doctors", team))


def med_qualification(rule, plan, schedule, slot, team):
    qualified = sum(1 for doctor in team
                    if rule["qualification"] in plan["qualifications"][doctor])
    return qualified >= rule["value"]


def med_forbidden_together(rule, plan, schedule, slot, team):
    return sum(1 for doctor in rule["doctors"] if doctor in team) <= 1


def med_only_with(rule, plan, schedule, slot, team):
    return (not any(doctor in team for doctor in rule["doctors"])
            or any(partner in team for partner in rule["partners"]))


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

    used_shifts = rule.get("shifts", []) + [rule[key] for key in ("first", "then") if key in rule]
    if (set(rule.get("doctors", []) + rule.get("partners", [])) - set(names)
            or set(rule.get("weekdays", [])) - set(WEEKDAYS)
            or set(used_shifts) - set(shifts)):
        raise ValueError(f"Unknown doctor, weekday or shift in rule: {rule}")


def med_is_allowed(plan, schedule, slot, team):
    return all(RULES[rule["type"]][0](rule, plan, schedule, slot, team)
               for rule in plan["rules"] if med_applies(rule, slot))