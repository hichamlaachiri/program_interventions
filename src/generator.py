"""Smart Intervention Generator Engine grounded in M6 shopfloor patterns."""

from __future__ import annotations

import random
from dataclasses import dataclass

from src.knowledge_base import SHOPFLOOR_KB_ENTRIES, infer_equipment_group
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

    def _known_families_set(self) -> set[str]:
        return {f.lower() for f in self.dataset.all_families}

    def _known_equipment_set(self) -> set[str]:
        return {e.lower() for e in self.dataset.all_equipment}

    def _valid_families_for_project(self, project: str) -> list[str]:
        for key, fams in self.dataset.families_by_project.items():
            if key.lower() == project.lower():
                return fams
        return []

    def _valid_equipment_for_project(self, project: str) -> list[str]:
        for key, eqs in self.dataset.equipment_by_project.items():
            if key.lower() == project.lower():
                return eqs
        return []

    def _valid_equipment_for_project_family(self, project: str, family: str) -> list[str]:
        pf_key = (project.lower(), family.lower())
        pf_eqs = self.dataset.equipment_by_project_family.get(pf_key)
        if pf_eqs:
            return pf_eqs
        return self._valid_equipment_for_project(project)

    def _resolve_coherent_context(
        self,
        selected_project: str | list[str],
        selected_family: str | list[str],
        selected_equipment: str | list[str],
    ) -> tuple[str, str, str]:
        """Resolve a strictly data-consistent (Project, Family, Equipment) triplet.

        Never assigns a Family or Equipment from one Project onto a different Project
        (e.g. never pairs Cutting (QCC) with AMS or KIT).
        """
        proj_choices = self._normalize_selection(selected_project, ("all", RANDOM_OPTION))
        fam_choices = self._normalize_selection(selected_family, (RANDOM_OPTION, "all families"))
        eq_choices = self._normalize_selection(selected_equipment, (RANDOM_OPTION, "all equipment"))

        candidate_projects = proj_choices if proj_choices else (self.dataset.projects or ["JLR"])
        known_fams = self._known_families_set()
        known_eqs = self._known_equipment_set()
        fam_choices_lower = {f.lower() for f in fam_choices}
        eq_choices_lower = {e.lower() for e in eq_choices}

        # Custom user-typed values not belonging to any known project are allowed everywhere
        custom_fams = [f for f in fam_choices if f.lower() not in known_fams]
        custom_eqs = [e for e in eq_choices if e.lower() not in known_eqs]

        # Build strictly valid (project, family, equipment) triples matching user selections
        valid_triples: list[tuple[str, str, str]] = []
        for proj in candidate_projects:
            valid_fams = self._valid_families_for_project(proj)
            if fam_choices:
                matched_fams = [f for f in valid_fams if f.lower() in fam_choices_lower]
                matched_fams.extend(custom_fams)
            else:
                matched_fams = valid_fams or (self.dataset.all_families or ["MEGA 551"])

            for fam in matched_fams:
                valid_eqs = self._valid_equipment_for_project_family(proj, fam)
                if eq_choices:
                    matched_eqs = [e for e in valid_eqs if e.lower() in eq_choices_lower]
                    matched_eqs.extend(custom_eqs)
                else:
                    matched_eqs = valid_eqs or (self.dataset.all_equipment or ["ROB"])

                for eq in matched_eqs:
                    valid_triples.append((proj, fam, eq))

        if valid_triples:
            return self.rng.choice(valid_triples)

        # Fallback if user chose a contradictory cross-project filter (e.g. Project=Cutting + Family=AMS):
        # keep chosen Project and strictly pick its own valid Family and Equipment from M6 data.
        resolved_proj = self.rng.choice(candidate_projects)
        proj_fams = self._valid_families_for_project(resolved_proj)
        if fam_choices:
            matching_fams = [f for f in proj_fams if f.lower() in fam_choices_lower] + custom_fams
        else:
            matching_fams = proj_fams
        resolved_fam = self.rng.choice(matching_fams or proj_fams or ["MEGA 551"])

        pf_eqs = self._valid_equipment_for_project_family(resolved_proj, resolved_fam)
        if eq_choices:
            matching_eqs = [e for e in pf_eqs if e.lower() in eq_choices_lower] + custom_eqs
        else:
            matching_eqs = pf_eqs
        resolved_eq = self.rng.choice(matching_eqs or pf_eqs or ["ROB"])

        return resolved_proj, resolved_fam, resolved_eq

    def _pick_historical_candidate(
        self,
        project: str,
        family: str,
        equipment: str,
        used_keys: set[tuple[str, str]],
    ) -> HistoricalRecord | None:
        if not self.dataset.historical_records:
            return None
        proj_l = project.lower()
        fam_l = family.lower()
        eq_l = equipment.lower()
        target_cats = set(_infer_categories_for_context(project, equipment)[:2])

        # 1. Exact (project, family, equipment) match
        exact_all = [
            rec
            for rec in self.dataset.historical_records
            if rec.project.lower() == proj_l
            and rec.family.lower() == fam_l
            and rec.equipment.lower() == eq_l
            and (rec.issue.lower(), rec.intervention.lower()) not in used_keys
        ]
        if exact_all:
            return self.rng.choice(exact_all)

        # 2. Exact (project, equipment) match
        exact_pe = [
            rec
            for rec in self.dataset.historical_records
            if rec.project.lower() == proj_l
            and rec.equipment.lower() == eq_l
            and (rec.issue.lower(), rec.intervention.lower()) not in used_keys
        ]
        if exact_pe:
            return self.rng.choice(exact_pe)

        # 3. Same project + compatible equipment category
        compat = [
            rec
            for rec in self.dataset.historical_records
            if rec.project.lower() == proj_l
            and _infer_categories_for_context(rec.project, rec.equipment)[0] in target_cats
            and (rec.issue.lower(), rec.intervention.lower()) not in used_keys
        ]
        if compat:
            return self.rng.choice(compat)

        return None

    def _pick_template(
        self,
        project: str,
        equipment: str,
        used_keys: set[tuple[str, str]],
    ) -> InterventionTemplate:
        categories = _infer_categories_for_context(project, equipment)
        primary_cat = categories[0]
        eq_l = equipment.lower()
        eq_group = infer_equipment_group(equipment)

        # 1. Strongly prefer real shopfloor KB entries matching this exact equipment group
        if eq_group:
            kb_group_pool = [
                InterventionTemplate(
                    category=entry.category,
                    issue=entry.issue,
                    intervention=entry.intervention,
                    complexity=entry.complexity,
                    is_hardware=entry.is_hardware,
                )
                for entry in SHOPFLOOR_KB_ENTRIES
                if (
                    entry.equip_group == eq_group
                    or (eq_group == "sub" and entry.equip_group in ("sub", "rob"))
                )
                and (entry.issue.lower(), entry.intervention.lower()) not in used_keys
            ]
            if kb_group_pool and self.rng.random() < 0.78:
                return self.rng.choice(kb_group_pool)

        # 2. Prefer curated templates explicitly matching this equipment
        eq_matched = [
            t
            for t in CURATED_TEMPLATES
            if t.category in categories
            and any(p.lower() == eq_l for p in t.preferred_equipment)
            and (t.issue.lower(), t.intervention.lower()) not in used_keys
        ]
        if eq_matched and self.rng.random() < 0.75:
            return self.rng.choice(eq_matched)

        # 3. Combine curated + KB templates matching primary category
        all_kb_templates = [
            InterventionTemplate(
                category=entry.category,
                issue=entry.issue,
                intervention=entry.intervention,
                complexity=entry.complexity,
                is_hardware=entry.is_hardware,
            )
            for entry in SHOPFLOOR_KB_ENTRIES
        ]
        combined = [*CURATED_TEMPLATES, *all_kb_templates]

        primary_pool = [
            t
            for t in combined
            if t.category == primary_cat
            and (t.issue.lower(), t.intervention.lower()) not in used_keys
        ]
        if primary_pool and self.rng.random() < 0.75:
            return self.rng.choice(primary_pool)

        allowed_pool = [
            t
            for t in combined
            if t.category in categories
            and (t.issue.lower(), t.intervention.lower()) not in used_keys
        ]
        if allowed_pool:
            return self.rng.choice(allowed_pool)

        unused_any = [
            t
            for t in combined
            if (t.issue.lower(), t.intervention.lower()) not in used_keys
        ]
        if unused_any:
            return self.rng.choice(unused_any)

        return self.rng.choice(combined)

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
        """Generate a single realistic, data-consistent M6 intervention row."""
        _ = (use_all_families, use_all_equipment)
        used = used_keys if used_keys is not None else set()
        resolved_project, resolved_family, resolved_equipment = self._resolve_coherent_context(
            project, family, equipment
        )

        # Blend historical M6 patterns (~45%) when available with curated templates (~55%)
        use_history = bool(self.dataset.historical_records) and self.rng.random() < 0.45
        hist = (
            self._pick_historical_candidate(
                resolved_project, resolved_family, resolved_equipment, used
            )
            if use_history
            else None
        )

        if hist is not None:
            issue = hist.issue
            intervention = hist.intervention
            complexity = _infer_complexity_from_time(hist.time_minutes)
            is_hardware = _is_hardware_text(issue, intervention, resolved_equipment)
            time_minutes = self.sample_time(complexity)
        else:
            template = self._pick_template(resolved_project, resolved_equipment, used)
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
