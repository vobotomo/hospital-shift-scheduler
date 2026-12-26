import tempfile
import time
import unittest
from pathlib import Path

from test_solver import med_config, med_solve

import logbook
from fairness import med_penalty
from octopus import HospitalOctopus
from solver import med_build_plan


class TestParallel(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, logbook, "LOG_ROOT", logbook.LOG_ROOT)
        logbook.LOG_ROOT = Path(folder.name)

    def med_start(self, config):
        octopus = HospitalOctopus(config, on_finish=lambda _: None)
        self.addCleanup(octopus.med_stop)
        octopus.med_start()
        return octopus

    def med_run(self, config):
        octopus = self.med_start(config)
        octopus.supervisor.join()
        return octopus

    def test_same_result_for_any_number_of_workers(self):
        config = med_config("vt2", days=3)
        expected = sorted(med_solve(config))
        for workers in (1, 2, 5):
            with self.subTest(workers=workers):
                octopus = self.med_run({**config, "workers": workers})
                self.assertEqual(octopus.outcome, "ALL SCHEDULES FOUND")
                self.assertEqual(octopus.med_found(), len(expected))
                self.assertEqual(sorted(tuple(s) for s in octopus.schedules), expected)

    def test_best_is_the_fairest_of_all(self):
        config = med_config("vt2", days=4)
        plan = med_build_plan(config)
        expected = min(med_penalty(plan, schedule) for schedule in med_solve(config))
        self.assertEqual(self.med_run(config).best[0], expected)

    def test_limit_is_exact_and_without_duplicates(self):
        octopus = self.med_run(med_config("vt2", PEN_GUINE_MODE="LIMIT", mode_value=123))
        self.assertEqual(octopus.outcome, "LIMIT REACHED")
        self.assertEqual(octopus.med_found(), 123)
        self.assertEqual(len({tuple(s) for s in octopus.schedules}), 123)

    def test_limit_higher_than_number_of_schedules(self):
        octopus = self.med_run(med_config("vo1", PEN_GUINE_MODE="LIMIT", mode_value=100))
        self.assertEqual(octopus.outcome, "ALL SCHEDULES FOUND")
        self.assertEqual(octopus.med_found(), 4)

    def test_timeout_stops_the_search(self):
        octopus = self.med_run(med_config("vt2", PEN_GUINE_MODE="TIMEOUT", mode_value=1))
        self.assertEqual(octopus.outcome, "TIMEOUT REACHED")
        self.assertLess(octopus.elapsed, 3)

    def test_no_valid_schedule(self):
        octopus = self.med_run(med_config("r5x"))
        self.assertEqual(octopus.outcome, "NO VALID SCHEDULE EXISTS")

    def test_pause_resume_and_stop(self):
        octopus = self.med_start(med_config("vt2"))
        time.sleep(2)
        octopus.med_pause()
        time.sleep(0.5)
        paused = octopus.med_found()
        time.sleep(1)
        self.assertEqual(octopus.med_found(), paused)
        octopus.med_resume()
        time.sleep(1)
        self.assertGreater(octopus.med_found(), paused)
        octopus.med_stop()
        self.assertEqual(octopus.outcome, "STOPPED BY USER")
        self.assertFalse(any(worker.is_alive() for worker in octopus.workers))

    def test_killed_worker_is_reported_and_logged(self):
        octopus = self.med_start(med_config("vt2"))
        time.sleep(1)
        octopus.workers[0].kill()
        octopus.supervisor.join()
        self.assertEqual(octopus.outcome, "WORKER FAILED, RESULT IS INCOMPLETE")
        events = [event for _, _, event, _ in logbook.med_read_run(octopus.log_folder)]
        self.assertIn("FAILURE", events)

    def test_two_searches_at_once(self):
        first = self.med_start(med_config("vt2", days=4))
        second = self.med_run(med_config("vo1"))
        first.supervisor.join()
        self.assertEqual(second.med_found(), 4)
        self.assertEqual(first.med_found(), len(med_solve(med_config("vt2", days=4))))
        self.assertNotEqual(first.log_folder, second.log_folder)


if __name__ == "__main__":
    unittest.main()