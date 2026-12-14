"""Tests of the nightly restart's decisions. Nothing is restarted: run as an ordinary user, the script only
works with a stand-in for the restart command, which here just notes how it was called.

Part of the checker tests: .venv/bin/python -m unittest discover -s checker/tests -t .
"""

import os
import plistlib
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "ops"
SCRIPT = HERE / "spot-nightly-restart"
INSTALLER = HERE / "install-nightly-restart.sh"
NOON = 1_800_000_000  # any fixed "now" in seconds
LONG_UP = str(NOON - 86_400)


@unittest.skipIf(os.getuid() == 0, "never run these as root")
class NightlyRestart(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.called = self.dir / "restart-calls"
        stand_in = self.dir / "pretend-shutdown"
        stand_in.write_text(f'#!/bin/sh\necho "$*" >> "{self.called}"\n')
        stand_in.chmod(0o755)
        self.stamp, self.log = self.dir / "stamp", self.dir / "log"
        self.env = {"PATH": "/usr/bin:/bin", "SPOT_TEST_RESTART": str(stand_in),
                    "SPOT_TEST_STAMP": str(self.stamp), "SPOT_TEST_LOG": str(self.log)}

    def run_at(self, clock, *args, day="2026-12-02", booted=LONG_UP):
        env = {**self.env, "SPOT_TEST_NOW": f"{day} {clock} {NOON}", "SPOT_TEST_BOOTED": booted}
        return subprocess.run([str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=20)

    def restarts(self):
        return self.called.read_text().splitlines() if self.called.exists() else []

    def test_restarts_at_one_and_remembers_the_day_first(self):
        done = self.run_at("0100")
        self.assertEqual((done.returncode, self.restarts()), (0, ["-r now"]))
        self.assertEqual(self.stamp.read_text().strip(), "2026-12-02")
        self.assertIn("nightly restart", self.log.read_text())

    def test_only_between_0100_and_0114(self):
        for clock in ("0000", "0059", "0115", "0200", "0800", "0809", "0900", "1300", "1700", "2359"):
            done = self.run_at(clock)
            self.assertEqual((done.returncode, self.restarts()), (0, []), clock)
        self.assertFalse(self.stamp.exists())
        self.run_at("0114")
        self.assertEqual(self.restarts(), ["-r now"])

    def test_never_twice_on_one_day(self):
        # what went wrong before: run again and again inside the same hour
        for clock in ("0100", "0101", "0103", "0110", "0114"):
            self.run_at(clock)
        self.assertEqual(self.restarts(), ["-r now"])
        self.assertIn("already restarted on 2026-12-02", self.log.read_text())
        self.run_at("0100", day="2026-12-03")
        self.assertEqual(self.restarts(), ["-r now"] * 2)

    def test_not_soon_after_a_start_even_without_the_remembered_day(self):
        done = self.run_at("0105", booted=str(NOON - 600))
        self.assertEqual((done.returncode, self.restarts()), (0, []))
        self.assertIn("started 10 minutes ago", done.stdout)

    def test_no_restart_when_the_start_time_is_unreadable(self):
        for unreadable in ("not-a-number", "12 34"):
            done = self.run_at("0100", booted=unreadable)
            self.assertEqual(self.restarts(), [], unreadable)
            self.assertIn("could not be read", done.stdout)

    def test_no_restart_when_the_day_cannot_be_remembered(self):
        self.env["SPOT_TEST_STAMP"] = str(self.dir / "no-such-folder" / "stamp")
        done = self.run_at("0100")
        self.assertEqual((done.returncode, self.restarts()), (1, []))
        self.assertIn("could not be recorded", done.stdout)

    def test_check_changes_nothing(self):
        done = self.run_at("0100", "--check")
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "a scheduled run would restart now"))
        done = self.run_at("1500", "--check")
        self.assertIn("not between 01:00 and 01:14", done.stdout)
        self.assertEqual((self.restarts(), self.stamp.exists(), self.log.exists()), ([], False, False))

    def test_a_wrong_argument_restarts_nothing(self):
        for args in (("--chek",), ("--restart-now", "extra"), ("",), ("--check", "--restart-now")):
            done = self.run_at("0100", *args)
            self.assertEqual((done.returncode, self.restarts()), (2, []), args)

    def test_supervised_test_restart_works_at_any_time_and_keeps_tonight(self):
        done = self.run_at("1830", "--restart-now", booted=str(NOON - 60))
        self.assertEqual((done.returncode, self.restarts()), (0, ["-r now"]))
        self.assertFalse(self.stamp.exists())
        self.assertIn("test restart, asked for by hand", self.log.read_text())

    def test_an_ordinary_user_cannot_restart_by_accident(self):
        done = subprocess.run([str(SCRIPT)], env={"PATH": "/usr/bin:/bin"}, capture_output=True, text=True,
                              timeout=20)
        self.assertEqual(done.returncode, 1)
        self.assertIn("run as root", done.stderr)

    @unittest.skipUnless(sys.platform == "darwin", "reads macOS kern.boottime via sysctl")
    def test_reads_the_real_clock_and_start_time_of_this_mac(self):
        done = subprocess.run([str(SCRIPT), "--check"], env=self.env, capture_output=True, text=True, timeout=20)
        hhmm = int(time.strftime("%H%M"))
        if not 100 <= hhmm <= 114:
            self.assertIn("not between 01:00 and 01:14", done.stdout)
        # a pretend 01:00 with the real start time: the start time must parse and give a plausible uptime
        booted = int(subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True,
                                    check=True).stdout.split("sec = ")[1].split(",")[0])
        env = {**self.env, "SPOT_TEST_NOW": f"2026-12-02 0100 {booted + 5}"}
        done = subprocess.run([str(SCRIPT), "--check"], env=env, capture_output=True, text=True, timeout=20)
        self.assertIn("started 0 minutes ago", done.stdout)
        self.assertEqual(self.restarts(), [])

    def test_launchd_settings_and_installer(self):
        job = plistlib.loads((HERE / "com.spot.nightly-restart.plist").read_bytes())
        self.assertEqual(job["StartCalendarInterval"], {"Hour": 1, "Minute": 0})
        for dangerous in ("RunAtLoad", "StartInterval", "KeepAlive"):
            self.assertNotIn(dangerous, job)
        self.assertEqual(job["ProgramArguments"], ["/Library/Application Support/spot/spot-nightly-restart"])
        for path in (SCRIPT, INSTALLER):
            self.assertEqual(subprocess.run(["/bin/sh", "-n", str(path)]).returncode, 0, path.name)
        done = subprocess.run(["/bin/sh", str(INSTALLER)], capture_output=True, text=True, timeout=20)
        self.assertEqual((done.returncode, done.stderr.strip()), (1, "run this with sudo"))


if __name__ == "__main__":
    unittest.main()
