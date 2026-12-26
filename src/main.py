import sys
from multiprocessing import freeze_support

from config import med_check_config, med_load_config
from display import dem_show_status, med_show_best, med_show_schedule
from logbook import med_show_history, med_show_run
from octopus import HospitalOctopus

HELP = """Commands:
  load FILE        load a configuration file
  mode ALL | mode LIMIT N | mode TIMEOUT SECONDS
  workers N        set the number of worker processes
  start            start the search
  status           show progress and every worker
  pause / resume   pause or continue the search
  restart          start again from the beginning
  stop             stop the search, keep the results
  show N           show found schedule number N
  best             show the fairest schedule found so far
  history          list the last 10 runs from the log
  history N        show what every process did in run number N
  help             show this list
  quit             end the whole application"""


def med_on_finish(octopus):
    print(f"\n*** {octopus.outcome}: {octopus.med_found():,} schedules "
          f"in {octopus.elapsed:.1f} s ***")
    if octopus.blocked_days:
        print("These days cannot be staffed:", ", ".join(octopus.blocked_days))
    print("> ", end="", flush=True)


def med_change_config(octopus, changes):
    if octopus.med_is_running():
        raise ValueError("Stop the search before changing the settings")
    config = {**octopus.config, **changes}
    med_check_config(config)
    return HospitalOctopus(config, med_on_finish)


def med_execute(octopus, command, args):
    match [command, *args]:
        case ["help"]:
            print(HELP)
        case ["history"]:
            med_show_history()
        case ["history", number]:
            med_show_run(int(number))
        case ["load", *path] if path:
            loaded = HospitalOctopus(med_load_config(" ".join(path)), med_on_finish)
            if octopus:
                octopus.med_stop()
            print("Configuration loaded, type start")
            return loaded
        case _ if octopus is None:
            raise ValueError("Load a configuration first: load config/vo1.json")
        case ["mode", mode]:
            return med_change_config(octopus, {"PEN_GUINE_MODE": mode.upper(), "mode_value": None})
        case ["mode", mode, value]:
            return med_change_config(octopus, {"PEN_GUINE_MODE": mode.upper(),
                                               "mode_value": int(value)})
        case ["workers", count]:
            return med_change_config(octopus, {"workers": int(count)})
        case ["start"]:
            octopus.med_start()
        case ["status"]:
            dem_show_status(octopus)
        case ["pause"]:
            octopus.med_pause()
        case ["resume"]:
            octopus.med_resume()
        case ["restart"]:
            octopus.med_restart()
        case ["stop"]:
            octopus.med_stop()
        case ["show", number]:
            med_show_schedule(octopus, int(number))
        case ["best"]:
            med_show_best(octopus)
        case _:
            raise ValueError("Unknown command or wrong number of values, type help")
    return octopus


def med_main():
    hospitalOctopus = None
    print("Hospital Shift Scheduler, type help to see the commands")
    line = f"load {sys.argv[1]}" if len(sys.argv) > 1 else "help"
    while True:
        try:
            command, *args = line.split() or ["help"]
            if command.lower() == "quit":
                break
            hospitalOctopus = med_execute(hospitalOctopus, command.lower(), args)
        except KeyError as error:
            print(f"Error: missing key {error} in configuration")
        except (OSError, ValueError, TypeError, RuntimeError) as error:
            print(f"Error: {error}")

        try:
            line = input("> ")
        except (EOFError, KeyboardInterrupt):
            break

    if hospitalOctopus:
        hospitalOctopus.med_stop()
    print("Application ended")


if __name__ == "__main__":
    freeze_support()
    med_main()