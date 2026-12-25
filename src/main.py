import sys
from multiprocessing import freeze_support

from config import med_check_config, med_load_config
from display import dem_show_status, med_show_schedule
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
    if command == "help":
        print(HELP)
    elif command == "load":
        loaded = HospitalOctopus(med_load_config(" ".join(args)), med_on_finish)
        if octopus:
            octopus.med_stop()
        print("Configuration loaded, type start")
        return loaded
    elif octopus is None:
        raise ValueError("Load a configuration first: load config/vo1.json")
    elif command == "mode":
        value = int(args[1]) if len(args) > 1 else None
        return med_change_config(octopus, {"PEN_GUINE_MODE": args[0].upper(), "mode_value": value})
    elif command == "workers":
        return med_change_config(octopus, {"workers": int(args[0])})
    elif command == "start":
        octopus.med_start()
    elif command == "status":
        dem_show_status(octopus)
    elif command == "pause":
        octopus.med_pause()
    elif command == "resume":
        octopus.med_resume()
    elif command == "restart":
        octopus.med_restart()
    elif command == "stop":
        octopus.med_stop()
    elif command == "show":
        med_show_schedule(octopus, int(args[0]))
    else:
        raise ValueError(f"Unknown command: {command}, type help")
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
        except IndexError:
            print("Error: this command needs a value, type help")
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