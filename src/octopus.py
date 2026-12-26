import json
import time
from multiprocessing import Array, Event, Process, Queue, Value
from queue import Empty
from threading import Thread

from logbook import med_log, med_new_run
from solver import med_build_plan, med_find_blocked_days, med_split_work
from worker import PAUSED, RUNNING, STOPPED, _stethoscope_worker

TASKS_PER_WORKER = 50
PROGRESS_INTERVAL = 5


class HospitalOctopus:
    def __init__(self, config, on_finish):
        self.config = config
        self.on_finish = on_finish
        self.plan = med_build_plan(config)
        self.workers = []
        self.supervisor = None
        self.schedules = []
        self.best = None
        self.elapsed = 0
        self.outcome = "NOT STARTED"

    def med_start(self):
        if self.med_is_running():
            raise RuntimeError("The search is already running")
        self.schedules = []
        self.best = None
        self.elapsed = 0
        self.blocked_days = med_find_blocked_days(self.plan)
        count = self.config["workers"]
        self.tasks = [] if self.blocked_days else med_split_work(self.plan, count * TASKS_PER_WORKER)

        self.log_folder = med_new_run()
        med_log(self.log_folder, "main", "START", f"{len(self.tasks)} tasks, configuration: "
                + json.dumps(self.config, ensure_ascii=False))

        # Parallel Hippocrates Protocol
        self.shared = {
            "next_task": Value("Q", 0),                     # lock: every task is taken once
            "nocturnalCounter": Value("Q", 0),              # lock: no found schedule is lost
            "best_penalty": Value("Q", 2 ** 63),            # lock: only a fairer schedule is sent
            "control": Value("i", RUNNING, lock=False),     # RUNNING, PAUSED or STOPPED
            "resume_event": Event(),                        # paused workers sleep here
            "results": Queue(),                             # found schedules for the main process
            "log_folder": self.log_folder,                  # every process writes its own log file
            "worker_state": Array("i", count, lock=False),  # each worker writes only its own cell
            "worker_task": Array("Q", count, lock=False),
            "worker_done": Array("Q", count, lock=False),
            "worker_found": Array("Q", count, lock=False),
        }
        limit = self.config["mode_value"] if self.config["PEN_GUINE_MODE"] == "LIMIT" else None
        names = [f"_stethoscope_worker_{i + 1}" for i in range(count)]
        self.workers = [Process(target=_stethoscope_worker, name=name, daemon=True,
                                args=(i, name, self.plan, self.tasks, limit, self.shared))
                        for i, name in enumerate(names)]
        self.outcome = "RUNNING"
        for worker in self.workers:
            worker.start()
        self.supervisor = Thread(target=self._med_supervise, daemon=True)
        self.supervisor.start()

    def _med_supervise(self):
        timeout = self.config["mode_value"] if self.config["PEN_GUINE_MODE"] == "TIMEOUT" else None
        reason = None
        last = logged = time.monotonic()
        while True:
            alive = any(worker.is_alive() for worker in self.workers)
            try:
                kind, data = self.shared["results"].get(timeout=0.1)
                if kind == "SAVE":
                    self.schedules.extend(data)
                elif self.best is None or data[0] < self.best[0]:
                    self.best = data
            except Empty:
                if not alive:
                    break

            now = time.monotonic()
            if self.shared["control"].value != PAUSED:
                self.elapsed += now - last
            last = now
            if now - logged >= PROGRESS_INTERVAL:
                self._med_log_progress()
                logged = now

            if reason is None and any(worker.exitcode for worker in self.workers):
                reason = "WORKER FAILED, RESULT IS INCOMPLETE"
                med_log(self.log_folder, "supervisor", "FAILURE", ", ".join(
                    worker.name for worker in self.workers if worker.exitcode))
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
        self._med_log_progress()
        med_log(self.log_folder, "supervisor", "END", f"{reason}, found {self.med_found()}")
        self.on_finish(self)

    def _med_log_progress(self):
        med_log(self.log_folder, "supervisor", "PROGRESS",
                f"found {self.med_found()}, {sum(self.shared['worker_done'])} of "
                f"{len(self.tasks)} tasks, {self.elapsed:.1f} s")

    def _med_signal_stop(self):
        self.shared["control"].value = STOPPED
        self.shared["resume_event"].set()

    def med_is_running(self):
        return self.supervisor is not None and self.supervisor.is_alive()

    def med_found(self):
        return self.shared["nocturnalCounter"].get_obj().value

    def med_pause(self):
        if self.med_is_running() and self.shared["control"].value == RUNNING:
            self.shared["resume_event"].clear()
            self.shared["control"].value = PAUSED
            med_log(self.log_folder, "main", "PAUSE")

    def med_resume(self):
        if self.med_is_running() and self.shared["control"].value == PAUSED:
            self.shared["control"].value = RUNNING
            self.shared["resume_event"].set()
            med_log(self.log_folder, "main", "RESUME")

    def med_stop(self):
        if self.med_is_running():
            med_log(self.log_folder, "main", "STOP")
            self._med_signal_stop()
            self.supervisor.join(timeout=3)
            for worker in self.workers:
                if worker.is_alive():
                    worker.terminate()
            self.supervisor.join()

    def med_restart(self):
        self.med_stop()
        self.med_start()