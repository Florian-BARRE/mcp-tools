# ====== Code Summary ======
# TaskPurger: removes the task folders nobody touched for N days. It acts only on a root that holds
# the marker file `.mcp-task-root` (so a misconfigured root is never touched), only on the root's
# direct children that are real folders named like a task id, on the root's own mount. Each task is
# first scanned into a snapshot (bounded depth and entries), then removed only as far as it still
# matches that snapshot (TaskTreeRemover): a task changed meanwhile is left. The whole run is
# bounded too (task folders listed per root; entries walked in all: a scan is debited as it walks,
# failed ones included, and a removal reserves its maximal cost, the entries its scan counted,
# before deleting anything); what a spent budget leaves is reported as deferred.
# A run starts from the top of each root again (no cursor): docs/api.md gives the operator's way
# out when the same tasks stay deferred. Every failure is handled per task or per root and
# counted, never raised.

# ====== Standard Library Imports ======
from __future__ import annotations

import os
import stat
import time
from collections.abc import Callable
from pathlib import Path
from typing import Final

# ====== Third-Party Library Imports ======
from loggerplusplus import LoggerClass

# ====== Local Project Imports ======
from ..refusal import Refusal
from ..task_area import MountIdReader, TaskId
from .purge_report import PurgeReport
from .task_tree_remover import TaskTreeRemover
from .task_tree_scanner import TaskTreeScanner
from .tree_snapshot import TreeChangedError, TreeLimitError

# ====== Constants ======
MARKER_NAME: Final[str] = ".mcp-task-root"
MAX_ENTRIES_PER_TASK: Final[int] = 100_000
MAX_ENTRIES_PER_RUN: Final[int] = 1_000_000
MAX_TASKS_PER_ROOT: Final[int] = 10_000
MAX_DEPTH: Final[int] = 32
NS_PER_DAY: Final[int] = 86_400 * 1_000_000_000
_ROOT_FLAGS: Final[int] = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC


class _RunBudget:
    """The entries still allowed in this run, shared by every root."""

    def __init__(self, entries: int) -> None:
        self.entries = entries


