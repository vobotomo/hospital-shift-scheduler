import json

ALLOWED_MODES = ("ALL", "LIMIT", "TIMEOUT")
REQUIRED_KEYS = {"PEN_GUINE_MODE", "mode_value", "workers", "start_date", "days",
                 "shifts", "doctors", "rules"}


def med_load_config(path):
    with open(path, encoding="utf-8") as file:
        config = json.load(file)
    med_check_config(config)
    return config


def med_check_config(config):
    missing = REQUIRED_KEYS - config.keys()
    if missing:
        raise ValueError(f"Missing keys in configuration: {', '.join(sorted(missing))}")

    mode = config["PEN_GUINE_MODE"]
    if mode not in ALLOWED_MODES:
        raise ValueError(f"PEN_GUINE_MODE must be one of {ALLOWED_MODES}, got {mode}")

    if mode != "ALL" and (config["mode_value"] is None or config["mode_value"] <= 0):
        raise ValueError(f"mode_value must be greater than 0 in mode {mode}")

    if config["days"] < 1 or config["workers"] < 1:
        raise ValueError("days and workers must be at least 1")

    names = [doctor["name"] for doctor in config["doctors"]]
    if len(names) != len(set(names)):
        raise ValueError("Every doctor must have a unique name")