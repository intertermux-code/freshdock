import os
import subprocess
import sys
import tempfile
import unittest

from freshdock.db import Database


REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


class TestBrokenPipe(unittest.TestCase):
    """Piping large output to a consumer that closes early must exit quietly:
    no traceback, no 'Exception ignored' shutdown noise, non-zero status."""

    def _seed(self, db_path, rows=1500):
        db = Database(db_path)
        digest = "sha256:" + "a" * 64
        try:
            for i in range(rows):
                db.watch(
                    container=f"web-{i:04d}-service",
                    image="example/img:latest",
                    last_digest=digest,
                )
        finally:
            db.close()

    def _run_into_early_close(self, argv):
        proc = subprocess.Popen(
            [sys.executable, "-m", "freshdock"] + argv,
            cwd=REPO_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            # Read only a little, then close the pipe like `| head -c 64`.
            proc.stdout.read(64)
            proc.stdout.close()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                self.fail("freshdock hung on a closed stdout pipe")
            stderr = proc.stderr.read().decode("utf-8", "replace")
            proc.stderr.close()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        return proc.returncode, stderr

    def test_list_large_output_early_close_exits_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "freshdock.db")
            self._seed(db_path)
            code, stderr = self._run_into_early_close(["list", "--db", db_path])
        self.assertNotEqual(code, 0, "expected a non-zero exit on broken pipe")
        self.assertNotIn("BrokenPipeError", stderr)
        self.assertNotIn("Traceback", stderr)
        self.assertNotIn("Exception ignored", stderr)

    def test_history_large_output_early_close_exits_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "freshdock.db")
            db = Database(db_path)
            try:
                for i in range(1500):
                    db.record_history(container=f"web-{i:04d}-service",
                                      status="ok", details={"digest": "a" * 64})
            finally:
                db.close()
            code, stderr = self._run_into_early_close(
                ["history", "--limit", "1500", "--db", db_path]
            )
        self.assertNotEqual(code, 0, "expected a non-zero exit on broken pipe")
        self.assertNotIn("BrokenPipeError", stderr)
        self.assertNotIn("Traceback", stderr)
        self.assertNotIn("Exception ignored", stderr)


if __name__ == "__main__":
    unittest.main()
