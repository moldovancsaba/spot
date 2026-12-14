"""Tests of the model-server keeper (script/ollama-serve-guard.sh). Nothing real is touched: launchctl, pgrep,
ps, lsof, sysctl and the server program are stand-ins that only note how they were called.

Part of the checker tests: .venv/bin/python -m unittest discover -s checker/tests -t .
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(os.environ.get("SPOT_GUARD_SCRIPT") or Path(__file__).resolve().parents[2] / "script" / "ollama-serve-guard.sh")
WANT = "OLLAMA_NUM_PARALLEL=1"

STAND_INS = {
    # the session setting lives in the file "session"; every call is noted in "calls"
    "launchctl": '''echo "launchctl $*" >> "$D/calls"
case "$1" in
  getenv) cat "$D/session" 2>/dev/null ;;
  setenv) printf '%s' "$3" > "$D/session" ;;
esac
exit 0''',
    "pgrep": '''[ -f "$D/server_pid" ] && cat "$D/server_pid" && exit 0
exit 1''',
    "ps": '''cat "$D/server_env" 2>/dev/null''',
    "lsof": '''[ -f "$D/port_busy" ] && exit 0
exit 1''',
    "sysctl": '''echo "{ sec = $(cat "$D/boot"), usec = 0 } Wed Dec  2 01:00:18 2026"''',
    "ollama": '''echo "ollama $* parallel=${OLLAMA_NUM_PARALLEL:-} models=${OLLAMA_MODELS:-}" >> "$D/calls"''',
}


class OllamaGuard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        for name, body in STAND_INS.items():
            path = self.bin / name
            path.write_text(f'#!/bin/sh\nD="{self.dir}"\n{body}\n')
            path.chmod(0o755)
        (self.dir / "boot").write_text("1000")
        self.stamp = self.dir / "stamp"
        self.env = {"PATH": f"{self.bin}:/usr/bin:/bin", "SPOT_GUARD_TEST_STAMP": str(self.stamp),
                    "SPOT_GUARD_TEST_OLLAMA": str(self.bin / "ollama")}

    def run_guard(self, *args):
        return subprocess.run(["/bin/bash", str(SCRIPT), *args], env=self.env, capture_output=True, text=True,
                              timeout=20)

    def calls(self, word):
        path = self.dir / "calls"
        return [line for line in (path.read_text().splitlines() if path.exists() else []) if word in line]

    def server(self, with_setting):
        (self.dir / "server_pid").write_text("802\n")
        (self.dir / "server_env").write_text("/Applications/Ollama.app/Contents/Resources/ollama serve HOME=/x "
                                             + (f"{WANT} " if with_setting else "") + "OLLAMA_MODELS=/Users/Shared/Models\n")

    def test_sets_the_session_setting_once(self):
        self.server(with_setting=True)
        self.run_guard()
        self.run_guard()
        self.assertEqual(self.calls("setenv"), ["launchctl setenv OLLAMA_NUM_PARALLEL 1"])

    def test_a_server_with_the_setting_is_left_alone(self):
        self.server(with_setting=True)
        done = self.run_guard()
        self.assertEqual((done.returncode, self.calls("kickstart"), self.calls("ollama serve")), (1, [], []))
        self.assertFalse(self.stamp.exists())

    def test_a_server_without_it_restarts_the_app_only_once_per_start_of_the_mac(self):
        self.server(with_setting=False)
        for _ in range(5):  # the job runs every 30 seconds; the app must not be restarted again and again
            self.run_guard()
        self.assertEqual(len(self.calls("kickstart -k")), 1)
        self.assertIn("com.ollama.ollama", self.calls("kickstart")[0])
        self.assertEqual(self.stamp.read_text().strip(), "1000")
        (self.dir / "boot").write_text("2000")  # the Mac was restarted
        self.run_guard()
        self.run_guard()
        self.assertEqual(len(self.calls("kickstart -k")), 2)

    def test_no_restart_when_it_cannot_be_remembered(self):
        self.server(with_setting=False)
        self.env["SPOT_GUARD_TEST_STAMP"] = str(self.dir / "no-such-folder" / "stamp")
        done = self.run_guard()
        self.assertEqual(self.calls("kickstart"), [])
        self.assertIn("could not record", done.stdout)

    def test_no_restart_when_the_start_time_is_unreadable(self):
        self.server(with_setting=False)
        (self.dir / "boot").write_text("not a number")
        self.run_guard()
        self.assertEqual(self.calls("kickstart"), [])

    def test_starts_the_server_itself_with_the_setting_when_nothing_serves(self):
        done = self.run_guard()
        self.assertEqual(self.calls("ollama serve"), ["ollama serve parallel=1 models=/Users/Shared/Models"])
        self.assertEqual(self.calls("kickstart"), [])
        self.assertIn("starting the server", done.stdout)

    def test_does_nothing_when_something_else_holds_the_port(self):
        (self.dir / "port_busy").write_text("")
        done = self.run_guard()
        self.assertEqual((done.returncode, self.calls("ollama serve"), self.calls("kickstart")), (1, [], []))

    def test_check_changes_nothing_in_any_state(self):
        for prepare in (lambda: None, lambda: self.server(False), lambda: self.server(True)):
            prepare()
            done = self.run_guard("--check")
            self.assertEqual(done.returncode, 1)
            self.assertTrue(done.stdout.strip())
        self.assertEqual((self.calls("setenv"), self.calls("kickstart"), self.calls("ollama serve")), ([], [], []))
        self.assertFalse(self.stamp.exists())
        self.assertFalse((self.dir / "session").exists())


if __name__ == "__main__":
    unittest.main()
