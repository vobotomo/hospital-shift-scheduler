from solver import med_find_schedules
import signal

from solver import med_find_schedules

RUNNING, PAUSED, STOPPED = 0, 1, 2
STARTING, WORKING, WAITING, FINISHED = 0, 1, 2, 3
BATCH_SIZE = 500
MAX_SAVED = 1000


class StopSearch(Exception):
    pass


def med_take_task(shared, task_count):
    with shared["next_task"].get_lock():
        index = shared["next_task"].value
        if index >= task_count:
            return None
        shared["next_task"].value += 1
        return index


def med_checkpoint(shared, worker_id):
    while shared["control"].value == PAUSED:
        shared["worker_state"][worker_id] = WAITING
        shared["resume_event"].wait()
        shared["worker_state"][worker_id] = WORKING
    if shared["control"].value == STOPPED:
        raise StopSearch


def med_report(shared, worker_id, batch, limit):
    counter = shared["nocturnalCounter"]
    with counter.get_lock():
        before = counter.value
        accepted = len(batch) if limit is None else min(len(batch), limit - before)
        counter.value += accepted

    shared["worker_found"][worker_id] += accepted
    to_save = batch[:min(accepted, max(0, MAX_SAVED - before))]
    if to_save:
        shared["results"].put(to_save)
    if limit is not None and before + accepted >= limit:
        shared["control"].value = STOPPED
    batch.clear()


def _stethoscope_worker(worker_id, plan, tasks, limit, shared):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    shared["worker_state"][worker_id] = WORKING
    batch_size = BATCH_SIZE if limit is None else 1
    batch = []
    try:
        while (index := med_take_task(shared, len(tasks))) is not None:
            shared["worker_task"][worker_id] = index + 1
            for schedule in med_find_schedules(plan, tasks[index],
                                               lambda: med_checkpoint(shared, worker_id)):
                batch.append([team for _, team in schedule])
                if len(batch) >= batch_size:
                    med_report(shared, worker_id, batch, limit)
            med_report(shared, worker_id, batch, limit)
            shared["worker_done"][worker_id] += 1
    except StopSearch:
        med_report(shared, worker_id, batch, limit)
    shared["worker_state"][worker_id] = FINISHED