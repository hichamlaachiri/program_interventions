"""Smart Intervention Generator Engine grounded in M6 shopfloor patterns."""

from __future__ import annotations

import random
from dataclasses import dataclass

from src.models import HistoricalRecord, InterventionRow, M6Dataset


RANDOM_OPTION = "All (Random)"


@dataclass(frozen=True)
class InterventionTemplate:
    """A shopfloor intervention template with category, complexity, and hardware flag."""

    category: str  # "rob", "pft_als", "printer", "qcc"
    issue: str
    intervention: str
    complexity: str  # "quick" (2-5), "medium" (10-20), "heavy" (30-60)
    is_hardware: bool = False
    preferred_equipment: tuple[str, ...] = ()


CURATED_TEMPLATES: list[InterventionTemplate] = [
    # --- ROB / Testing ---
    InterventionTemplate(
        category="rob",
        issue="Missing reference in C:// path blocking harness test",
        intervention="Copied missing harness reference file to C:// directory and verified test launch",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ROBs", "ROB-WK260", "ROB-WK140"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Barcode / reference scan failure on ROB station",
        intervention="Checked scanner COM port & prefix config, rescanned reference and validated test start",
        complexity="medium",
        is_hardware=True,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ROB-WK260", "ROB-WK140", "ROB-IVIS5"),
    ),
    InterventionTemplate(
        category="rob",
        issue="ROB rack / interface card not recognized by test PC",
        intervention="Reseated rack communication cable, restarted test controller and verified card detection",
        complexity="heavy",
        is_hardware=True,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ROB-WK260", "ROB-WK140"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Focus App / FocusLock window focus issue during operator scan",
        intervention="Restarted FocusLock service, restored window focus rules and confirmed scan input",
        complexity="quick",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ROBs", "ROB + ALS"),
    ),
    InterventionTemplate(
        category="rob",
        issue="WinKHM application frozen / license validation warning",
        intervention="Restarted WinKHM application, checked license dongle/config and resumed testing",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB-WK260", "ROB-WK140", "ROB-LED-WK140"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Shared drive (Y:\\) mapping error on test workstation",
        intervention="Remapped Y:\\ network share with shopfloor credentials and verified read/write access",
        complexity="quick",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "PC ALS", "WS01", "WS06"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Harness not found in local test database",
        intervention="Synchronized latest harness list from server share and confirmed part number load",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ROB-IVIS5"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Extra barcode (Extrat BC) mismatch blocking test cycle",
        intervention="Verified Extrat BC rule in station configuration and updated expected barcode mask",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ROB-WK260", "KIT"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Operator matricule missing in local database",
        intervention="Added operator matricule to authorized users table and confirmed login on station",
        complexity="quick",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ALS", "BCC", "KIT"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Deleted desktop / Start menu shortcut for test application",
        intervention="Recreated application shortcut on desktop and Start menu with standard parameters",
        complexity="quick",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB 1", "PC ALS", "WS01", "WS06", "WS70"),
    ),
    InterventionTemplate(
        category="rob",
        issue="Sensor / fixture clip feedback not detected on ROB board",
        intervention="Checked fixture sensor wiring and I/O status in diagnostics; coordinated with maintenance",
        complexity="medium",
        is_hardware=True,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ROB-WK140", "Cell 2 main", "Cell 4 main"),
    ),
    # --- PFT / Traceability / ALS ---
    InterventionTemplate(
        category="pft_als",
        issue="PFT traceability error / test status not stored in database",
        intervention="Checked PFT service connection and network share, re-sent pending status files",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("ROB + ALS", "ALS", "PC ALS", "ROB", "BCC"),
    ),
    InterventionTemplate(
        category="pft_als",
        issue="Cables tested not showing in PFT traceability portal",
        intervention="Verified PFT share path mapping and log export folder; confirmed records synced to PFT",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("ROB + ALS", "ALS", "PC ALS", "ROB", "ALL Kits + BCC"),
    ),
    InterventionTemplate(
        category="pft_als",
        issue="Station config corrupted causing PFT/ALS startup error",
        intervention="Backed up and deleted/reset local .ini configuration file and relaunched application",
        complexity="quick",
        is_hardware=False,
        preferred_equipment=("ALS", "PC ALS", "ROB + ALS", "ROB-IVIS5"),
    ),
    InterventionTemplate(
        category="pft_als",
        issue="PFT share drive full / write error when saving test logs",
        intervention="Archived old log files and freed up disk space on PFT share drive; confirmed normal logging",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("PC ALS", "ALS", "ROB + ALS", "System Release"),
    ),
    InterventionTemplate(
        category="pft_als",
        issue="ALS station failure requiring switchover (ST2 -> ST1)",
        intervention="Completed ALS station replacement (ST2 -> ST1), migrated config and validated production run",
        complexity="heavy",
        is_hardware=True,
        preferred_equipment=("ALS", "PC ALS", "ROB + ALS"),
    ),
    InterventionTemplate(
        category="pft_als",
        issue="LED system / Dackar LED indicators not lighting during test",
        intervention="Checked LED controller COM/USB link and power supply; restarted Dackar LED software",
        complexity="medium",
        is_hardware=True,
        preferred_equipment=("LED System", "Dackar LED System", "ROB-LED-WK140", "KIT Cell 08"),
    ),
    InterventionTemplate(
        category="pft_als",
        issue="BCC / KIT sequence sync lag with ALS traceability",
        intervention="Restarted BCC/KIT client, verified PFT share availability and confirmed sequence sync",
        complexity="quick",
        is_hardware=False,
        preferred_equipment=("BCC", "KIT", "KIT Cell 08", "ALL Kits + BCC", "ALS"),
    ),
    # --- Printers / Labels ---
    InterventionTemplate(
        category="printer",
        issue="Ticket printing error after harness OK test",
        intervention="Cleared stuck print spooler queue, restarted printer service and printed test ticket",
        complexity="quick",
        is_hardware=True,
        preferred_equipment=("ROB", "ROB 1", "ROB 2", "ALS", "BCC", "C-Marking"),
    ),
    InterventionTemplate(
        category="printer",
        issue="Printed label not read by barcode scanner",
        intervention="Adjusted print darkness/speed settings, cleaned printhead and verified barcode scan grade",
        complexity="medium",
        is_hardware=True,
        preferred_equipment=("ROB", "ALS", "C-Marking", "KIT", "VM Station"),
    ),
    InterventionTemplate(
        category="printer",
        issue="Label orientation / layout misaligned on production tickets",
        intervention="Updated label template orientation and margins in label designer and validated print output",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("ROB", "ROB-IVIS5", "C-Marking", "ALS", "BCC"),
    ),
    InterventionTemplate(
        category="printer",
        issue="Printer supply / ribbon error stopping label output",
        intervention="Reloaded thermal ribbon and label roll, recalibrated media sensor and resumed printing",
        complexity="medium",
        is_hardware=True,
        preferred_equipment=("ROB", "ALS", "C-Marking", "KIT", "BCC"),
    ),
    InterventionTemplate(
        category="printer",
        issue="Defective label printer requiring hardware replacement",
        intervention="Replaced printer unit, configured Windows driver & port in iVision/WinKHM and verified ticket",
        complexity="heavy",
        is_hardware=True,
        preferred_equipment=("ROB", "ROB-IVIS5", "ROB-WK260", "C-Marking", "ALS"),
    ),
    # --- Cutting (QCC) / Digitalization ---
    InterventionTemplate(
        category="qcc",
        issue="Mini QCC app configuration / parameter mismatch on press",
        intervention="Updated Mini QCC application configuration and validated crimp quality data capture",
        complexity="heavy",
        is_hardware=False,
        preferred_equipment=("Press 02", "Press 06", "Press 08", "WS01", "WS06"),
    ),
    InterventionTemplate(
        category="qcc",
        issue="Press software upgrade required for new cutting specs",
        intervention="Backed up existing parameters, deployed press software upgrade and verified test cuts",
        complexity="heavy",
        is_hardware=False,
        preferred_equipment=("Press 02", "Press 06", "Press 08", "System Release"),
    ),
    InterventionTemplate(
        category="qcc",
        issue="SCADA / digitalization dashboard not receiving station telemetry",
        intervention="Configured OPC/telemetry endpoint and verified live data integration on SCADA dashboard",
        complexity="heavy",
        is_hardware=False,
        preferred_equipment=("Press 02", "Press 06", "Press 08", "WS70", "System Release"),
    ),
    InterventionTemplate(
        category="qcc",
        issue="Windows session locked / autologon disabled after station reboot",
        intervention="Configured Windows autologon registry settings and startup apps for unattended shopfloor boot",
        complexity="medium",
        is_hardware=False,
        preferred_equipment=("Press 02", "Press 06", "Press 08", "WS01", "WS06", "WS70"),
    ),
    InterventionTemplate(
        category="qcc",
        issue="Tork / VM station communication timeout with shopfloor PC",
        intervention="Checked serial/Ethernet parameters, restarted controller service and confirmed data logging",
        complexity="medium",
        is_hardware=True,
        preferred_equipment=("Tork", "TORK", "VM Station", "WS01", "WS06"),
    ),
]

