import contextlib
import io
import os
import tempfile
import unittest

from freshdock import cli
from freshdock.db import Database


class TestHistoryLimit(unittest.TestCase):
    """Oversized --limit values must fail as a usage error without touching the
    store, while valid SQLite int64 values (including 0 and negative) keep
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

    def test_oversized_positive_limit_exits_2_without_db(self):
        code, err, _, files = self._invoke(["history", "--limit", str(10**30)])
        self.assertEqual(code, 2)
        self.assertIn("--limit", err)
        self.assertIn("usage: freshdock history", err)
        self.assertEqual(files, [])

    def test_just_above_int64_max_exits_2(self):
        code, err, _, files = self._invoke(["history", "--limit", str(2**63)])
        self.assertEqual(code, 2)
        self.assertIn("--limit", err)
        self.assertEqual(files, [])

    def test_just_below_int64_min_exits_2(self):
        code, err, _, files = self._invoke(["history", "--limit", str(-(2**63) - 1)])
        self.assertEqual(code, 2)
        self.assertIn("--limit", err)
        self.assertEqual(files, [])

    def test_int64_bounds_and_zero_and_negative_still_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "freshdock.db")
            db = Database(db_path)
            db.record_history(container="c1", status="ok")
            db.record_history(container="c2", status="ok")
            db.close()

            for limit, expected_lines in [
                (0, ["No history"]),
                (-1, 2),
                (-(2**63), 2),
                (2**63 - 1, 2),
            ]:
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    cli.main(["history", "--db", db_path, "--limit", str(limit)])
                self.assertEqual(err.getvalue(), "")
                lines = [ln for ln in out.getvalue().splitlines() if ln]
                if isinstance(expected_lines, list):
                    self.assertEqual(lines, expected_lines)
                else:
                    self.assertEqual(len(lines), expected_lines)


if __name__ == "__main__":
    unittest.main()
