from rules import med_applies


def med_unmet_preferences(plan, slot, team):
    return sum(1 for rule in plan["rules"] if rule["type"] == "prefer"
               for doctor in rule["doctors"]
               if doctor in team and not med_applies(rule, slot))


def med_count_all_shifts(plan, teams):
    counts = {doctor: 0 for doctor in plan["qualifications"]}
    for team in teams:
        for doctor in team:
            counts[doctor] += 1
    return counts


def med_penalty(plan, teams):
    counts = med_count_all_shifts(plan, teams).values()
    gap = max(counts) - min(counts)
    unmet = sum(med_unmet_preferences(plan, slot, team)
                for slot, team in zip(plan["slots"], teams))
    return gap + unmet


def med_fairest_first(plan, schedule, slot, teams):
    counts = med_count_all_shifts(plan, [team for _, team in schedule])
    return sorted(teams, key=lambda team: sum(counts[doctor] for doctor in team)
                  + med_unmet_preferences(plan, slot, team))