import datetime as dt

import pytest

from toothsim.manifest import build_manifest, write_manifest_csv


def test_build_manifest_stage_zero_is_start_date():
    entries = build_manifest(n_stages=5, start_date=dt.date(2026, 1, 1))

    assert entries[0].stage_index == 0
    assert entries[0].week == 0
    assert entries[0].date == dt.date(2026, 1, 1)


def test_build_manifest_weeks_per_stage_scales_dates():
    entries = build_manifest(n_stages=3, start_date=dt.date(2026, 1, 1), weeks_per_stage=2.0)

    assert [e.week for e in entries] == [0, 2, 4, 6]
    assert entries[1].date == dt.date(2026, 1, 15)
    assert entries[-1].date == dt.date(2026, 2, 12)


def test_build_manifest_without_stage_zero():
    entries = build_manifest(n_stages=3, start_date=dt.date(2026, 1, 1), include_stage_zero=False)

    assert [e.stage_index for e in entries] == [1, 2, 3]


def test_build_manifest_rejects_zero_stages():
    with pytest.raises(ValueError):
        build_manifest(n_stages=0, start_date=dt.date(2026, 1, 1))


def test_write_manifest_csv_roundtrip(tmp_path):
    entries = build_manifest(n_stages=2, start_date=dt.date(2026, 1, 1))
    out = tmp_path / "manifest.csv"

    write_manifest_csv(entries, out)
    lines = out.read_text().strip().splitlines()

    assert lines[0] == "stage_index,week,date"
    assert lines[1] == "0,0.0,2026-01-01"
    assert lines[-1] == "2,2.0,2026-01-15"
