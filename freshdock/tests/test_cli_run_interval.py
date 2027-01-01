import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

from freshdock import cli


class TestRunInterval(unittest.TestCase):
    """Negative or oversized --interval values must fail as a usage error
    without touching the store, while valid non-negative intervals keep
    working."""

    def _invoke(self, argv):
        previous = os.getcwd()
        tmp = tempfile.mkdtemp()
        os.chdir(tmp)
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = None
                try:
                    cli.main(argv)
                except SystemExit as e:
                    code = e.code
            files = sorted(os.listdir(tmp))
            return code, err.getvalue(), out.getvalue(), files
        finally:
            os.chdir(previous)

    def test_negative_interval_exits_2_without_db(self):
        code, err, _, files = self._invoke(["run", "--interval", "-1"])
        self.assertEqual(code, 2)
        self.assertIn("--interval", err)
        self.assertIn("usage: freshdock run", err)
        self.assertEqual(files, [])

    def test_oversized_interval_exits_2_without_db(self):
        code, err, _, files = self._invoke(["run", "--interval", str(2**31)])
        self.assertEqual(code, 2)
        self.assertIn("--interval", err)
        self.assertIn("usage: freshdock run", err)
        self.assertEqual(files, [])

    def test_huge_interval_exits_2_without_db(self):
        code, err, _, files = self._invoke(["run", "--interval", str(10**20)])
        self.assertEqual(code, 2)
        self.assertIn("--interval", err)
        self.assertIn("usage: freshdock run", err)
        self.assertEqual(files, [])

    def test_zero_and_max_valid_interval_still_work(self):
        from freshdock import updater as updater_module

        seen_intervals = []

        class StubUpdater:
            def __init__(self, db, engine, interval=300, **kwargs):
                seen_intervals.append(interval)

            def run_once(self):
                pass

            def run_forever(self):
                pass

        with mock.patch.object(updater_module, "Updater", StubUpdater):
            with tempfile.TemporaryDirectory() as tmp:
                db_path = os.path.join(tmp, "freshdock.db")
                for interval in (0, 300, 2**31 - 1):
                    out, err = io.StringIO(), io.StringIO()
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        cli.main(["run", "--once", "--db", db_path, "--interval", str(interval)])
                    self.assertEqual(err.getvalue(), "")

        self.assertEqual(seen_intervals, [0, 300, 2**31 - 1])


if __name__ == "__main__":
    unittest.main()
