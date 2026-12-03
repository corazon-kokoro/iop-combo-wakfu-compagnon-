from __future__ import annotations

import os
from typing import Callable, Optional


class LogWatcher:
    """Surveille en temps réel un fichier de log WAKFU (mode passif)."""

    def __init__(self, log_path: str = "", on_line: Optional[Callable[[str], None]] = None) -> None:
        self.log_path = log_path
        self.on_line = on_line
        self._position: int = 0
        self._initialized: bool = False
        self._file_identity: Optional[tuple[int, int]] = None
        self._partial_line = b""

    def set_log_path(self, new_path: str) -> None:
        self.log_path = new_path.strip()
        self._initialized = False
        self._position = 0
        self._file_identity = None
        self._partial_line = b""

    def poll(self) -> None:
        if not self.log_path or not os.path.isfile(self.log_path):
            return

        stat = os.stat(self.log_path)
        identity = (stat.st_dev, stat.st_ino)
        if not self._initialized:
            self._position = stat.st_size
            self._initialized = True
            self._file_identity = identity
            return

        if identity != self._file_identity or stat.st_size < self._position:
            self._position = 0
            self._partial_line = b""
            self._file_identity = identity

        if stat.st_size == self._position:
            return

        with open(self.log_path, "rb") as handle:
            handle.seek(self._position)
            chunk = handle.read()
            self._position = handle.tell()

        lines = (self._partial_line + chunk).split(b"\n")
        self._partial_line = lines.pop()
        for line in lines:
            cleaned = line.decode("utf-8", errors="replace").strip()
            if cleaned and self.on_line:
                self.on_line(cleaned)