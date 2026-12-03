import tempfile
import unittest
from pathlib import Path

from log_watcher import LogWatcher


class LogWatcherTests(unittest.TestCase):
    def test_reads_only_new_complete_utf8_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            log_path = Path(temp_dir) / "wakfu.log"
            log_path.write_bytes("ancienne ligne\n".encode("utf-8"))
            received = []
            watcher = LogWatcher(str(log_path), received.append)

            watcher.poll()
            self.assertEqual(received, [])

            with log_path.open("ab") as log_file:
                log_file.write(b"nouveau \xc3")
            watcher.poll()
            self.assertEqual(received, [])

            with log_path.open("ab") as log_file:
                log_file.write(b"\xa9 sort\n")
            watcher.poll()
            self.assertEqual(received, ["nouveau é sort"])


if __name__ == "__main__":
    unittest.main()