HARDWARE_KEYWORDS = (
    "printer",
    "ribbon",
    "label",
    "rack",
    "card",
    "sensor",
    "scanner",
    "cable",
    "led",
    "dackar",
    "hardware",
    "replace",
    "supply",
    "fixture",
    "tork",
    "press",
    "dongle",
    "station replacement",
)

COMPLEXITY_BOUNDS: dict[str, tuple[int, int]] = {
    "quick": (2, 5),
    "medium": (10, 20),
    "heavy": (30, 60),
}

COMPLEXITY_FALLBACKS: dict[str, list[int]] = {
    "quick": [2, 3, 5, 5],
    "medium": [10, 10, 15, 20],
    "heavy": [30, 45, 60],
}


def _infer_categories_for_context(project: str, equipment: str) -> list[str]:
    """Choose relevant intervention categories for the given Project and Equipment."""
    proj_l = project.lower()
    eq_l = equipment.lower()

    if "cutting" in proj_l or "qcc" in proj_l or "press" in eq_l:
        return ["qcc", "printer", "rob"]
    if "c-marking" in eq_l or "printer" in eq_l:
        return ["printer", "rob", "pft_als"]
    if any(k in eq_l for k in ("als", "led", "dackar", "bcc", "kit")):
        return ["pft_als", "printer", "rob"]
    if any(k in eq_l for k in ("tork", "vm station")):
        return ["qcc", "printer", "rob"]
    if "rob" in eq_l:
        return ["rob", "pft_als", "printer"]
    if "cordset" in proj_l:
        return ["printer", "qcc", "rob", "pft_als"]
    if "mfa" in proj_l:
        return ["rob", "pft_als", "printer"]
    return ["rob", "pft_als", "printer", "qcc"]


