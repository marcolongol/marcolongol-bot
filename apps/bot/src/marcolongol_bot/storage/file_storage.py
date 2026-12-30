"""Replaces Errbot's Shelf storage, which fails across threads on Python 3.13.

TODO: delete this folder once https://github.com/errbotio/errbot/pull/1790 is
released (not in 6.2.1), together with the STORAGE settings in config.py.
"""

import os
import pickle
from pathlib import Path
from threading import Lock
from typing import Any

from errbot.storage.base import StorageBase, StoragePluginBase


class FileStorage(StorageBase):
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = Lock()
        # Values stay pickled until read: some need the chat connection to load.
        self._data: dict[str, bytes] = (
            pickle.loads(path.read_bytes()) if path.exists() else {}
        )

    def get(self, key: str) -> Any:
        return pickle.loads(self._data[key])

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._save(self._data | {key: pickle.dumps(value)})

    def remove(self, key: str) -> None:
        with self._lock:
            data = dict(self._data)
            del data[key]
            self._save(data)

    def len(self) -> int:
        return len(self._data)

    def keys(self) -> list[str]:
        return list(self._data)

    def close(self) -> None:
        pass  # Every change is already saved.

    def _save(self, data: dict[str, bytes]) -> None:
        # Replacing the file in one step keeps a crash from leaving half of it.
        new = self._path.with_suffix(".new")
        with new.open("wb") as file:
            pickle.dump(data, file)
            file.flush()
            os.fsync(file.fileno())
        new.replace(self._path)
        self._data = data


class FileStoragePlugin(StoragePluginBase):
    def __init__(self, bot_config: Any) -> None:
        super().__init__(bot_config)
        self._folder = Path(bot_config.BOT_DATA_DIR)

    def open(self, namespace: str) -> FileStorage:
        return FileStorage(self._folder / f"{namespace}.pickle")
