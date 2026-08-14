"""Map simulation stages to calendar weeks/dates and write that as a manifest."""

from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ManifestEntry:
    stage_index: int
    week: float
    date: dt.date


def build_manifest(
    n_stages: int,
    start_date: dt.date,
    weeks_per_stage: float = 1.0,
    include_stage_zero: bool = True,
) -> list[ManifestEntry]:
    """Map each stage index to a calendar week offset and date from `start_date`.

    `weeks_per_stage` matches real aligner-tray wear schedules (commonly 1 or
    2 weeks per tray). Stage 0 always lands on `start_date` itself.
    """
    if n_stages < 1:
        raise ValueError(f"n_stages must be >= 1, got {n_stages}")

    start_index = 0 if include_stage_zero else 1
    entries = []
    for stage_index in range(start_index, n_stages + 1):
        week = stage_index * weeks_per_stage
        date = start_date + dt.timedelta(weeks=week)
        entries.append(ManifestEntry(stage_index=stage_index, week=week, date=date))
    return entries


def write_manifest_csv(entries: list[ManifestEntry], path: Path | str) -> None:
    path = Path(path)
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["stage_index", "week", "date"])
        for entry in entries:
            writer.writerow([entry.stage_index, entry.week, entry.date.isoformat()])