def _is_hardware_text(issue: str, intervention: str, equipment: str) -> bool:
    combined = f"{issue} {intervention} {equipment}".lower()
    return any(kw in combined for kw in HARDWARE_KEYWORDS)


def _infer_complexity_from_time(time_minutes: int | None) -> str:
    if time_minutes is None:
        return "medium"
    if time_minutes <= 6:
        return "quick"
    if time_minutes <= 25:
        return "medium"
    return "heavy"


class InterventionGenerator:
    """Generates realistic, non-duplicate M6 shopfloor intervention rows."""

    def __init__(self, dataset: M6Dataset, rng: random.Random | None = None) -> None:
        self.dataset = dataset
        self.rng = rng or random.Random()

    def sample_time(self, complexity: str) -> int:
        """Sample a realistic integer duration in minutes weighted by M6 data."""
        low, high = COMPLEXITY_BOUNDS.get(complexity, (10, 20))
        pool = [t for t in self.dataset.time_distribution if low <= t <= high]
        if not pool:
            pool = COMPLEXITY_FALLBACKS.get(complexity, [10, 15, 20])
        return int(self.rng.choice(pool))

    def sample_maintenance_resp(self, is_hardware: bool) -> str:
        """Weighted random: ~80% N and ~20% Y, biased Y toward hardware issues."""
        prob_y = 0.35 if is_hardware else 0.10
        return "Y" if self.rng.random() < prob_y else "N"

    @staticmethod
    def _normalize_selection(value: str | list[str] | None, ignore_tokens: tuple[str, ...]) -> list[str]:
        if value is None:
            return []
        raw_list = [value] if isinstance(value, str) else list(value)
        ignored = {tok.lower() for tok in ignore_tokens}
        return [
            item.strip()
            for item in raw_list
            if item and item.strip() and item.strip().lower() not in ignored
        ]

    def _resolve_project(self, selected_project: str | list[str]) -> str:
        choices = self._normalize_selection(selected_project, ("all", RANDOM_OPTION))
        if choices:
            return self.rng.choice(choices)
        return self.rng.choice(self.dataset.projects) if self.dataset.projects else "JLR"

    def _resolve_family(
        self,
        project: str,
        selected_family: str | list[str],
        use_all_families: bool,
    ) -> str:
        choices = self._normalize_selection(selected_family, (RANDOM_OPTION, "all families"))
        proj_families = self.dataset.families_by_project.get(project, [])
        if choices:
            if not use_all_families and proj_families:
                proj_set = {f.lower() for f in proj_families}
                matching = [c for c in choices if c.lower() in proj_set]
                if matching:
                    return self.rng.choice(matching)
            return self.rng.choice(choices)
        pool = self.dataset.all_families if (use_all_families or not proj_families) else proj_families
        return self.rng.choice(pool) if pool else "MEGA 551"

    def _resolve_equipment(
        self,
        project: str,
        selected_equipment: str | list[str],
        use_all_equipment: bool,
        preferred: tuple[str, ...] = (),
    ) -> str:
        choices = self._normalize_selection(selected_equipment, (RANDOM_OPTION, "all equipment"))
        proj_equip = self.dataset.equipment_by_project.get(project, [])
        if choices:
            pool = choices
            if not use_all_equipment and proj_equip:
                proj_set = {e.lower() for e in proj_equip}
                matching_proj = [c for c in choices if c.lower() in proj_set]
                if matching_proj:
                    pool = matching_proj
        else:
            pool = self.dataset.all_equipment if (use_all_equipment or not proj_equip) else proj_equip

        if preferred and pool:
            pool_lower = {e.lower(): e for e in pool}
            matching = [pool_lower[p.lower()] for p in preferred if p.lower() in pool_lower]
            if matching:
                return self.rng.choice(matching)
        return self.rng.choice(pool) if pool else "ROB"

    def _pick_historical_candidate(
        self,
        project: str,
        equipment_choices: list[str],
        used_keys: set[tuple[str, str]],
    ) -> HistoricalRecord | None:
        if not self.dataset.historical_records:
            return None
        proj_l = project.lower()
        eq_set = {e.lower() for e in equipment_choices}

        # Prefer records matching both project and selected equipment, then project only
        exact = [
            rec
            for rec in self.dataset.historical_records
            if rec.project.lower() == proj_l
            and (not eq_set or rec.equipment.lower() in eq_set)
            and (rec.issue.lower(), rec.intervention.lower()) not in used_keys
        ]
        if exact:
            return self.rng.choice(exact)

        proj_only = [
            rec
            for rec in self.dataset.historical_records
            if rec.project.lower() == proj_l
            and (rec.issue.lower(), rec.intervention.lower()) not in used_keys
        ]
        if proj_only:
            return self.rng.choice(proj_only)

        return None

    def _pick_template(
        self,
        project: str,
        equipment_hint: str,
        used_keys: set[tuple[str, str]],
    ) -> InterventionTemplate:
        categories = _infer_categories_for_context(project, equipment_hint)
        primary_cat = categories[0]

        primary_pool = [
            t
            for t in CURATED_TEMPLATES
            if t.category == primary_cat
            and (t.issue.lower(), t.intervention.lower()) not in used_keys
        ]
        if primary_pool and self.rng.random() < 0.72:
            return self.rng.choice(primary_pool)

        allowed_pool = [
            t
            for t in CURATED_TEMPLATES
            if t.category in categories
            and (t.issue.lower(), t.intervention.lower()) not in used_keys
        ]
        if allowed_pool:
            return self.rng.choice(allowed_pool)

        unused_any = [
            t
            for t in CURATED_TEMPLATES
            if (t.issue.lower(), t.intervention.lower()) not in used_keys
        ]
        if unused_any:
            return self.rng.choice(unused_any)

        return self.rng.choice(CURATED_TEMPLATES)

    def generate_one(
        self,
        *,
        date_code: str,
        programmer: str,
        project: str | list[str],
        family: str | list[str],
        shift: str,
        equipment: str | list[str],
        use_all_families: bool = False,
        use_all_equipment: bool = False,
        used_keys: set[tuple[str, str]] | None = None,
    ) -> InterventionRow:
        """Generate a single realistic M6 intervention row."""
        used = used_keys if used_keys is not None else set()
        resolved_project = self._resolve_project(project)
        resolved_family = self._resolve_family(resolved_project, family, use_all_families)
        eq_choices = self._normalize_selection(equipment, (RANDOM_OPTION, "all equipment"))
        eq_hint = self.rng.choice(eq_choices) if eq_choices else ""

        # Blend historical M6 patterns (~40%) when available with curated templates (~60%)
        use_history = bool(self.dataset.historical_records) and self.rng.random() < 0.40
        hist = (
            self._pick_historical_candidate(resolved_project, eq_choices, used)
            if use_history
            else None
        )

        if hist is not None:
            resolved_equipment = self._resolve_equipment(
                resolved_project,
                equipment,
                use_all_equipment,
                preferred=(hist.equipment,) if hist.equipment else (),
            )
            issue = hist.issue
            intervention = hist.intervention
            complexity = _infer_complexity_from_time(hist.time_minutes)
            is_hardware = _is_hardware_text(issue, intervention, resolved_equipment)
            time_minutes = self.sample_time(complexity)
        else:
            template = self._pick_template(resolved_project, eq_hint, used)
            resolved_equipment = self._resolve_equipment(
                resolved_project,
                equipment,
                use_all_equipment,
                preferred=template.preferred_equipment,
            )
            issue = template.issue
            intervention = template.intervention
            is_hardware = template.is_hardware
            time_minutes = self.sample_time(template.complexity)

        used.add((issue.lower(), intervention.lower()))

        return InterventionRow(
            date_code=date_code.strip(),
            programmer=programmer.strip(),
            project=resolved_project,
            family=resolved_family,
            shift=shift.strip(),
            equipment=resolved_equipment,
            issue_description=issue,
            intervention_description=intervention,
            time_minutes=time_minutes,
            timing="",  # Strictly empty
            maintenance_resp=self.sample_maintenance_resp(is_hardware),
            comment="",
            selected=True,
        )

    def generate_batch(
        self,
        count: int,
        *,
        date_code: str,
        programmer: str,
        project: str | list[str],
        family: str | list[str],
        shift: str,
        equipment: str | list[str],
        use_all_families: bool = False,
        use_all_equipment: bool = False,
        existing_rows: list[InterventionRow] | None = None,
    ) -> list[InterventionRow]:
        """Generate N non-duplicate intervention rows."""
        used_keys: set[tuple[str, str]] = set()
        if existing_rows:
            for row in existing_rows:
                used_keys.add(
                    (row.issue_description.strip().lower(), row.intervention_description.strip().lower())
                )

        rows: list[InterventionRow] = []
        for _ in range(max(1, count)):
            rows.append(
                self.generate_one(
                    date_code=date_code,
                    programmer=programmer,
                    project=project,
                    family=family,
                    shift=shift,
                    equipment=equipment,
                    use_all_families=use_all_families,
                    use_all_equipment=use_all_equipment,
                    used_keys=used_keys,
                )
            )
        return rows
