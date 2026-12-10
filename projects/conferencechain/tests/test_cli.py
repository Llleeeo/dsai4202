"""Exercise the actual command-line entry point and persisted state across processes."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from conference.network import LocalNetwork


class CLITests(unittest.TestCase):
    def test_interactive_menu_workflow_recovers_from_password_error_and_reopens(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            data = directory / "network.json"
            wallet = directory / "alice.pem"
            actions = [
                "1", "Alice", "alice@example.edu", str(wallet), "menu-pass", "menu-pass",
                "6", "3",
                "2", "", "S1", "wrong-password",
                "2", "", "S1", "menu-pass", "3",
                "4", "1", "5", "S1", "8", "0",
            ]
            result = subprocess.run(
                [sys.executable, "-m", "conference", "--data", str(data), "menu"],
                input="\n".join(actions) + "\n", capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Action failed:", result.stdout)
            self.assertIn("Confirmed sessions: S1", result.stdout)
            self.assertIn("Confirmed participants in S1: 1", result.stdout)
            self.assertIn("PASS: all 3 nodes validate and agree", result.stdout)
            network = LocalNetwork.load(data)
            self.assertEqual(network.nodes[0].attendees_for("S1")[0]["name"], "Alice")
            saved = data.read_bytes()
            reopened = subprocess.run(
                [sys.executable, "-m", "conference", "--data", str(data), "menu"],
                input="4\n1\n0\n", capture_output=True, text=True,
            )
            self.assertEqual(reopened.returncode, 0, reopened.stdout + reopened.stderr)
            self.assertIn("Loaded existing network", reopened.stdout)
            self.assertIn("Confirmed sessions: S1", reopened.stdout)
            self.assertEqual(saved, data.read_bytes())

    def test_interactive_menu_invalid_selection_and_end_of_input_exit_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-m", "conference", "--data",
                 str(Path(directory) / "network.json"), "menu"],
                input="99\n", capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Choose a number from 0 to 10", result.stdout)
            self.assertIn("Exited.", result.stdout)

    def test_manual_workflow_and_failed_commands_preserve_saved_chain(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            data = directory / "network.json"
            wallet = directory / "alice.pem"

            def command(*args, stdin=None, expected=0):
                result = subprocess.run(
                    [sys.executable, "-m", "conference", "--data", str(data), *args],
                    input=stdin, capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                return json.loads(result.stdout) if expected == 0 else result.stderr

            command("init", "--difficulty", "3")
            result = command("wallet", "--out", str(wallet),
                             stdin="cli-test-pass\ncli-test-pass\n")
            identity = result["attendee_id"]
            command("register", "--wallet", str(wallet), "--name", "Alice",
                    "--email", "alice@example.edu", stdin="cli-test-pass\n")
            command("mine")
            command("checkin", "--wallet", str(wallet), "--session", "S1",
                    stdin="cli-test-pass\n")
            self.assertEqual(command("sessions", "--attendee", identity)["sessions"], [])
            command("mine", "--node", "2")
            self.assertEqual(command("sessions", "--attendee", identity)["sessions"], ["S1"])
            self.assertEqual(command("attendees", "--session", "S1")["attendees"][0]["name"], "Alice")
            self.assertTrue(command("validate")["valid"])
            saved = data.read_bytes()
            command("checkin", "--wallet", str(wallet), "--session", "S1",
                    stdin="cli-test-pass\n", expected=1)
            command("checkin", "--wallet", str(wallet), "--session", "S2",
                    stdin="incorrect-password\n", expected=1)
            command("init", expected=1)
            malformed = directory / "bad.json"
            malformed.write_text('{"payload": []}', encoding="utf-8")
            command("submit", "--file", str(malformed), expected=1)
            self.assertEqual(data.read_bytes(), saved)


if __name__ == "__main__":
    unittest.main()
