#!/usr/bin/env python3
"""Build research/scan_20261128/value_scan_20261128.xlsx, the workbook of the value scan of 28.11.2026
(United States and Israel, prices of 27.11.2026, Charter Revision 4).

Nothing in the workbook is retyped. Every figure comes from the scan's own files in this folder:
  scan_inputs.json                      dated rates, index levels and the re-priced studied names
  us_funnel.csv, il_funnel.csv          one status per security (the screen's funnel)
  us_candidates.csv, il_candidates.csv  the names that passed a lens or a route, or sit on a watchlist
  triage/ten_minute.csv                 the ten-minute test on the reading lists
  triage/triage_results.csv             the thirty-minute read and its challenge
Ratios (price to value, the price that leaves the margin, index moves, hurdles, counts) are live formulas.
The "בדיקות" sheet compares the formula results with the figures the triage scripts printed.

Colours: blue = an input taken from the files; black = a formula; green = a link to another sheet.

Run from the repository root, then recalculate the formulas (LibreOffice or Excel):
    python3 -I research/scan_20261128/build_scan_workbook.py
"""
from __future__ import annotations

import csv
import json
import pathlib
from collections import Counter

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "value_scan_20261128.xlsx"

FONT = "Arial"
BLUE, BLACK, GREEN, WHITE = "0000FF", "000000", "008000", "FFFFFF"
FILL_TITLE = PatternFill("solid", fgColor="1F4E78")
FILL_HEAD = PatternFill("solid", fgColor="DDEBF7")
FILL_SECTION = PatternFill("solid", fgColor="EDEDED")
FILL_ADV = PatternFill("solid", fgColor="E2EFDA")
FILL_WATCH = PatternFill("solid", fgColor="FFF2CC")
FILL_SOFT = PatternFill("solid", fgColor="FCE4D6")

NF_INT = '#,##0;(#,##0);"-"'
NF_2 = '#,##0.00;(#,##0.00);"-"'
NF_3 = '#,##0.000;(#,##0.000);"-"'
NF_PCT = '0.0%;-0.0%;0.0%'
NF_PCT2 = '0.00%;-0.00%;0.00%'
NF_X = '0.00"x"'

VERDICT_HE = {"ADVANCE": "למחקר מלא", "WATCH": "מעקב", "DROP": "נפסל", "TOO_HARD": "קשה מדי",
              "go": "עבר", "no": "נפסל", "too_hard": "קשה מדי"}
MARKET_HE = {"us": 'ארה"ב', "il": "ישראל"}


# =====================================================================================================
# loading
# =====================================================================================================
def read_csv(path: pathlib.Path) -> list[dict]:
    """Read a CSV whose first line may be a '#' comment (the scan's files carry one)."""
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        lines = f.read().splitlines()
    if lines and lines[0].lstrip('"').startswith("#"):
        lines = lines[1:]
    return list(csv.DictReader(lines))


def num(x):
    """A float from a CSV cell, or None when the cell is empty or not a finite number."""
    if x is None:
        return None
    s = str(x).strip()
    if s == "" or s.lower() in ("nan", "none", "inf", "-inf"):
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v == v and abs(v) != float("inf") else None


