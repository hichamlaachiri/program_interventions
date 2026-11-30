"""Unit tests for WKxx-d date utilities and InterventionGenerator."""

from __future__ import annotations

import random
from datetime import date

from src.excel_service import build_seed_dataset
from src.generator import InterventionGenerator, RANDOM_OPTION
from src.models import format_wk_date, parse_wk_date


def test_wk_date_format_and_parse() -> None:
    # 2024-12-02 is Monday of ISO week 49
    d = date(2024, 12, 2)
    assert format_wk_date(d) == "WK49-1"
    assert parse_wk_date("WK49-1", reference_year=2024) == d

    # Sunday of ISO week 49
    sun = date(2024, 12, 8)
    assert format_wk_date(sun) == "WK49-7"
    assert parse_wk_date("wk49-7", reference_year=2024) == sun
    assert parse_wk_date("invalid") is None


def test_generate_batch_rules_and_non_duplicates() -> None:
    dataset = build_seed_dataset()
    gen = InterventionGenerator(dataset, rng=random.Random(42))

    rows = gen.generate_batch(
        10,
        date_code="WK49-1",
        programmer="HICHAM LACHIRI",
        project="JLR",
        family=RANDOM_OPTION,
        shift="Evning",
        equipment=RANDOM_OPTION,
    )

    assert len(rows) == 10
    seen_pairs = set()
    for row in rows:
        assert row.date_code == "WK49-1"
        assert row.programmer == "HICHAM LACHIRI"
        assert row.project == "JLR"
        assert row.family in dataset.families_by_project["JLR"]
        assert row.shift == "Evning"
        assert row.equipment in dataset.equipment_by_project["JLR"]
        assert isinstance(row.time_minutes, int) and row.time_minutes > 0
        # Timing MUST be strictly empty
        assert row.timing == ""
        assert row.to_excel_values()[9] is None
        # Maintenance Resp MUST be Y or N
        assert row.maintenance_resp in ("Y", "N")
        # Comment empty by default
        assert row.to_excel_values()[11] is None

        pair = (row.issue_description.lower(), row.intervention_description.lower())
        assert pair not in seen_pairs
        seen_pairs.add(pair)


def test_maintenance_resp_distribution_approx_80_20() -> None:
    dataset = build_seed_dataset()
    gen = InterventionGenerator(dataset, rng=random.Random(123))

    samples = [
        gen.generate_one(
            date_code="WK49-2",
            programmer="HICHAM LACHIRI",
            project="All",
            family=RANDOM_OPTION,
            shift="Morning",
            equipment=RANDOM_OPTION,
        )
        for _ in range(1000)
    ]

    y_ratio = sum(1 for r in samples if r.maintenance_resp == "Y") / len(samples)
    # Expected ~20% Y (allow reasonable Monte Carlo band 14%..28%)
    assert 0.14 <= y_ratio <= 0.28, f"Unexpected Y ratio: {y_ratio:.3f}"


def test_tsv_format_has_12_columns_with_empty_timing() -> None:
    dataset = build_seed_dataset()
    gen = InterventionGenerator(dataset, rng=random.Random(7))
    row = gen.generate_one(
        date_code="WK49-3",
        programmer="HICHAM LACHIRI",
        project="Cutting (QCC)",
        family=RANDOM_OPTION,
        shift="Admin",
        equipment=RANDOM_OPTION,
    )
    cols = row.to_tsv_line().split("\t")
    assert len(cols) == 12
    assert cols[9] == ""  # Timing strictly blank
    assert cols[11] == ""  # Comment blank


def test_multi_select_project_family_equipment() -> None:
    dataset = build_seed_dataset()
    gen = InterventionGenerator(dataset, rng=random.Random(99))

    chosen_projects = ["JLR", "Cordset"]
    chosen_families = ["MEGA 551", "AMS 1"]
    chosen_equipment = ["ROB 1", "C-Marking"]

    rows = gen.generate_batch(
        12,
        date_code="WK49-4",
        programmer="HICHAM LACHIRI",
        project=chosen_projects,
        family=chosen_families,
        shift="Morning",
        equipment=chosen_equipment,
    )

    assert len(rows) == 12
    for row in rows:
        assert row.project in chosen_projects
        assert row.family in chosen_families
        assert row.equipment in chosen_equipment
        if row.project == "JLR":
            assert row.family == "MEGA 551"
            assert row.equipment == "ROB 1"
        elif row.project == "Cordset":
            assert row.family == "AMS 1"
            assert row.equipment == "C-Marking"


def test_no_cross_project_contamination() -> None:
    dataset = build_seed_dataset()
    gen = InterventionGenerator(dataset, rng=random.Random(2026))

    # Even if user selects contradictory filters (Cutting + AMS + KIT),
    # generator MUST keep Project/Family/Equipment strictly consistent with M6 data.
    rows = gen.generate_batch(
        15,
        date_code="WK49-1",
        programmer="HICHAM LACHIRI",
        project=["Cutting (QCC)"],
        family=["AMS"],
        shift="Evning",
        equipment=["KIT"],
    )
    for row in rows:
        assert row.project == "Cutting (QCC)"
        assert row.family in dataset.families_by_project["Cutting (QCC)"]
        assert row.family != "AMS"
        assert row.equipment in dataset.equipment_by_project["Cutting (QCC)"]
        assert row.equipment != "KIT"

    # When multiple projects & mixed families/equipment are selected, every row stays coherent
    mixed_rows = gen.generate_batch(
        20,
        date_code="WK49-1",
        programmer="HICHAM LACHIRI",
        project=["Cutting (QCC)", "Cordset", "JLR"],
        family=["AMS", "MEGA 551"],
        shift="Evning",
        equipment=["KIT", "C-Marking"],
    )
    for row in mixed_rows:
        assert row.family in dataset.families_by_project[row.project]
        assert row.equipment in dataset.equipment_by_project[row.project]
        assert not (row.project == "Cutting (QCC)" and row.family == "AMS")
        assert not (row.project == "Cutting (QCC)" and row.equipment == "KIT")
        assert not (row.family == "AMS" and row.equipment == "KIT")
