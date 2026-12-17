"""Bounded worker pool used for fan-out operations across many hosts."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Iterable, Iterator


class HostTaskRunner:
    def __init__(self, workers: int = 15) -> None:
        self.workers = max(1, workers)
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def reset(self) -> None:
        self._cancel.clear()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def run(self, hosts: Iterable[str], worker: Callable[[str], object]) -> Iterator[tuple[str, object]]:
        hosts = list(hosts)
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {pool.submit(worker, host): host for host in hosts}
            for future in as_completed(futures):
                host = futures[future]
                if self._cancel.is_set():
                    break
                try:
                    yield host, future.result()
                except Exception as exc:  # surfaced to caller as a failed item
                    yield host, exc
