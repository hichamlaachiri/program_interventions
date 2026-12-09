"""Direct SharePoint Excel read/write via Windows Excel Desktop COM (pywin32).

Uses the user's existing Microsoft 365 / Versigent SSO session in Excel Desktop
so no Azure AD app registration or manual OAuth tokens are required.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlsplit, urlunsplit

from src.config import TARGET_SHEET_NAME
from src.models import InterventionRow

XL_PASTE_FORMATS = -4122


def is_sharepoint_url(value: str) -> bool:
    """Return True if the target string is an HTTP(S) SharePoint/OneDrive URL."""
    stripped = (value or "").strip().lower()
    return stripped.startswith("https://") or stripped.startswith("http://")


def normalize_sharepoint_url(url: str) -> str:
    """Convert SharePoint web/Doc.aspx URLs into a direct .xlsx URL for Excel Desktop."""
    parts = urlsplit(url.strip())
    path = parts.path

    # Handle browser URLs like /:x:/r/personal/<user>/_layouts/15/Doc.aspx?sourcedoc=...&file=Foo.xlsx
    if "_layouts/15/doc.aspx" in path.lower():
        qs = parse_qs(parts.query)
        file_list = qs.get("file") or qs.get("File")
        if file_list:
            filename = unquote(file_list[0]).strip()
            # Strip /:x:/r (or /:x:/p) prefix and /_layouts/15/Doc.aspx suffix
            site_prefix = path.split("/_layouts/15/", 1)[0]
            for marker in ("/:x:/r/", "/:x:/p/", "/:x:/s/", "/:x:/g/"):
                if marker in site_prefix.lower():
                    idx = site_prefix.lower().index(marker)
                    site_prefix = "/" + site_prefix[idx + len(marker) :].lstrip("/")
                    break
            direct_path = f"{site_prefix.rstrip('/')}/Documents/{quote(filename)}"
            return urlunsplit((parts.scheme, parts.netloc, direct_path, "", ""))

    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _extract_filename_from_url(url: str) -> str:
    path = urlsplit(url).path
    return unquote(path.rsplit("/", 1)[-1]).strip().lower()


def _find_last_non_empty_row_com(ws: Any, max_col: int = 12) -> int:
    """Find the exact last non-empty row in columns A..L on a COM worksheet."""
    used_rows = ws.UsedRange.Rows.Count + ws.UsedRange.Row - 1
    if used_rows < 2:
        return 1

    raw = ws.Range(ws.Cells(1, 1), ws.Cells(used_rows, max_col)).Value
    if raw is None:
        return 1
    if not isinstance(raw, tuple):
        return 1

    # Single-row range comes back as 1D tuple; multi-row as tuple of tuples
    rows = raw if (raw and isinstance(raw[0], tuple)) else (raw,)
    for idx in range(len(rows) - 1, -1, -1):
        row_vals = rows[idx]
        if any(v is not None and str(v).strip() != "" for v in row_vals):
            return idx + 1
    return 1


def _open_sharepoint_workbook(url: str, read_only: bool) -> tuple[Any, Any, bool, bool]:
    """Open or attach to a SharePoint workbook via Excel COM.

    Returns (excel_app, workbook, should_close_wb, should_quit_app).
    """
    try:
        import win32com.client  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "pywin32 is required for direct SharePoint access on Windows. "
            "Run 'pip install pywin32' or restart via run_app.bat."
        ) from exc

    direct_url = normalize_sharepoint_url(url)
    target_name = _extract_filename_from_url(direct_url)
    direct_lower = unquote(direct_url).lower()

    # 1. Check if the workbook is already open in a running Excel Desktop session
    try:
        active_excel = win32com.client.GetActiveObject("Excel.Application")
        for wb in active_excel.Workbooks:
            wb_name = str(wb.Name).strip().lower()
            wb_full = unquote(str(wb.FullName)).strip().lower()
            if wb_full == direct_lower or wb_name == target_name:
                if not read_only and wb.ReadOnly:
                    raise PermissionError(
                        "The SharePoint workbook is currently open in Excel as Read-Only. "
                        "Click 'Edit Workbook' in Excel or close it, then try again."
                    )
                return active_excel, wb, False, False
    except PermissionError:
        raise
    except Exception:  # noqa: BLE001
        pass

    # 2. Launch an isolated Excel Desktop instance (minimized, NOT hidden, so M365 SSO
    #    prompts never hang invisibly) and disable macro/alert popups.
    excel = win32com.client.DispatchEx("Excel.Application")
    excel.Visible = True
    excel.DisplayAlerts = False
    try:
        excel.WindowState = -4140  # xlMinimized
    except Exception:  # noqa: BLE001
        pass
    try:
        excel.AskToUpdateLinks = False
        excel.AutomationSecurity = 3  # msoAutomationSecurityForceDisable
    except Exception:  # noqa: BLE001
        pass

    try:
        wb = excel.Workbooks.Open(
            direct_url,
            UpdateLinks=0,
            ReadOnly=read_only,
            Notify=False,
        )
    except Exception as exc:  # noqa: BLE001
        try:
            excel.Quit()
        except Exception:  # noqa: BLE001
            pass
        raise RuntimeError(
            f"Excel Desktop could not open SharePoint file:\n{direct_url}\n\n"
            f"Details: {exc}\n\n"
            "Make sure you are signed into Microsoft 365 / Versigent in Excel Desktop, "
            "or click 'Browse Local...' to use a local/OneDrive-synced .xlsx copy."
        ) from exc

    return excel, wb, True, True


def read_m6_rows_from_sharepoint(url: str) -> tuple[list[tuple[Any, ...]], int]:
    """Read all rows (row 2..last_row, columns A..L) from M6 on SharePoint via Excel COM."""
    import pythoncom  # type: ignore[import-not-found]

    pythoncom.CoInitialize()
    excel = None
    wb = None
    should_close_wb = False
    should_quit_app = False
    try:
        excel, wb, should_close_wb, should_quit_app = _open_sharepoint_workbook(
            url, read_only=True
        )
        try:
            ws = wb.Worksheets(TARGET_SHEET_NAME)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(
                f"Worksheet '{TARGET_SHEET_NAME}' not found in SharePoint workbook."
            ) from exc

        last_row = _find_last_non_empty_row_com(ws, max_col=12)
        if last_row < 2:
            return [], 1

        raw = ws.Range(ws.Cells(2, 1), ws.Cells(last_row, 12)).Value
        if raw is None:
            return [], last_row
        rows_list = (
            [tuple(r) for r in raw]
            if (isinstance(raw, tuple) and raw and isinstance(raw[0], tuple))
            else [tuple(raw)]
        )
        return rows_list, last_row
    finally:
        if should_close_wb and wb is not None:
            try:
                wb.Close(SaveChanges=False)
            except Exception:  # noqa: BLE001
                pass
        if should_quit_app and excel is not None:
            try:
                excel.Quit()
            except Exception:  # noqa: BLE001
                pass
        pythoncom.CoUninitialize()


def append_rows_to_sharepoint_m6(url: str, rows: list[InterventionRow]) -> list[int]:
    """Append validated InterventionRow objects directly to M6 on SharePoint via Excel COM."""
    if not rows:
        return []

    import pythoncom  # type: ignore[import-not-found]

    pythoncom.CoInitialize()
    excel = None
    wb = None
    should_close_wb = False
    should_quit_app = False
    try:
        excel, wb, should_close_wb, should_quit_app = _open_sharepoint_workbook(
            url, read_only=False
        )
        if wb.ReadOnly:
            raise PermissionError(
                "SharePoint opened the workbook in Read-Only mode (someone else may have it locked "
                "or you may need Edit permissions)."
            )

        try:
            ws = wb.Worksheets(TARGET_SHEET_NAME)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(
                f"Worksheet '{TARGET_SHEET_NAME}' not found in SharePoint workbook."
            ) from exc

        last_row = _find_last_non_empty_row_com(ws, max_col=12)
        template_row = last_row if last_row >= 2 else None
        template_height = (
            ws.Rows(template_row).RowHeight if template_row is not None else None
        )

        written_rows: list[int] = []
        next_row = last_row + 1

        for row in rows:
            values = row.to_excel_values()
            # Strictly enforce Column J (Timing) empty
            values[9] = None

            target_range = ws.Range(ws.Cells(next_row, 1), ws.Cells(next_row, 12))
            if template_row is not None:
                source_range = ws.Range(
                    ws.Cells(template_row, 1), ws.Cells(template_row, 12)
                )
                source_range.Copy()
                target_range.PasteSpecial(Paste=XL_PASTE_FORMATS)
                if template_height is not None:
                    ws.Rows(next_row).RowHeight = template_height

            for col_idx, val in enumerate(values, start=1):
                cell = ws.Cells(next_row, col_idx)
                cell.Value = val
                if col_idx == 9:
                    cell.NumberFormat = "0"

            written_rows.append(next_row)
            next_row += 1

        try:
            excel.CutCopyMode = False
        except Exception:  # noqa: BLE001
            pass

        wb.Save()
        return written_rows
    finally:
        if should_close_wb and wb is not None:
            try:
                wb.Close(SaveChanges=False)
            except Exception:  # noqa: BLE001
                pass
        if should_quit_app and excel is not None:
            try:
                excel.Quit()
            except Exception:  # noqa: BLE001
                pass
        pythoncom.CoUninitialize()
