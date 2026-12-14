"""
watcher.py - Watches the 'incoming' folder for new Excel/CSV files (Watchdog).
"""
import os
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from modules.file_loader import ALLOWED_EXTENSIONS


def is_supported_file(path):
    """True for .csv/.xlsx/.xls files (ignores hidden and Excel temp files)."""
    path = Path(path)
    if path.name.startswith(("~$", ".")):
        return False
    return path.suffix.lower() in ALLOWED_EXTENSIONS


def wait_until_file_is_complete(path, checks=3, interval=1.0, timeout=60):
    """
    A file that is still being copied keeps growing. We treat it as complete when its size
    stays the same for `checks` checks in a row and it can be opened.
    """
    last_size, stable = None, 0
    start = time.time()
    while time.time() - start < timeout:
        try:
            size = os.path.getsize(path)
            with open(path, "rb"):
                pass
        except OSError:
            size = None
        if size is not None and size > 0 and size == last_size:
            stable += 1
            if stable >= checks:
                return True
        else:
            stable = 0
        last_size = size
        time.sleep(interval)
    return False


class _NewFileHandler(FileSystemEventHandler):
    """Watchdog calls these methods when something happens in the folder."""

    def __init__(self, watcher):
        self.watcher = watcher

    def on_created(self, event):
        if not event.is_directory:
            self.watcher.handle_new_file(event.src_path)

    def on_moved(self, event):  # file renamed/moved into the folder
        if not event.is_directory:
            self.watcher.handle_new_file(event.dest_path)


class IncomingWatcher:
    """Keeps a list of complete, unprocessed files found in the incoming folder."""

    def __init__(self, folder, on_new_file=None, check_interval=1.0, stable_checks=3):
        self.folder = Path(folder)
        self.on_new_file = on_new_file          # optional function(path) called for each new file
        self.check_interval = check_interval
        self.stable_checks = stable_checks
        self._observer = None
        self._lock = threading.Lock()
        self._ready = []                        # complete files waiting to be processed
        self._pending = set()                   # files still being copied

    # ----- start / stop
    def start(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        self._observer = Observer()
        self._observer.schedule(_NewFileHandler(self), str(self.folder), recursive=False)
        self._observer.start()
        for existing in self.folder.iterdir():  # files that were already there
            if existing.is_file():
                self.handle_new_file(existing)

    def stop(self):
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None

    @property
    def is_running(self):
        return self._observer is not None and self._observer.is_alive()

    # ----- file handling
    def handle_new_file(self, path):
        path = Path(path)
        if not is_supported_file(path):
            return
        with self._lock:
            if path in self._ready or path in self._pending:
                return
            self._pending.add(path)
        threading.Thread(target=self._wait_and_add, args=(path,), daemon=True).start()

    def _wait_and_add(self, path):
        try:
            if wait_until_file_is_complete(path, self.stable_checks, self.check_interval):
                with self._lock:
                    if path not in self._ready:
                        self._ready.append(path)
                if self.on_new_file:
                    self.on_new_file(path)
        finally:
            with self._lock:
                self._pending.discard(path)

    # ----- information for the app
    def get_ready_files(self):
        """Complete files, oldest first."""
        with self._lock:
            files = [p for p in self._ready if p.exists()]
        return sorted(files, key=lambda p: p.stat().st_mtime)

    def get_pending_files(self):
        with self._lock:
            return sorted(self._pending)

    def get_pair(self):
        """Return the two oldest ready files, or None if fewer than two are available."""
        files = self.get_ready_files()
        return (files[0], files[1]) if len(files) >= 2 else None

    def mark_processed(self, files, move=True):
        """Forget processed files; optionally move them to incoming/processed/."""
        for path in files:
            path = Path(path)
            with self._lock:
                if path in self._ready:
                    self._ready.remove(path)
            if move and path.exists():
                target_dir = self.folder / "processed"
                target_dir.mkdir(exist_ok=True)
                shutil.move(str(path), str(target_dir / f"{datetime.now():%Y%m%d_%H%M%S}_{path.name}"))
