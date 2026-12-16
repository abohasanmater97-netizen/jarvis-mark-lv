"""Read-only local diagnostics and exact duplicate detection."""
from __future__ import annotations

import hashlib
import os
import stat
from collections import defaultdict
from pathlib import Path

import psutil


def inspect_application(query):
    query = str(query or "").strip().casefold()
    if not query:
        raise ValueError("Name a running app to inspect.")
    from core.windows_desktop import windows

    open_apps = {item.executable.casefold() for item in windows() if query in item.title.casefold()}
    processes = []
    for process in psutil.process_iter(("name", "memory_info", "num_threads")):
        name = process.info["name"] or ""
        if query in name.casefold() or Path(name).stem.casefold() in open_apps:
            memory = process.info["memory_info"]
            processes.append((memory.rss if memory else 0, process.pid, name, process.info["num_threads"]))
    if not processes:
        return "No running application matched that name."
    return "\n".join(f"{name} · PID {pid} · {size / 2**20:.0f} MiB RAM · {threads or '?'} threads"
                     for size, pid, name, threads in sorted(processes, reverse=True)[:10])


def system_snapshot():
    memory = psutil.virtual_memory()
    system = psutil.disk_usage(Path.home().anchor)
    return (f"CPU · {psutil.cpu_percent(interval=.15):.0f}% busy",
            f"Memory · {memory.available / 2**30:.1f} GiB available of {memory.total / 2**30:.1f} GiB",
            f"System disk · {system.free / 2**30:.1f} GiB free of {system.total / 2**30:.1f} GiB")


def _owned_file(path):
    info = path.stat(follow_symlinks=False)
    offline = stat.FILE_ATTRIBUTE_OFFLINE | stat.FILE_ATTRIBUTE_REPARSE_POINT
    attrs = getattr(info, "st_file_attributes", 0)
    return info if stat.S_ISREG(info.st_mode) and not attrs & offline else None


def duplicates(folder):
    root = Path(str(folder or "")).expanduser()
    if not folder or not root.is_absolute() or not root.is_dir():
        raise ValueError("Give the full path to a local folder to scan.")
    root = root.resolve(strict=True)
    by_size = defaultdict(list)
    visited = set()
    scanned = 0
    partial = False
    for parent, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(name for name in dirs if not (Path(parent, name).is_symlink()
                                                        or Path(parent, name).is_junction()))
        scanned += 1
        if scanned > 6000:
            partial = True
            break
        for name in sorted(names):
            scanned += 1
            if scanned > 6000:
                partial = True
                break
            path = Path(parent, name)
            try:
                info = _owned_file(path)
            except OSError:
                continue
            if not info or info.st_size == 0:
                continue
            key = (info.st_dev, info.st_ino) if info.st_ino else path
            if key in visited:
                continue
            visited.add(key)
            by_size[info.st_size].append(path)
    matched = []
    left = 2 * 2**30
    for size, paths in sorted(by_size.items()):
        if len(paths) < 2:
            continue
        if size * len(paths) > left:
            partial = True
            continue
        content = defaultdict(list)
        for path in paths:
            left -= size
            try:
                before = _owned_file(path)
                if before and before.st_size == size:
                    with path.open("rb") as file:
                        signature = hashlib.file_digest(file, "sha256").hexdigest()
                    after = _owned_file(path)
                    if after and (after.st_size, after.st_mtime_ns) == (size, before.st_mtime_ns):
                        content[signature].append(path.relative_to(root))
            except OSError:
                continue
        matched.extend((size, group) for group in content.values() if len(group) > 1)
    reclaim = sum(size * (len(group) - 1) for size, group in matched)
    rows = ["\n".join(str(path) for path in group[:6]) for _, group in sorted(matched, key=lambda row: -row[0])[:8]]
    heading = f"{len(matched)} exact duplicate groups · up to {reclaim / 2**20:.1f} MiB in extra copies."
    return heading + (" Scan limit reached." if partial else "") + ("\n\n" + "\n\n".join(rows) if rows else "")
