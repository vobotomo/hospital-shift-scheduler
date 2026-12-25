import sys
import time
from multiprocessing import Array, Event, Process, Queue, Value
from queue import Empty
from threading import Thread

from config import med_load_config
from solver import med_build_plan, med_find_blocked_days, med_split_work
from worker import PAUSED, RUNNING, STOPPED, _stethoscope_worker

TASKS_PER_WORKER = 50


class HospitalOctopus:
    def __init__(self, config):
        self.config = config
        self.plan = med_build_plan(config)
        self.workers = []
        self.supervisor = None
        self.schedules = []
        self.elapsed = 0
        self.outcome = "NOT STARTED"

    def med_start(self):
        if self.med_is_running():
            raise RuntimeError("The search is already running")
        self.schedules = []
        self.elapsed = 0
        self.blocked_days = med_find_blocked_days(self.plan)
        count = self.config["workers"]
        self.tasks = [] if self.blocked_days else med_split_work(self.plan, count * TASKS_PER_WORKER)

        # Parallel Hippocrates Protocol
        self.shared = {
            "next_task": Value("Q", 0),                     # lock: every task is taken once
            "nocturnalCounter": Value("Q", 0),              # lock: no found schedule is lost
            "control": Value("i", RUNNING, lock=False),     # RUNNING, PAUSED or STOPPED
            "resume_event": Event(),                        # paused workers sleep here
            "results": Queue(),                             # found schedules for the main process
            "worker_state": Array("i", count, lock=False),  # each worker writes only its own cell
            "worker_task": Array("Q", count, lock=False),
            "worker_done": Array("Q", count, lock=False),
            "worker_found": Array("Q", count, lock=False),
        }
        limit = self.config["mode_value"] if self.config["PEN_GUINE_MODE"] == "LIMIT" else None
        self.workers = [Process(target=_stethoscope_worker, name=f"_stethoscope_worker_{i + 1}",
                                args=(i, self.plan, self.tasks, limit, self.shared), daemon=True)
                        for i in range(count)]
        self.outcome = "RUNNING"
        for worker in self.workers:
            worker.start()
        self.supervisor = Thread(target=self._med_supervise, daemon=True)
        self.supervisor.start()

    def _med_supervise(self):
        timeout = self.config["mode_value"] if self.config["PEN_GUINE_MODE"] == "TIMEOUT" else None
        reason = None
        last = time.monotonic()
        while True:
            alive = any(worker.is_alive() for worker in self.workers)
            try:
                self.schedules.extend(self.shared["results"].get(timeout=0.1))
            except Empty:
                if not alive:
                    break

            now = time.monotonic()
            if self.shared["control"].value != PAUSED:
                self.elapsed += now - last
            last = now

            if reason is None and any(worker.exitcode for worker in self.workers):
                reason = "WORKER FAILED, RESULT IS INCOMPLETE"
                for worker in self.workers:
                    worker.terminate()
            elif reason is None and timeout is not None and self.elapsed >= timeout and alive:
                reason = "TIMEOUT REACHED"
                self._med_signal_stop()

        if reason is None:
            if sum(self.shared["worker_done"]) == len(self.tasks):
                reason = "ALL SCHEDULES FOUND" if self.med_found() else "NO VALID SCHEDULE EXISTS"
            elif self.shared["control"].value != STOPPED:
                reason = "WORKER FAILED, RESULT IS INCOMPLETE"
            elif self.config["PEN_GUINE_MODE"] == "LIMIT" and \
                    self.med_found() >= self.config["mode_value"]:
                reason = "LIMIT REACHED"
            else:
                reason = "STOPPED BY USER"
        self.outcome = reason

    def _med_signal_stop(self):
        self.shared["control"].value = STOPPED
        self.shared["resume_event"].set()

    def med_is_running(self):
        return self.supervisor is not None and self.supervisor.is_alive()

    def med_found(self):
        return self.shared["nocturnalCounter"].value

    def med_pause(self):
        if self.med_is_running() and self.shared["control"].value == RUNNING:
            self.shared["resume_event"].clear()
            self.shared["control"].value = PAUSED

    def med_resume(self):
        if self.med_is_running() and self.shared["control"].value == PAUSED:
            self.shared["control"].value = RUNNING
            self.shared["resume_event"].set()

    def med_stop(self):
        if self.med_is_running():
            self._med_signal_stop()
            self.supervisor.join(timeout=3)
            for worker in self.workers:
                if worker.is_alive():
                    worker.terminate()
            self.supervisor.join()

    def med_restart(self):
        self.med_stop()
        self.med_start()


if __name__ == "__main__":
    hospitalOctopus = HospitalOctopus(med_load_config(sys.argv[1]))
    hospitalOctopus.med_start()
    hospitalOctopus.supervisor.join()
    if hospitalOctopus.blocked_days:
        print("These days cannot be staffed:", ", ".join(hospitalOctopus.blocked_days))
    print("Outcome:", hospitalOctopus.outcome)
    print("Found:", hospitalOctopus.med_found())
    print(f"Time: {hospitalOctopus.elapsed:.1f} s")