# =====================================================================================================
# a sheet with a few writing helpers
# =====================================================================================================
class Sheet:
    def __init__(self, wb: Workbook, title: str, widths: list[float], rtl: bool = True):
        self.ws = wb.create_sheet(title)
        self.title = title
        self.ws.sheet_view.rightToLeft = rtl
        for i, w in enumerate(widths, start=1):
            self.ws.column_dimensions[get_column_letter(i)].width = w
        self.ws.page_setup.orientation = "landscape"
        self.ws.page_setup.paperSize = self.ws.PAPERSIZE_A4
        self.ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        self.ws.page_setup.fitToWidth = 1
        self.ws.page_setup.fitToHeight = 0
        self.row = 1

    def ref(self, cell: str) -> str:
        col = "".join(ch for ch in cell if ch.isalpha())
        rw = "".join(ch for ch in cell if ch.isdigit())
        return f"'{self.title}'!${col}${rw}"

    def put(self, cell: str, value, *, nf: str | None = None, color: str | None = None, bold: bool = False,
            fill: PatternFill | None = None, comment: str | None = None, wrap: bool = False, italic: bool = False,
            size: int = 10, halign: str | None = None):
        c = self.ws[cell]
        c.value = value
        if color is None:
            if isinstance(value, str) and value.startswith("="):
                color = GREEN if "!" in value else BLACK
            elif isinstance(value, bool) or isinstance(value, (int, float)):
                color = BLUE
            else:
                color = BLACK
        c.font = Font(name=FONT, size=size, bold=bold, italic=italic, color=color)
        if nf:
            c.number_format = nf
        if fill:
            c.fill = fill
        if wrap or halign:
            c.alignment = Alignment(wrap_text=wrap, vertical="top", horizontal=halign)
        if comment:
            text = comment if len(comment) <= 1500 else comment[:1497] + "..."
            cm = Comment(text, "scan")
            cm.width = 360
            cm.height = min(60 + 15 * (len(text) // 55 + text.count("\n")), 420)
            c.comment = cm
        return c

    def title_rows(self, title: str, subtitle: str | None = None, span: int = 8):
        self.put("A1", title, bold=True, size=14, color=WHITE, fill=FILL_TITLE)
        for i in range(2, span + 1):
            self.ws.cell(row=1, column=i).fill = FILL_TITLE
        if subtitle:
            self.put("A2", subtitle, italic=True)
        self.row = 4

    def section(self, text: str, span: int = 8):
        r = self.row
        self.put(f"A{r}", text, bold=True, fill=FILL_SECTION)
        for i in range(2, span + 1):
            self.ws.cell(row=r, column=i).fill = FILL_SECTION
        self.row += 1

    def header(self, labels: list[str], wrap: bool = True) -> int:
        r = self.row
        for i, lab in enumerate(labels, start=1):
            self.put(f"{get_column_letter(i)}{r}", lab, bold=True, fill=FILL_HEAD, wrap=wrap)
        self.row += 1
        return r

    def line(self, label: str, value, *, nf: str | None = None, note: str | None = None, comment: str | None = None,
             bold: bool = False) -> str:
        """label in A, value in B, note in C; returns the value cell address."""
        r = self.row
        self.put(f"A{r}", label, bold=bold, halign="right")     # mixed Hebrew and Latin labels stay on the right edge
        self.put(f"B{r}", value, nf=nf, comment=comment, bold=bold)
        if note:
            self.put(f"C{r}", note, italic=True)
        self.row += 1
        return f"B{r}"

    def text(self, text: str, *, italic: bool = False, bold: bool = False):
        self.put(f"A{self.row}", text, italic=italic, bold=bold)
        self.row += 1

    def blank(self, n: int = 1):
        self.row += n


def col(i: int) -> str:
    return get_column_letter(i)


# =====================================================================================================
# sheets
# =====================================================================================================
def build_markets(wb: Workbook, inp: dict) -> tuple[Sheet, dict]:
    S = Sheet(wb, "שווקים", [30, 14, 14, 14, 14, 16, 16, 16, 44])
    S.title_rows("מה קרה בשווקים: 6.10.2026 עד 27.11.2026", "רמות סגירה מהמקורות הרשומים; השינויים הם נוסחאות", span=9)
    refs: dict = {}
    S.section('ארה"ב: רמות סגירה', span=9)
    dates = ["2026-10-06", "2026-11-13", "2026-11-20", "2026-11-27"]
    S.header(["מדד", "6.10.2026 (שיא)", "13.11.2026", "20.11.2026 (שפל)", "27.11.2026", "מהשיא לשפל",
              "מהשפל עד 27.11", "מהשיא עד 27.11", "מקור"])
    for key in ("COMP", "NDX", "SPY"):
        r = S.row
        lv = inp["us_indices"][key]["levels"]
        S.put(f"A{r}", {"COMP": "נאסד\"ק מורכב", "NDX": "נאסד\"ק 100", "SPY": "SPY (תעודה על S&P 500)"}[key])
        for j, d in enumerate(dates):
            S.put(f"{col(2 + j)}{r}", lv[d], nf=NF_2)
        S.put(f"F{r}", f"=D{r}/B{r}-1", nf=NF_PCT)
        S.put(f"G{r}", f"=E{r}/D{r}-1", nf=NF_PCT)
        S.put(f"H{r}", f"=E{r}/B{r}-1", nf=NF_PCT)
        S.put(f"I{r}", inp["us_indices"][key]["source"])
        refs[key] = {"peak_trough": S.ref(f"F{r}"), "rebound": S.ref(f"G{r}"), "total": S.ref(f"H{r}")}
        S.row += 1
    S.text("רמת S&P 500 עצמה לא הייתה זמינה ממקור ראשי; SPY משמש כקירוב לשינוי באחוזים.", italic=True)
    S.blank()
    S.section("ישראל: מדדי הבורסה ב-27.11.2026", span=9)
    S.header(["מדד", "רמה", "שינוי מתחילת החודש", "שינוי מתחילת השנה", "שיא 52 שבועות", "מרחק מהשיא", "", "", "מקור"])
    for key, v in inp["il_indices"].items():
        r = S.row
        S.put(f"A{r}", {"TA-35": 'ת"א 35', "TA-125": 'ת"א 125', "TA All-Share": 'ת"א All-Share'}.get(key, key))
        S.put(f"B{r}", v["level"], nf=NF_2)
        S.put(f"C{r}", v["month_to_date_pct"] / 100, nf=NF_PCT2, comment="כפי שמוצג בביזפורטל, מסגירת 31.10.2026")
        S.put(f"D{r}", v["ytd_pct"] / 100, nf=NF_PCT2)
        S.put(f"E{r}", v["high_52w"], nf=NF_2)
        S.put(f"F{r}", f"=B{r}/E{r}-1", nf=NF_PCT)
        S.put(f"I{r}", v["source"])
        refs[key] = {"mtd": S.ref(f"C{r}"), "from_high": S.ref(f"F{r}")}
        S.row += 1
    S.blank()
    S.section("שער הדולר", span=9)
    u = inp["rates"]["usd_ils"]
    a = S.line("שער יציג 3.11.2026", u["value_on_or_before_2026_11_03"], nf=NF_3, note="בנק ישראל")
    b = S.line("שער יציג 27.11.2026", u["value"], nf=NF_3, note="בנק ישראל")
    c = S.line("שינוי", f"={b}/{a}-1", nf=NF_PCT)
    refs["usd"] = {"now": S.ref(b), "chg": S.ref(c)}
    return S, refs


def studied_status_he(status: str) -> str:
    if status.startswith("unchanged (NO_THESIS)"):
        return "ללא שינוי (המחקר לא מצא תזה)"
    if status.startswith("unchanged"):
        return "ללא שינוי"
    if "below base" in status:
        return "המחיר ירד אל מתחת לשווי הבסיס, עדיין מעל קו הקנייה"
    if "below the bear value" in status:
        return "המחיר מתחת לתרחיש הפסימי, עדיין מעל קו הקנייה"
    return status


def build_studied(wb: Workbook, inp: dict) -> Sheet:
    S = Sheet(wb, "חברות שנחקרו", [34, 9, 12, 13, 13, 12, 13, 13, 12, 12, 12, 14, 52])
    S.title_rows("שש החברות שכבר נחקרו, במחיר העדכני",
                 "השווי וקו הקנייה הם של המחקר המקורי ולא חושבו מחדש; היחסים הם נוסחאות", span=13)
    S.header(["חברה", "מטבע", "תאריך המחקר", "מחיר במחקר", "מחיר עכשיו", "תאריך המחיר", "שווי בסיס במחקר",
              "קו קנייה במחקר", "שינוי מאז המחקר", "מחיר / שווי בסיס", "מחיר / קו קנייה", "ירידה נדרשת לקו הקנייה", "מצב"])
    for n in inp["studied"]:
        r = S.row
        S.put(f"A{r}", n["name"], comment=f"{n['identifier']}\n{n['study_files']}\n{n['method_library']}")
        S.put(f"B{r}", n["currency"])
        S.put(f"C{r}", n["study_date"])
        S.put(f"D{r}", n["study_price"], nf=NF_3)
        unverified = "UNVERIFIED" in n["price_status"]
        S.put(f"E{r}", n["current_price"], nf=NF_3, fill=FILL_SOFT if unverified else None,
              comment=f"{n['price_source']}\n{n['price_status']}")
        S.put(f"F{r}", n["price_date"])
        S.put(f"G{r}", n["value_base"], nf=NF_3)
        S.put(f"I{r}", f"=E{r}/D{r}-1", nf=NF_PCT)
        S.put(f"J{r}", f"=E{r}/G{r}", nf=NF_X)
        if n["buy_line"] is not None:
            S.put(f"H{r}", n["buy_line"], nf=NF_3)
            S.put(f"K{r}", f"=E{r}/H{r}", nf=NF_X)
            S.put(f"L{r}", f"=H{r}/E{r}-1", nf=NF_PCT)
        else:
            S.put(f"H{r}", "אין (NO_THESIS)")
            S.put(f"K{r}", "אין קו")
            S.put(f"L{r}", "אין קו")
        S.put(f"M{r}", studied_status_he(n["status"]), comment=n["status_reason"])
        S.row += 1
    S.blank()
    S.text("תא כתום: מחיר ממקור משני או מהעיתונות, לא מאומת מול הבורסה.", italic=True)
    S.text("המחקרים של אוקטובר (Alphabet, Samsung, אלומה, Thor) נעשו בשיטות הישנות ולא עברו שער CIO; קלטיהם לא אומתו מול הדוחות.",
           italic=True)
    return S


def build_triage(wb: Workbook, rows: list[dict]) -> tuple[Sheet, list]:
    S = Sheet(wb, "קריאה ראשונית", [9, 11, 9, 30, 18, 14, 7, 9, 8, 11, 12, 11, 11, 11, 10, 11, 12, 12, 12, 13, 13, 12, 46, 46, 46, 40])
    S.title_rows("קריאה ראשונית (שלב 3 בסולם החוקה): רשומה רב-שנתית, טווח שווי, בדיקה נגדית",
                 "הערכות ראשוניות ולא מחקר מלא. 'למחקר מלא' אינו המלצת קנייה: החוקה מתירה רכישה רק אחרי מחקר מלא ושער.", span=26)
    hdr = ["שוק", "מזהה", "סימול", "חברה", "הכרעה סופית", "הכרעה ראשונה", "מסלול", "מדרגה", "מטבע", "מחיר", "תאריך המחיר",
           "שווי נמוך", "שווי בסיס (קורא ראשון)", "שווי גבוה", "מרווח נדרש", "מחיר / שווי בסיס",
           "מחיר מרבי לרכישה (קורא ראשון)", "שווי בסיס לפי הבודק", "מחיר מרבי לפי הבודק", "מחיר מרבי סופי",
           "שינוי מחיר נדרש עד המחיר המרבי", "מחיר / שווי הבודק", "למה זה זול", "ההתנגדות החזקה ביותר", "נימוק ההכרעה", "מזכר"]
    h = S.header(hdr)
    S.ws.freeze_panes = f"E{h + 1}"
    checks = []
    first = S.row
    for d in rows:
        r = S.row
        fv = d.get("final_verdict", "")
        fill = FILL_ADV if fv == "ADVANCE" else FILL_WATCH if fv == "WATCH" else None
        label = d.get("symbol") or d.get("name")
        S.put(f"A{r}", MARKET_HE.get(d.get("market", ""), d.get("market", "")))
        S.put(f"B{r}", d.get("id", ""))
        S.put(f"C{r}", d.get("symbol", ""))
        S.put(f"D{r}", d.get("name", ""), comment=d.get("business") or None)
        S.put(f"E{r}", f"{fv} ({VERDICT_HE.get(fv, '')})", bold=True, fill=fill)
        S.put(f"F{r}", d.get("first_verdict", ""))
        S.put(f"G{r}", d.get("lane", ""))
        S.put(f"H{r}", d.get("tier", ""))
        S.put(f"I{r}", d.get("currency", ""))
        price, lo, base, hi = num(d.get("price")), num(d.get("value_low")), num(d.get("value_base")), num(d.get("value_high"))
        margin = num(d.get("required_margin_pct"))
        if price is not None:
            S.put(f"J{r}", price, nf=NF_3)
        S.put(f"K{r}", d.get("price_date", ""))
        if lo is not None:
            S.put(f"L{r}", lo, nf=NF_2)
        if base is not None:
            S.put(f"M{r}", base, nf=NF_2, comment=d.get("value_basis") or None)
        if hi is not None:
            S.put(f"N{r}", hi, nf=NF_2)
        if margin is not None:
            S.put(f"O{r}", margin / 100 if margin > 1 else margin, nf=NF_PCT)
        has_first_line = False
        if price is not None and base is not None and base > 0:
            S.put(f"P{r}", f"=J{r}/M{r}", nf=NF_X)
            checks.append((f"{label}: מחיר / שווי בסיס", S.ref(f"P{r}"), num(d.get("price_to_base"))))
            if margin is not None:
                S.put(f"Q{r}", f"=M{r}*(1-O{r})", nf=NF_2)
                has_first_line = True
                checks.append((f"{label}: מחיר מרבי לרכישה (קורא ראשון)", S.ref(f"Q{r}"), num(d.get("max_price_for_margin"))))
        cb, cm = num(d.get("challenge_value_base")), num(d.get("challenge_max_price_for_margin"))
        if cb is not None:
            S.put(f"R{r}", cb, nf=NF_2)
            if price is not None and cb > 0:
                S.put(f"V{r}", f"=J{r}/R{r}", nf=NF_X)
                checks.append((f"{label}: מחיר / שווי הבודק", S.ref(f"V{r}"), num(d.get("challenge_price_to_base"))))
        if cm is not None:
            S.put(f"S{r}", cm, nf=NF_2)
        if cm is not None and has_first_line:
            S.put(f"T{r}", f'=IF(S{r}="",Q{r},S{r})', nf=NF_2)
        elif cm is not None:
            S.put(f"T{r}", f"=S{r}", nf=NF_2)
        elif has_first_line:
            S.put(f"T{r}", f"=Q{r}", nf=NF_2)
        if price is not None and (cm is not None or has_first_line):
            S.put(f"U{r}", f"=T{r}/J{r}-1", nf=NF_PCT)
            pf = num(d.get("price_to_final_max"))
            checks.append((f"{label}: שינוי מחיר נדרש עד המחיר המרבי", S.ref(f"U{r}"), (1 / pf - 1) if pf else None))
        S.put(f"W{r}", d.get("why_cheap", ""), wrap=True)
        S.put(f"X{r}", d.get("strongest_objection", ""), wrap=True)
        S.put(f"Y{r}", d.get("final_reason") or d.get("verdict_reason", ""), wrap=True)
        S.put(f"Z{r}", d.get("memo", ""))
        S.ws.row_dimensions[r].height = 78      # keeps the table scannable; the full text is in the cell
        S.row += 1
    last = S.row - 1
    S.blank()
    S.text("מרווח נדרש: לפי מדרגת העסק בחוקה (d11), כולל תוספות איכות נתונים. מחיר מרבי לרכישה = שווי בסיס × (1 − מרווח).", italic=True)
    S.text("מחיר מרבי סופי: של הבודק הנגדי כשנתן ערך מתוקן, אחרת של הקורא הראשון. שינוי נדרש שלילי פירושו שהמחיר צריך לרדת בשיעור הזה.", italic=True)
    S.text("ירוק = למחקר מלא (ADVANCE). צהוב = מעקב (WATCH): העסק ראוי, המחיר עדיין מעל המחיר המרבי.", italic=True)
    S.rng = (first, last)
    return S, checks


def build_ten(wb: Workbook, rows: list[dict]) -> Sheet:
    S = Sheet(wb, "מבחן 10 דקות", [9, 11, 9, 30, 10, 8, 26, 50, 60, 40, 50, 50])
    S.title_rows("מבחן עשר הדקות על רשימות הקריאה (שלב ראשון בסולם)",
                 "'עבר' פירושו ששווה להקדיש לחברה קריאה של חצי שעה, לא יותר מזה", span=12)
    h = S.header(["שוק", "מזהה", "סימול", "חברה", "הכרעה", "ציון", "מסלול משוער", "העסק", "נימוק", "גורם פוסל",
                  "אירועים מאז תום התקופה", "האם הזול שבסינון מחזיק"])
    S.ws.freeze_panes = f"E{h + 1}"
    first = S.row
    for d in rows:
        r = S.row
        v = d.get("verdict", "")
        S.put(f"A{r}", MARKET_HE.get(d.get("market", ""), d.get("market", "")))
        S.put(f"B{r}", d.get("id", ""))
        S.put(f"C{r}", d.get("symbol", "") if d.get("symbol") != d.get("id") else "")
        S.put(f"D{r}", d.get("name", ""))
        S.put(f"E{r}", f"{v} ({VERDICT_HE.get(v, '')})", bold=(v == "go"), fill=FILL_ADV if v == "go" else None)
        sc = num(d.get("score"))
        if sc is not None:
            S.put(f"F{r}", sc, nf="0")
        S.put(f"G{r}", d.get("lane_guess", ""), wrap=True)
        S.put(f"H{r}", d.get("business_one_line", ""), wrap=True)
        S.put(f"I{r}", d.get("reason", ""), wrap=True)
        S.put(f"J{r}", d.get("disqualifier", ""), wrap=True)
        S.put(f"K{r}", d.get("events_since_period_end", ""), wrap=True)
        S.put(f"L{r}", d.get("screen_data_doubt", ""), wrap=True)
        S.ws.row_dimensions[r].height = 66
        S.row += 1
    S.rng = (first, S.row - 1)
    return S


US_CAND_COLS = [("cik", "CIK"), ("symbol", "סימול"), ("name", "חברה"), ("status", "סטטוס בסינון"), ("lens_ranks", "דירוג במבחנים"),
                ("route", "מסלול"), ("suggested_tier", "מדרגה משוערת"), ("price", "מחיר"), ("price_date", "תאריך המחיר"),
                ("mcap_usd_m", "שווי שוק (מיליוני דולר)"), ("ev_ebit_norm", "EV / EBIT מנורמל"),
                ("roic_tang_med", "תשואה על הון מוחשי (חציון)"), ("ptbv", "מחיר / הון מוחשי"),
                ("base_value_ps", "שווי בסיס מכני למניה"), ("price_to_base", "מחיר / שווי מכני"),
                ("method_spread", "פער בין השיטות"), ("flags", "דגלים")]
IL_CAND_COLS = [("security_no", "מספר נייר"), ("name", "חברה"), ("bp_sector", "ענף"), ("route", "מסלול"), ("in_lists", "רשימות"),
                ("final_status", "סטטוס בסינון"), ("price_ils", "מחיר (ש\"ח)"), ("price_date", "תאריך המחיר"),
                ("mcap_today_k", "שווי שוק (אלפי ש\"ח)"), ("oi_to_ev", "רווח תפעולי / EV"), ("pe_ttm", "מכפיל רווח"),
                ("pb", "מכפיל הון"), ("cfo_to_ni", "תזרים / רווח"), ("eq_to_assets", "הון / מאזן"),
                ("px_vs_52w_high", "מחיר / שיא 52 שבועות"), ("price_to_rough_base", "מחיר / שווי מכני גס"),
                ("suggested_tier", "מדרגה משוערת"), ("flags", "דגלים")]
NUMERIC_COLS = {"price", "mcap_usd_m", "ev_ebit_norm", "roic_tang_med", "ptbv", "base_value_ps", "price_to_base", "method_spread",
                "price_ils", "mcap_today_k", "oi_to_ev", "pe_ttm", "pb", "cfo_to_ni", "eq_to_assets", "px_vs_52w_high",
                "price_to_rough_base"}
# a ratio column written as a live formula when both of its inputs are on the sheet: key -> (numerator key, denominator key)
RATIO_FORMULAS = {"price_to_base": ("price", "base_value_ps")}


def build_candidates(wb: Workbook, title: str, head: str, rows: list[dict], cols: list[tuple[str, str]]) -> tuple[Sheet, list]:
    use = [(k, lab) for k, lab in cols if rows and k in rows[0]]
    S = Sheet(wb, title, [max(10, min(34, len(lab) + 6)) for _, lab in use] or [20])
    S.title_rows(head, "מעבר מבחן סינון הוא סיבה לקרוא על החברה, לא איתות קנייה. הערכים מכניים ולא מחקר.", span=max(len(use), 4))
    checks: list = []
    if not rows:
        S.text("אין שורות.")
        return S, checks
    h = S.header([lab for _, lab in use])
    S.ws.freeze_panes = f"A{h + 1}"
    pos = {k: col(j) for j, (k, _) in enumerate(use, start=1)}
    for d in rows:
        r = S.row
        for k, _ in use:
            v = d.get(k, "")
            n = num(v) if k in NUMERIC_COLS else None
            if k in RATIO_FORMULAS and all(x in pos for x in RATIO_FORMULAS[k]):
                a, b = RATIO_FORMULAS[k]
                na, nb = num(d.get(a)), num(d.get(b))
                if na is not None and nb is not None and nb > 0:
                    S.put(f"{pos[k]}{r}", f"={pos[a]}{r}/{pos[b]}{r}", nf=NF_2)
                    if n is not None and len(checks) < 12:
                        checks.append((f"{d.get('symbol') or d.get('name')}: מחיר / שווי מכני (סינון)", S.ref(f"{pos[k]}{r}"), n))
                    continue
            if n is not None:
                S.put(f"{pos[k]}{r}", n, nf=NF_2)
            else:
                S.put(f"{pos[k]}{r}", "" if str(v).lower() in ("nan", "inf", "-inf") else v)
        S.row += 1
    return S, checks


STATUS_HE = {
    "lens": "עבר מבחן סינון: סיבה לקרוא על החברה",
    "route": "עבר מסלול ייעודי (בנק, ביטוח, נדל\"ן מניב, אשראי): סיבה לקרוא",
    "watchlist": "רשימת מעקב",
    "no_lens": "נבחן ולא עבר אף מבחן",
    "no_facts": "אין נתוני XBRL זמינים",
    "below_floor": "מתחת לרצפת הסחירות",
    "liquidity_unmeasured": "הסחירות לא נמדדה",
    "excluded": "הוחרג לפי כללי הסינון",
    "dropped_by_design": "לא נסרק במכוון",
    "quarantined": "בהסגר: נתון חסר או חשוד, לא נפסל ולא עבר",
    "routed_no_mechanical_list": "מסלול בלי רשימה מכנית",
    "route_no_pass": "נבחן במסלול ייעודי ולא עבר",
    "no_identifier": "שורה חסויה בקובץ המקור, ללא מזהה",
    "bizportal_page_missing": "דף הנייר לא נמצא",
}
DETAIL_HE = {
    "chronic_dilution": "דילול כרוני", "history_gate": "היסטוריה קצרה מדי", "out_of_mandate": "מחוץ למנדט",
    "fund": "קרן", "spac": "SPAC", "neg_equity_debt": "הון שלילי עם חוב", "stale": "דוחות ישנים", "trust": "נאמנות",
    "preferred": "מניית בכורה", "debt": "נייר חוב", "unit": "יחידה", "shell": "שלד בורסאי", "security_type": "סוג נייר",
    "price_undated": "מחיר בלי תאריך מסחר", "nonpositive_equity": "הון לא חיובי", "persistent_losses": "הפסדים מתמשכים",
    "pre_profit_biotech": "ביוטק לפני רווח", "operating_loss_ttm": "הפסד תפעולי בשנה האחרונה",
    "ifrs_not_loaded": "מדווחת IFRS, הנתונים לא נטענו", "holdco_nav_not_built": "חברת אחזקות, NAV לא נבנה",
    "routing_undetermined": "מסלול לא נקבע", "late_filer": "מאחרת בדיווח", "identity_fail": "זהות חשבונאית לא מתקיימת",
    "developer": "יזמות נדל\"ן", "exploration": "חיפושי נפט וגז", "biotech": "ביוטק", "income_property": "נדל\"ן מניב",
    "holdco": "חברת אחזקות", "bank": "בנק", "insurer": "ביטוח", "nonbank_credit": "אשראי חוץ-בנקאי",
    "temporary_problem": "ירידה חדה עם רווח תפעולי", "price": "איכות טובה, המחיר גבוה מדי", "ttm_incomplete": "שנה נגררת חלקית",
    "ptp_withholding_nonUS": "שותפות עם ניכוי מס במקור",
    "dual_listed_screen_on_us_filing": "דואלית, יש לסרוק לפי הדיווח האמריקאי", "debt_missing": "חוב חסר",
}


def status_he(s: str) -> str:
    head, _, detail = s.partition(":")
    head = head.strip()
    base = STATUS_HE.get(head, "")
    d = DETAIL_HE.get(detail.strip().split(" ")[0], "") if detail and head not in ("lens", "route") else ""
    if head == "watchlist" and not d:
        d = DETAIL_HE["price"]
    return f"{base} ({d})" if base and d else base


def group_status(s: str) -> str:
    if s.startswith("lens:"):
        return "lens: עבר מבחן סינון"
    if s.startswith("route:"):
        return "route: עבר מסלול ייעודי (בנק, ביטוח, נדל\"ן, אחזקות, אשראי)"
    return s


def build_funnel(wb: Workbook, us: list[dict], il: list[dict]) -> tuple[Sheet, dict]:
    S = Sheet(wb, "משפך", [44, 10, 58, 3, 44, 10, 58])
    S.title_rows("המשפך: סטטוס אחד לכל נייר", "ספירה מתוך us_funnel.csv ו-il_funnel.csv; הסכומים הם נוסחאות", span=7)
    refs = {}
    r0 = S.row
    for off, (name, rows, key) in enumerate((('ארה"ב', us, "status"), ("ישראל", il, "final_status"))):
        c1, c2, c3 = col(1 + 4 * off), col(2 + 4 * off), col(3 + 4 * off)
        k = key if rows and key in rows[0] else "status"
        cnt = Counter(group_status(d.get(k, "")) for d in rows)
        r = r0
        S.put(f"{c1}{r}", name, bold=True, fill=FILL_HEAD)
        S.put(f"{c2}{r}", "ניירות", bold=True, fill=FILL_HEAD)
        S.put(f"{c3}{r}", "פירוש", bold=True, fill=FILL_HEAD)
        r += 1
        first = r
        pass_rows = []
        for st, n in sorted(cnt.items(), key=lambda t: -t[1]):
            S.put(f"{c1}{r}", st)
            S.put(f"{c2}{r}", n, nf=NF_INT)
            S.put(f"{c3}{r}", status_he(st))
            if st.startswith(("lens:", "route:")):
                pass_rows.append(r)
            r += 1
        last = r - 1
        S.put(f"{c1}{r}", "סך הכול", bold=True)
        S.put(f"{c2}{r}", f"=SUM({c2}{first}:{c2}{last})", nf=NF_INT, bold=True)
        refs[name] = {"total": S.ref(f"{c2}{r}"),
                      "passed": "=" + "+".join(S.ref(f"{c2}{x}") for x in pass_rows) if pass_rows else 0}
        S.row = max(S.row, r + 1)
    return S, refs


def build_summary(wb: Workbook, inp: dict, mref: dict, fref: dict, T: Sheet, N: Sheet) -> Sheet:
    S = Sheet(wb, "סיכום", [46, 16, 70])
    S.title_rows('סריקת ערך 28.11.2026: ארה"ב וישראל במחירי 27.11.2026',
                 "לפי חוקת הקרן (מהדורה 4): שיעור סף 10%, מרווח ביטחון לפי מדרגת העסק", span=3)
    S.section("שיעורי הסף", span=3)
    r = inp["rates"]
    a = S.line('תשואת אג"ח ארה"ב ל-10 שנים', r["us_10y"]["value_pct"] / 100, nf=NF_PCT2, note=f"{r['us_10y']['date']}; {r['us_10y']['source']}")
    S.line("שיעור הסף בדולר", f"=MAX(0.1,{a}+0.03)", nf=NF_PCT2, note="r = הגבוה מבין 10% לבין התשואה ל-10 שנים ועוד 3 נקודות")
    b = S.line('תשואת אג"ח ממשלת ישראל ל-10 שנים', r["il_10y"]["value_pct"] / 100, nf=NF_PCT2,
               note=f"{r['il_10y']['date']}; אג\"ח שקלית 0537, ביזפורטל (אג\"ח יחידה)")
    S.line("שיעור הסף בשקל", f"=MAX(0.1,{b}+0.03)", nf=NF_PCT2)
    S.blank()
    S.section("השווקים", span=3)
    S.line('נאסד"ק מורכב: מהשיא (6.10) לשפל (20.11)', "=" + mref["COMP"]["peak_trough"], nf=NF_PCT)
    S.line('נאסד"ק מורכב: מהשפל עד 27.11', "=" + mref["COMP"]["rebound"], nf=NF_PCT)
    S.line("S&P 500 (לפי SPY): מהשיא לשפל", "=" + mref["SPY"]["peak_trough"], nf=NF_PCT)
    S.line("S&P 500 (לפי SPY): מהשפל עד 27.11", "=" + mref["SPY"]["rebound"], nf=NF_PCT)
    if "TA-125" in mref:
        S.line('ת"א 125: שינוי מתחילת נובמבר', "=" + mref["TA-125"]["mtd"], nf=NF_PCT2)
        S.line('ת"א 125: מרחק משיא 52 שבועות', "=" + mref["TA-125"]["from_high"], nf=NF_PCT)
    S.line("שער הדולר 27.11.2026", "=" + mref["usd"]["now"], nf=NF_3)
    S.line("שינוי שער הדולר מאז 3.11.2026", "=" + mref["usd"]["chg"], nf=NF_PCT)
    S.blank()
    S.section("המשפך", span=3)
    for name in ('ארה"ב', "ישראל"):
        S.line(f"{name}: ניירות שנסרקו", "=" + fref[name]["total"], nf=NF_INT)
        p = fref[name]["passed"]
        S.line(f"{name}: עברו מבחן סינון או מסלול", p, nf=NF_INT, note="סיבה לקרוא, לא איתות קנייה")
    S.blank()
    S.section("הקריאה", span=3)
    n1, n2 = N.rng
    if n2 >= n1:
        S.line("נבדקו במבחן עשר הדקות", f"=COUNTA('{N.title}'!$E${n1}:$E${n2})", nf=NF_INT)
        S.line("עברו את מבחן עשר הדקות", f"=COUNTIF('{N.title}'!$E${n1}:$E${n2},\"go*\")", nf=NF_INT)
    t1, t2 = T.rng
    if t2 >= t1:
        S.line("נקראו לעומק ונבדקו בבדיקה נגדית", f"=COUNTA('{T.title}'!$E${t1}:$E${t2})", nf=NF_INT)
        for code in ("ADVANCE", "WATCH", "DROP", "TOO_HARD"):
            S.line(f"הכרעה סופית {code} ({VERDICT_HE[code]})", f"=COUNTIF('{T.title}'!$E${t1}:$E${t2},\"{code}*\")", nf=NF_INT)
    S.blank()
    S.text("אף שורה בקובץ אינה המלצת קנייה. החוקה מתירה רכישה רק אחרי מחקר מלא ושער CIO.", bold=True)
    return S


def build_checks(wb: Workbook, checks: list) -> Sheet:
    S = Sheet(wb, "בדיקות", [52, 16, 16, 14, 10])
    S.title_rows("בדיקות: תוצאת הנוסחה מול הערך שהדפיסו תסריטי הקריאה", "הפרש של עד 1% נובע מעיגול הערכים שנמסרו", span=5)
    h = S.header(["בדיקה", "נוסחה בגיליון", "ערך מהתסריט", "הפרש יחסי", "תקין"])
    first = S.row
    for label, ref, val in checks:
        if val is None:
            continue
        r = S.row
        S.put(f"A{r}", label)
        S.put(f"B{r}", "=" + ref, nf=NF_3)
        S.put(f"C{r}", val, nf=NF_3)
        S.put(f"D{r}", f"=IF(C{r}=0,0,B{r}/C{r}-1)", nf=NF_PCT2)
        S.put(f"E{r}", f'=IF(ABS(D{r})<=0.01,"כן","לא")')
        S.row += 1
    last = S.row - 1
    S.blank()
    if last >= first:
        S.line("בדיקות שאינן תקינות", f'=COUNTIF(E{first}:E{last},"לא")', nf="0")
    else:
        S.text("אין ערכים להשוואה.")
    return S


def build_sources(wb: Workbook, inp: dict) -> Sheet:
    S = Sheet(wb, "מקורות ומגבלות", [150])
    S.title_rows("מקורות ומגבלות", span=1)
    lines = [
        ("מקורות", None),
        ('מחירי ארה"ב: Nasdaq (מחיר אחרון), רובם מ-27.11.2026, יום מסחר מקוצר. נתונים כספיים: דיווחי XBRL ב-SEC (frames ו-companyfacts).', 0),
        ("מחירי ישראל: ביזפורטל, 27.11.2026. נתונים כספיים: טבלאות חמשת הרבעונים האחרונים בביזפורטל (נתוני ספק, לא הדוחות עצמם).", 0),
        (f"תשואת אג\"ח ארה\"ב ל-10 שנים: {inp['rates']['us_10y']['value_pct']}% ב-{inp['rates']['us_10y']['date']} (משרד האוצר האמריקאי).", 0),
        (f"תשואת אג\"ח ישראל ל-10 שנים: {inp['rates']['il_10y']['value_pct']}% ב-{inp['rates']['il_10y']['date']} (אג\"ח שקלית 0537, ביזפורטל).", 0),
        (f"שער הדולר: {inp['rates']['usd_ils']['value']} ב-{inp['rates']['usd_ils']['date']} (בנק ישראל).", 0),
        ("", 0),
        ("מגבלות", None),
        ("הסריקה המכנית נבנתה מחדש בענן מנתונים ציבוריים; מערכת הסינון המלאה של הקרן נמצאת במחשב המקומי ולא שימשה כאן.", 0),
        ("ישראל: חמישה רבעונים בלבד ונתוני ספק שלא אומתו מול הדוחות. מאיה ואתר הבורסה אינם נגישים מהענן.", 0),
        ('ארה"ב: מסמכי הדיווח עצמם (www.sec.gov) אינם נגישים מהענן; נוסח הדוחות נקרא דרך אתרי החברות ואתרי מראה.', 0),
        ("חברות זרות שמדווחות לפי IFRS, ומבנים שהסינון אינו יודע להעריך (יזמות, חיפושי נפט, ביוטק), לא נסרקו ומסומנים כך במשפך.", 0),
        ("ערכי השווי בגיליון 'קריאה ראשונית' הם הערכות של שלב הקריאה, לא תוצאה של מחקר מלא עם 60 סעיפי הבדיקה ושער CIO.", 0),
        ("מחירי Samsung ו-Thor בגיליון 'חברות שנחקרו' הם מהעיתונות ולא אומתו מול הבורסה.", 0),
    ]
    for text, kind in lines:
        if kind is None:
            S.section(text, span=1)
        else:
            S.put(f"A{S.row}", text, wrap=True)
            S.row += 1
    return S


def main() -> None:
    inp = json.loads((HERE / "scan_inputs.json").read_text(encoding="utf-8"))
    us_f, il_f = read_csv(HERE / "us_funnel.csv"), read_csv(HERE / "il_funnel.csv")
    us_c, il_c = read_csv(HERE / "us_candidates.csv"), read_csv(HERE / "il_candidates.csv")
    ten, tri = read_csv(HERE / "triage" / "ten_minute.csv"), read_csv(HERE / "triage" / "triage_results.csv")

    wb = Workbook()
    wb.remove(wb.active)
    summary_placeholder = wb.create_sheet("סיכום")          # keeps the summary first; rebuilt below
    M, mref = build_markets(wb, inp)
    build_studied(wb, inp)
    T, checks = build_triage(wb, tri)
    N = build_ten(wb, ten)
    _, c_us = build_candidates(wb, 'מועמדות ארה"ב'.replace('"', ""), 'ארה"ב: החברות שעברו מבחן סינון או נמצאות ברשימת מעקב', us_c, US_CAND_COLS)
    build_candidates(wb, "מועמדות ישראל", "ישראל: החברות שעברו מבחן סינון או נמצאות ברשימת מעקב", il_c, IL_CAND_COLS)
    checks = checks + c_us
    F, fref = build_funnel(wb, us_f, il_f)
    build_checks(wb, checks)
    build_sources(wb, inp)
    wb.remove(summary_placeholder)
    S = build_summary(wb, inp, mref, fref, T, N)
    wb.move_sheet(S.ws, offset=-(len(wb.sheetnames) - 1))
    wb.active = 0
    wb.save(OUT)
    print(f"wrote {OUT.relative_to(HERE.parents[1])}: sheets {wb.sheetnames}; triage rows {len(tri)}, ten-minute rows {len(ten)}, "
          f"US candidates {len(us_c)}, IL candidates {len(il_c)}, checks {sum(1 for c in checks if c[2] is not None)}")


if __name__ == "__main__":
    main()
