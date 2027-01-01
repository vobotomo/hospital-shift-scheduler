import os
import signal
from multiprocessing import parent_process
from threading import Thread

from fairness import med_penalty
from logbook import med_log
from solver import med_find_schedules

RUNNING, PAUSED, STOPPED = 0, 1, 2
STARTING, WORKING, WAITING, FINISHED = 0, 1, 2, 3
BATCH_SIZE = 500
MAX_SAVED = 1000


class StopSearch(Exception):
    pass

#Běží ve vedlejším vlákně každého workera a hlídá, jestli hlavní program ještě žije. Když skončí, ukončí i workera.
def med_exit_with_parent():
    parent_process().join() #parent_process() vrátí rodiče. .join() znamená počkej, dokud neskončí. Vlákno tu většinu času jen spí, takže výpočet nezdržuje.
    os._exit(1) #Sem se dostane, až když rodič skončil. Okamžitě ukončí celý proces workera i s výpočtem. 1 je kód, který znamená „neskončil normálně“, 0 by bylo v pořádku.


def med_take_task(shared, task_count):
    with shared["next_task"].get_lock():
        index = shared["next_task"].value
        if index >= task_count:
            return None             #zamek se zamkne pri return
        shared["next_task"].value += 1      #dalsi worker dostane dalsi ukol
        return index        #cislo ukolu, ktere si vzal


def med_checkpoint(shared, worker_id, name):
    while shared["control"].value == PAUSED:    #Proč while, a ne if? Po probuzení se znovu podívá na povel. Kdybys mezitím dal znovu pause, zase usne.
        shared["worker_state"][worker_id] = WAITING
        med_log(shared["log_folder"], name, "PAUSED")
        shared["resume_event"].wait()   #nevytezuje procesor tak jak cyklus
        shared["worker_state"][worker_id] = WORKING
        med_log(shared["log_folder"], name, "RESUMED")
    if shared["control"].value == STOPPED:
        raise StopSearch

#Zjistí, jestli je v dávce nový nejspravedlivější rozpis
def med_report_best(shared, plan, batch):
    best_teams = None
    best_penalty = None
    for teams in batch:
        penalty = med_penalty(plan, teams)
        if best_penalty is None or penalty < best_penalty:
            best_penalty = penalty
            best_teams = teams
    if best_teams is None:
        return

    with shared["best_penalty"].get_lock():
        if best_penalty >= shared["best_penalty"].value:
            return
        shared["best_penalty"].value = best_penalty
    shared["results"].put(("BEST", (best_penalty, best_teams))) #Pošli hlavnímu procesu zprávu „nový nejlepší“ s body a rozpisem. Už mimo zámek, aby ostatní nečekali déle, než je nutné.

#nahlasi nalezene rozpisy
def med_report(shared, worker_id, plan, batch, limit):
    counter = shared["nocturnalCounter"]
    with counter.get_lock():
        before = counter.value
        accepted = len(batch)
        if limit is not None and before + accepted > limit:         #Kdyby se tím překročil limit, vezmu jen tolik, kolik do něj chybí.
            accepted = limit - before
        counter.value += accepted

    shared["worker_found"][worker_id] += accepted
    schedules = batch[:accepted]
    free_space = MAX_SAVED - before
    if schedules and free_space > 0:
        shared["results"].put(("SAVE", schedules[:free_space]))         #Když mám co poslat a je místo, pošlu je frontou hlavnímu procesu.
    med_report_best(shared, plan, schedules)
    if limit is not None and before + accepted >= limit:
        shared["control"].value = STOPPED
    batch.clear()

#name pro log
def med_run_tasks(worker_id, name, plan, tasks, limit, shared):
    def checkpoint():
        med_checkpoint(shared, worker_id, name) #callback

    batch_size = BATCH_SIZE
    if limit is not None:
        batch_size = 1
    batch = []
    try:
        while True:
            index = med_take_task(shared, len(tasks))
            if index is None:
                break
            found_before = shared["worker_found"][worker_id]
            shared["worker_task"][worker_id] = index + 1    #Zapiš pro status, na kterém úkolu dělám.
            med_log(shared["log_folder"], name, "TASK_START", f"task {index + 1}")

            for schedule in med_find_schedules(plan, tasks[index], checkpoint):
                teams = []
                for slot, team in schedule:
                    teams.append(team)      #Z rozpisu si nech jen týmy, bez směn.
                batch.append(teams)
                if len(batch) >= batch_size:
                    med_report(shared, worker_id, plan, batch, limit)   #Plná dávka → nahlas ji. med_report ji pak vyprázdní.

            med_report(shared, worker_id, plan, batch, limit)   #med_report(shared, worker_id, plan, batch, limit)
            shared["worker_done"][worker_id] += 1   #Přičti si dokončený úkol.
            found = shared["worker_found"][worker_id] - found_before    #found = shared["worker_found"][worker_id] - found_before
            med_log(shared["log_folder"], name, "TASK_DONE", f"task {index + 1}, found {found}")
    except StopSearch:
        med_report(shared, worker_id, plan, batch, limit)   #Nahlas, co je v dávce rozdělané, ať se to neztratí.
        med_log(shared["log_folder"], name, "STOPPED", f"during task {index + 1}")

#Zde novy proces zacina
def _stethoscope_worker(worker_id, name, plan, tasks, limit, shared):
    signal.signal(signal.SIGINT, signal.SIG_IGN)    #osetreni ctrl+c
    Thread(target=med_exit_with_parent, daemon=True).start()    #hlida ukonceni pres spravce uloh
    shared["worker_state"][worker_id] = WORKING
    med_log(shared["log_folder"], name, "START", f"PID {os.getpid()}")  #PID je číslo procesu ve Windows, podle něj ho najdeš ve Správci úloh.
    try:
        med_run_tasks(worker_id, name, plan, tasks, limit, shared)
    except Exception as error:
        med_log(shared["log_folder"], name, "ERROR", repr(error))
        raise
    shared["worker_state"][worker_id] = FINISHED
    med_log(shared["log_folder"], name, "FINISHED", f"found {shared['worker_found'][worker_id]}")

