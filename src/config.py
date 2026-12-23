import json

ALLOWED_MODES = ("ALL", "LIMIT", "TIMEOUT")


def med_load_config(path):
    with open(path, encoding="utf-8") as file:
        config = json.load(file)

    mode = config["PEN_GUINE_MODE"]
    if mode not in ALLOWED_MODES:
        raise ValueError(f"PEN_GUINE_MODE must be one of {ALLOWED_MODES}, got {mode}")

    if mode != "ALL" and (config["mode_value"] is None or config["mode_value"] <= 0):
        raise ValueError(f"mode_value must be greater than 0 in mode {mode}")

    if config["days"] < 1 or config["workers"] < 1:
        raise ValueError("days and workers must be at least 1")

    return config


if __name__ == "__main__":
    print(med_load_config("config/vo1.json"))