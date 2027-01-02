import json
import time
from multiprocessing import Array, Event, Process, Queue, Value
from queue import Empty
from threading import Thread

from logbook import med_log, med_new_run
from solver import med_build_plan, med_find_blocked_days, med_split_work
from worker import PAUSED, RUNNING, STOPPED, _stethoscope_worker

TASKS_PER_WORKER = 50
PROGRESS_INTERVAL = 5 #kazdych 5 sekund se do logu zapise prubeh


class HospitalOctopus:
    def __init__(self, config, on_finish):
        self.config = config
        self.on_finish = on_finish  #Funkce, která se zavolá, až výpočet skončí (callback). main.py sem dá tu, co vypíše *** ALL SCHEDULES FOUND ***.
        self.plan = med_build_plan(config)  #Připraví seznam směn a zkontroluje pravidla. Když je v nich překlep, chyba se ukáže už při load.
        self.workers = []   #Seznam procesů, zatím žádné.
        self.supervisor = None  #Vlákno, které bude workery hlídat. Vznikne až při start.
        self.schedules = [] #Nalezené rozpisy, nejvýš 1000. Z nich čte příkaz show.
        self.best = None    #Nejspravedlivější rozpis, zatím není.
        self.elapsed = 0    #self.elapsed = 0
        self.outcome = "NOT STARTED"    #Stav nebo výsledek. Později se změní třeba na RUNNING nebo LIMIT REACHED.

    def med_start(self):
        if self.med_is_running():
            raise RuntimeError("The search is already running")
        self.schedules = [] #vymaze vysledky z minula
        self.best = None    #vymaze vysledky z minula
        self.elapsed = 0    #vymaze vysledky z minula
        self.blocked_days = med_find_blocked_days(self.plan)    #dny, které nejde obsadit, třeba pátek v R5X.
        count = self.config["workers"]  #počet workerů.
        self.tasks = [] #zatím žádné úkoly.
        if not self.blocked_days:
            self.tasks = med_split_work(self.plan, count * TASKS_PER_WORKER)

        self.log_folder = med_new_run() #vytvoří novou složku v logs.
        #Prázdný seznam je v Pythonu False, takže not z něj udělá True
        med_log(self.log_folder, "main", "START", f"{len(self.tasks)} tasks, configuration: "
                + json.dumps(self.config, ensure_ascii=False))  #med_log(...): zapíše počet úkolů a celou konfiguraci. json.dumps ji převede na text, ensure_ascii=False zachová háčky a čárky.

        # Parallel Hippocrates Protocol
        self.shared = { #Value = jedno sdílené číslo, Array = pole čísel. "Q" je velké kladné celé číslo, "i" obyčejné celé.
        #2 ** 63 je obrovské číslo, takže první nalezený rozpis je vždycky lepší. lock=False = bez zámku, a proto rychlejší.
            "next_task": Value("Q", 0),  #Který úkol je na řadě, lock ano
            "nocturnalCounter": Value("Q", 0),  #Kolik rozpisů se našlo, lock yes
            "best_penalty": Value("Q", 2 ** 63),  #Nejlepší body zatím, lock yes
            "control": Value("i", RUNNING, lock=False),  # RUNNING, PAUSED or STOPPED, lock no
            "resume_event": Event(),  #Na něm workeři spí při pauze, lock vlastni
            "results": Queue(),  #Fronta, kterou posílají rozpisy, lock vlastni
            "log_folder": self.log_folder,  # every process writes its own log file
            "worker_state": Array("i", count, lock=False),  #Políčko pro každého workera, pro status, lock ne
            "worker_task": Array("Q", count, lock=False),
            "worker_done": Array("Q", count, lock=False),
            "worker_found": Array("Q", count, lock=False),
        }
        limit = None
        if self.config["PEN_GUINE_MODE"] == "LIMIT":
            limit = self.config["mode_value"]

        self.workers = []
        for i in range(count):
            name = f"_stethoscope_worker_{i + 1}"
            #připraví proces. target je funkce, kterou má spustit, args její parametry. daemon=True znamená, že se při konci hlavního programu ukončí taky.
            worker = Process(target=_stethoscope_worker, name=name, daemon=True,
                             args=(i, name, self.plan, self.tasks, limit, self.shared))
            self.workers.append(worker)

        self.outcome = "RUNNING"
        for worker in self.workers:
            worker.start()  #teprve tady proces opravdu začne běžet.
        self.supervisor = Thread(target=self._med_supervise, daemon=True)
        self.supervisor.start() #vlákno, které sbírá výsledky a hlídá workery. Díky němu se med_start nemusí zdržovat čekáním.
    '''Je to dozorce v hlavním programu. Hlavní vlákno čeká na tvoje příkazy a nemůže zároveň hlídat workery, proto to dělá druhé vlákno.
    
    Pořád dokola, zhruba desetkrát za sekundu, dělá tohle:
    
    Vyzvedne z fronty results nové rozpisy a uloží je.
    Počítá čas výpočtu, pauzu vynechá.
    Každých 5 sekund zapíše průběh do logu.
    Zjistí, jestli některý worker nespadl.
    V režimu TIMEOUT hlídá, jestli nevypršel čas.'''

    def _med_supervise(self):
        timeout = None
        if self.config["PEN_GUINE_MODE"] == "TIMEOUT":
            timeout = self.config["mode_value"]
        reason = None
        last = time.monotonic()
        logged = last
        while True:
            alive = False
            failed = []
            for worker in self.workers:
                if worker.is_alive():
                    alive = True
                elif worker.exitcode != 0:
                    failed.append(worker.name)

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

            if reason is None and failed:
                reason = "WORKER FAILED, RESULT IS INCOMPLETE"
                med_log(self.log_folder, "supervisor", "FAILURE", ", ".join(failed))
                for worker in self.workers:
                    worker.terminate()
            elif reason is None and timeout is not None and self.elapsed >= timeout and alive:
                reason = "TIMEOUT REACHED"
                self._med_signal_stop()

        if reason is None:
            reason = self._med_get_result()
        self.outcome = reason
        self._med_log_progress()
        med_log(self.log_folder, "supervisor", "END", f"{reason}, found {self.med_found()}")
        self.on_finish(self)

    def _med_get_result(self):
        if sum(self.shared["worker_done"]) == len(self.tasks):
            if self.med_found() > 0:
                return "ALL SCHEDULES FOUND"
            return "NO VALID SCHEDULE EXISTS"
        if self.shared["control"].value != STOPPED:
            return "WORKER FAILED, RESULT IS INCOMPLETE"
        if self.config["PEN_GUINE_MODE"] == "LIMIT":
            if self.med_found() >= self.config["mode_value"]:
                return "LIMIT REACHED"
        return "STOPPED BY USER"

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