class TaskPurger(LoggerClass):
    """Remove the stale task folders of the given roots.

    Args:
        roots (tuple[Path, ...]): The task roots of one server (drop root, outbox root).
        now (Callable[[], float]): The clock, in epoch seconds (tests pass a fixed one).
        max_entries (int): The most entries walked in one task folder; a bigger one is left.
        max_depth (int): The deepest folder level walked in a task folder; a deeper one is left.
        max_run_entries (int): The most entries walked in one run, all roots together.
        max_tasks (int): The most entries listed in one root.
        mounts (MountIdReader | None): Reads mount ids (a double in tests).
    """

    _roots: tuple[Path, ...]
    _now: Callable[[], float]
    _max_entries: int
    _max_depth: int
    _max_run_entries: int
    _max_tasks: int
    _mounts: MountIdReader

    def __init__(
        self,
        roots: tuple[Path, ...],
        now: Callable[[], float] = time.time,
        max_entries: int = MAX_ENTRIES_PER_TASK,
        *,
        max_depth: int = MAX_DEPTH,
        max_run_entries: int = MAX_ENTRIES_PER_RUN,
        max_tasks: int = MAX_TASKS_PER_ROOT,
        mounts: MountIdReader | None = None,
    ) -> None:
        LoggerClass.__init__(self)
        self._roots = roots
        self._now = now
        self._max_entries = max_entries
        self._max_depth = max_depth
        self._max_run_entries = max_run_entries
        self._max_tasks = max_tasks
        self._mounts = mounts or MountIdReader()

    # =======================
    #   Private Methods
    # =======================
    def _open_marked_root(self, root: Path) -> int | None:
        """The root's descriptor when it opens and holds its marker; None (logged) otherwise."""
        try:
            root_fd = os.open(root, _ROOT_FLAGS)
        except OSError:
            self.logger.warning("purge: a task root cannot be opened, skipped")
            return None
        try:
            marker = os.stat(MARKER_NAME, dir_fd=root_fd, follow_symlinks=False)
            if stat.S_ISREG(marker.st_mode):
                return root_fd
        except OSError:
            pass
        self.logger.warning(f"purge: a task root has no {MARKER_NAME} marker, skipped")
        os.close(root_fd)
        return None

    def _list_tasks(self, root_fd: int, report: PurgeReport) -> list[str]:
        """The task folder names of the root, at most `max_tasks` entries listed."""
        names: list[str] = []
        with os.scandir(root_fd) as entries:
            for listed, entry in enumerate(entries):
                if listed >= self._max_tasks:
                    report.deferred += 1
                    self.logger.warning("purge: a root lists more entries than allowed, rest kept")
                    break
                if entry.is_dir(follow_symlinks=False) and TaskId.is_valid(entry.name):
                    names.append(entry.name)
                else:
                    report.ignored += 1
        return names

    def _purge_root(
        self, root: Path, cutoff_ns: int, budget: _RunBudget, report: PurgeReport
    ) -> None:
        """Handle every task folder of one root."""
        root_fd = self._open_marked_root(root)
        if root_fd is None:
            report.roots_skipped += 1
            return
        try:
            mount_id = self._mounts.of(root_fd)
            scanner = TaskTreeScanner(self._mounts, mount_id, self._max_depth)
            remover = TaskTreeRemover(
                self._mounts, mount_id, os.readlink(f"/proc/self/fd/{root_fd}")
            )
            names = self._list_tasks(root_fd, report)
            for index, name in enumerate(names):
                if budget.entries <= 0:
                    report.deferred += len(names) - index
                    self.logger.warning("purge: the run's entry budget is spent, rest kept")
                    return
                self._purge_task(root_fd, name, scanner, remover, cutoff_ns, budget, report)
        except OSError, Refusal:
            self.logger.warning("purge: a task root could not be walked, the rest of it kept")
            report.roots_failed += 1
        finally:
            os.close(root_fd)

    def _purge_task(
        self,
        root_fd: int,
        name: str,
        scanner: TaskTreeScanner,
        remover: TaskTreeRemover,
        cutoff_ns: int,
        budget: _RunBudget,
        report: PurgeReport,
    ) -> None:
        """Remove one task folder when stale and unchanged; leave it otherwise."""
        limit = min(self._max_entries, budget.entries)
        try:
            snapshot, walked = scanner.scan(root_fd, name, limit)
        except TreeLimitError:
            if limit < self._max_entries:
                report.deferred += 1
            else:
                report.too_large += 1
            return
        except TreeChangedError:
            report.changed += 1
            return
        except OSError, Refusal:
            report.failed += 1
            return
        finally:
            # The work done is debited whatever the outcome: failed scans count against the run.
            budget.entries -= scanner.walked
        if snapshot.newest_ns >= cutoff_ns:
            report.kept += 1
            return
        # A removal visits at most the entries its scan counted (each folder listed once more, each
        # entry checked once): that maximal cost is reserved before anything is deleted, and a
        # task the budget cannot cover is left for a later run.
        if budget.entries < walked:
            report.deferred += 1
            return
        budget.entries -= walked
        try:
            remover.remove(root_fd, name, snapshot)
        except TreeChangedError:
            report.changed += 1
            return
        except OSError, Refusal:
            report.failed += 1
            return
        report.removed += 1

    # =======================
    #   Public Methods
    # =======================
    def purge(self, days: int) -> PurgeReport:
        """Remove every task folder in which nothing changed for `days` days.

        Args:
            days (int): The window, at least 1.

        Returns:
            PurgeReport: What was removed and what was left, in counts.

        Raises:
            ValueError: If `days` is below 1.
        """
        if days < 1:
            raise ValueError("days must be at least 1")
        report = PurgeReport()
        cutoff_ns = int(self._now() * 1_000_000_000) - days * NS_PER_DAY
        budget = _RunBudget(self._max_run_entries)
        self.logger.info(f"START purge (days={days}, roots={len(self._roots)})")
        for root in self._roots:
            self._purge_root(root, cutoff_ns, budget, report)
        self.logger.info(f"END purge ({report.describe()})")
        return report
