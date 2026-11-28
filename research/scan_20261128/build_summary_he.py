#!/usr/bin/env python3
"""Write research/scan_20261128/scan_summary_he.md, the Hebrew summary of the value scan of 28.11.2026.

Every figure in the tables is read from the scan's own files in this folder (scan_inputs.json, the two funnels,
triage/ten_minute.csv, triage/triage_results.csv). The Hebrew one-line notes per name are written here by hand and are
keyed by identifier; the script stops if a key does not match a row, so a note can never attach to the wrong name.

Run from the repository root:
    python3 -I research/scan_20261128/build_summary_he.py
"""
from __future__ import annotations

import csv
import json
import pathlib
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "scan_summary_he.md"

VERDICT_HE = {"ADVANCE": "למחקר מלא", "WATCH": "מעקב", "DROP": "נפסלה", "TOO_HARD": "קשה מדי"}
MARKET_HE = {"us": 'ארה"ב', "il": "ישראל"}

# Hand-written Hebrew notes, keyed by (market, identifier). Figures quoted here were checked against the memo of the name.
NOTES_HE = {
    ("us", "796343"): "עסק מצוין (מדרגה A). המחיר ממש על הקו, אבל הקו הזה מחזיק רק אם רווחי הבעלים יצמחו 10% בשנה במשך עשור, שזו התקרה שהחוקה מתירה. בצמיחה של 8% הקו יורד ל-209.02 והמחיר מעליו. לחזור אחרי דוחות הרבעון הרביעי (10.12.2026 בקירוב) או במחיר 209.",
    ("us", "896878"): "עסק מצוין, אבל המחיר שווה בערך לשווי הבסיס המתוקן. הבודק מצא שחישוב התשואה על ההשקעות לא ספר את המניות ששולמו על Mailchimp, והוריד את הקו.",
    ("us", "1397187"): "מותג חזק עם עשור נקי וללא חוב, אבל הבעיה בליבת העסק באמריקה, והשווי כבר מניח ששולי הרווח יחזרו לחציון העשור. אם עלות המכסים קבועה, הקו יורד ל-59 בקירוב.",
    ("us", "890926"): "מבטחת משכנתאות שנסחרת מתחת לשווי הבסיס, אבל רכישת Inigo הוסיפה סיכון ביטוחי שקשה להעריך. הבודק הוציא שחרורי עתודות מהרווח המנורמל והוריד את הקו.",
    ("us", "820027"): "עסק איכותי שמקטין את מספר מניותיו, אבל המחיר גבוה משווי הבסיס גם בתרחישים הנדיבים.",
    ("us", "1018979"): "מבטחת שמרנית בלי חוב, אבל רוב רווחי החיתום בעשור האחרון הגיעו משחרורי עתודות שהולכים וקטנים; המחיר מעל שווי הבסיס.",
    ("us", "1742692"): "הפער קטן מדי למדרגה שהרשומה תומכת בה: ההכנסות ירדו מהשיא ושולי הרווח נשחקים. יש גם ספק לגבי היחס לבעלי מניות המיעוט סביב הצעות הרכישה.",
    ("us", "1739940"): "אין פער: המחיר גבוה משווי הבסיס אחרי ניכוי החוב. הסינון טעה כי החיל שולי רווח על הכנסות תרופות שרק עוברות דרך החברה.",
    ("us", "1065696"): "הפער קטן מדי: השווי כבר מניח התאוששות בשולי הרווח, והם יורדים בכל שלושת המגזרים.",
    ("us", "1101215"): "המחיר גבוה מההון המוחשי (הסינון השתמש בהון הכולל), הרווחים בנקודה טובה של מחזור האשראי, ויש תביעה פתוחה בהיקף גדול.",
    ("us", "1145255"): "הנכסים המנוהלים בירידה, ואין תרחיש שווי שמשאיר את המרווח הנדרש.",
    ("us", "1702744"): "הבעיה בתוך המותגים עצמם: Atkins בירידה מבנית, Quest נחלש, והחברה צופה ירידה נוספת במכירות. המחיר גבוה גם משווי הרווחים לפי התחזית של החברה עצמה.",
    ("us", "1179929"): "אין פער: המחיר קרוב לשווי שכבר מניח חזרה מלאה לשולי הרווח של העשור. העלויות הרפואיות עולות מהר מהתעריפים שהמדינות משלמות, ויש קיצוצים פדרליים ב-Medicaid.",
    ("il", "1095835"): "נדל\"ן מניב שנסחר בכחצי מהשווי הנכסי הנקי, אבל בשיעור הסף של 10% המחיר כבר שווה לערך הרווחים. אין דיבידנד מאז 2017 ואין זרז נראה לעין. לחזור במחיר 53 בקירוב או כשיופיע זרז.",
    ("il", "644013"): "מאזן נקי עם מזומן נטו, אבל הבודק מצא שרווחי Palram 4U מרוסיה, כשליש מהרווח התפעולי ב-2025, כנראה אבדו לצמיתות. שווי הבסיס והקו תוקנו כלפי מטה.",
    ("il", "393017"): "לא ניתן היה לקרוא אף דוח תקופתי (מאיה אינה נגישה מהענן). לפי נתוני הספק המחיר קרוב לקו, אבל התזרים בחמש שנים כיסה פחות ממחצית הרווח. הדוחות עצמם יכריעו.",
    ("il", "1175496"): "פער קטן מדי, וההכנסות יורדות שנתיים ברצף.",
    ("il", "351015"): "נסחרת מתחת להון העצמי, אבל התשואה על ההון נמוכה משיעור הסף והמחיר גבוה משווי הרווחים. בעל השליטה מחזיק קרוב ל-90%.",
}


def read_csv(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if lines and lines[0].lstrip('"').startswith("#"):
        lines = lines[1:]
    return list(csv.DictReader(lines))


def num(x):
    try:
        v = float(str(x).strip())
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def f(x, d=2):
    return "" if x is None else f"{x:,.{d}f}"


def pct(x, d=1):
    """A signed percentage with the sign on the left, wrapped for right-to-left text."""
    return "" if x is None else f"‎{x * 100:+.{d}f}%"


def main() -> None:
    inp = json.loads((HERE / "scan_inputs.json").read_text(encoding="utf-8"))
    us_f, il_f = read_csv(HERE / "us_funnel.csv"), read_csv(HERE / "il_funnel.csv")
    ten, tri = read_csv(HERE / "triage" / "ten_minute.csv"), read_csv(HERE / "triage" / "triage_results.csv")
    rl = read_csv(HERE / "reading_list.csv")

    keys = {(d["market"], d["id"]) for d in tri}
    missing = [k for k in NOTES_HE if k not in keys]
    if missing:
        raise SystemExit(f"notes with no matching triage row: {missing}")

    L: list[str] = []
    w = L.append
    vc = Counter(d["final_verdict"] for d in tri)
    tc = Counter(d["verdict"] for d in ten)

    w('# סריקת ערך 28.11.2026: ארה"ב וישראל במחירי 27.11.2026')
    w("")
    w("לפי חוקת הקרן (מהדורה 4): שיעור סף 10%, מרווח ביטחון לפי מדרגת העסק. המסמך נבנה על ידי `build_summary_he.py` מקובצי הסריקה שבתיקייה.")
    w("")
    w("## השורה התחתונה")
    w("")
    adv = vc.get("ADVANCE", 0)
    adv_txt = "אף אחת אינה ראויה כרגע למחקר מלא" if adv == 0 else ("אחת ראויה כרגע למחקר מלא" if adv == 1 else f"{adv} ראויות כרגע למחקר מלא")
    hard = vc.get("TOO_HARD", 0)
    hard_txt = "" if hard == 0 else (" ואחת סומנה \"קשה מדי\"" if hard == 1 else f" ו-{hard} סומנו \"קשה מדי\"")
    w(f"- מתוך {len(tri)} החברות שנקראו לעומק ועברו בדיקה נגדית, **{adv_txt}**. "
      f"{vc.get('WATCH', 0)} נכנסו לרשימת מעקב עם מחיר מרבי לרכישה, {vc.get('DROP', 0)} נפסלו{hard_txt}.")
    w("- הירידה של נובמבר לא הביאה, בינתיים, עסקים טובים למחיר שמשאיר את מרווח הביטחון שהחוקה דורשת. הקרובות ביותר מופיעות בראש הטבלה שבסעיף הקריאה.")
    w("- אף שורה במסמך אינה המלצת קנייה. החוקה מתירה רכישה רק אחרי מחקר מלא ושער CIO.")
    w("")

    # ---- markets
    w("## מה קרה בשווקים")
    w("")
    w("| מדד | 6.10.2026 (שיא) | 20.11.2026 (שפל) | 27.11.2026 | מהשיא לשפל | מהשפל עד 27.11 | מהשיא עד 27.11 |")
    w("|---|---|---|---|---|---|---|")
    names = {"COMP": 'נאסד"ק מורכב', "NDX": 'נאסד"ק 100', "SPY": "SPY (תעודה על S&P 500)"}
    for k in ("COMP", "NDX", "SPY"):
        lv = inp["us_indices"][k]["levels"]
        a, b, c = lv["2026-10-06"], lv["2026-11-20"], lv["2026-11-27"]
        w(f"| {names[k]} | {f(a)} | {f(b)} | {f(c)} | {pct(b / a - 1)} | {pct(c / b - 1)} | {pct(c / a - 1)} |")
    w("")
    w("רמת S&P 500 עצמה לא הייתה זמינה ממקור ראשי, ולכן התעודה SPY משמשת כקירוב לשינוי באחוזים.")
    w("")
    w("| מדד בישראל (27.11.2026) | רמה | מתחילת נובמבר | מתחילת השנה | מרחק משיא 52 שבועות |")
    w("|---|---|---|---|---|")
    il_names = {"TA-35": 'ת"א 35', "TA-125": 'ת"א 125', "TA All-Share": 'ת"א All-Share'}
    for k, v in inp["il_indices"].items():
        w(f"| {il_names.get(k, k)} | {f(v['level'])} | {pct(v['month_to_date_pct'] / 100, 2)} | {pct(v['ytd_pct'] / 100, 2)} | {pct(v['level'] / v['high_52w'] - 1)} |")
    w("")
    r = inp["rates"]
    u = r["usd_ils"]
    w(f"- תשואת אג\"ח ארה\"ב ל-10 שנים: {r['us_10y']['value_pct']}% ({r['us_10y']['date']}). תשואת אג\"ח ממשלת ישראל ל-10 שנים: {r['il_10y']['value_pct']}% ({r['il_10y']['date']}, אג\"ח שקלית 0537). בשני המטבעות שיעור הסף נשאר 10%.")
    w(f"- שער הדולר: {u['value']} ש\"ח ב-{u['date']}, שינוי של {pct(u['value'] / u['value_on_or_before_2026_11_03'] - 1)} מאז 3.11.2026.")
    w("")

    # ---- studied names
    w("## החברות שכבר נחקרו")
    w("")
    w("השווי וקו הקנייה הם של המחקר המקורי ולא חושבו מחדש. אף חברה לא הגיעה לקו הקנייה.")
    w("")
    w("| חברה | מחיר עכשיו (תאריך) | שינוי מאז המחקר | מחיר / שווי בסיס | מחיר / קו קנייה |")
    w("|---|---|---|---|---|")
    for n in inp["studied"]:
        p, sp, base, buy = n["current_price"], n["study_price"], n["value_base"], n["buy_line"]
        unv = " (לא מאומת)" if "UNVERIFIED" in n["price_status"] else ""
        line = f(p / buy) if buy else "אין קו (המחקר לא מצא תזה)"
        w(f"| {n['name']} | {f(p, 3 if p < 100 else 2)} {n['currency']} ({n['price_date']}){unv} | {pct(p / sp - 1)} | {f(p / base)} | {line} |")
    w("")
    w("המחקרים של אוקטובר (Alphabet, Samsung, אלומה, Thor) נעשו בשיטות הישנות, לא עברו שער CIO, וקלטיהם לא אומתו מול הדוחות.")
    w("")

    # ---- funnel
    w("## המשפך")
    w("")
    for name, rows, key in (('ארה"ב', us_f, "status"), ("ישראל", il_f, "final_status")):
        k = key if rows and key in rows[0] else "status"
        cnt = Counter(d.get(k, "") for d in rows)
        passed = sum(n for s, n in cnt.items() if s.startswith(("lens:", "route:")))
        watch = sum(n for s, n in cnt.items() if s.startswith("watchlist"))
        quar = sum(n for s, n in cnt.items() if s.startswith("quarantined"))
        w(f"- **{name}:** {len(rows):,} ניירות, לכל אחד סטטוס אחד. {passed} עברו מבחן סינון או מסלול ייעודי, {watch} ברשימת מעקב, {quar} בהסגר (נתון חסר או חשוד: לא נפסלו ולא עברו).")
    w("")
    w("מעבר מבחן סינון הוא סיבה לקרוא על חברה, לא יותר. פירוט הסטטוסים נמצא ב-`us_funnel.csv`, ב-`il_funnel.csv` ובגיליון \"משפך\" שבקובץ האקסל.")
    w("")

    # ---- ten minute
    w("## מבחן עשר הדקות")
    w("")
    new_us = sum(1 for d in rl if d["market"] == "us" and d.get("first_run", "").lower() == "no")
    new_il = sum(1 for d in rl if d["market"] == "il" and d.get("first_run", "").lower() == "no")
    n_us, n_il = sum(1 for d in rl if d["market"] == "us"), sum(1 for d in rl if d["market"] == "il")
    w(f"הסריקה המכנית עברה שתי בדיקות עצמאיות (נתונים מול המקורות, קוד מול מפרט הסינון) ותוקנה. התיקון החליף {new_us} מתוך {n_us} השמות ברשימת הקריאה האמריקאית ו-{new_il} מתוך {n_il} ברשימה הישראלית, וגם השמות החדשים נבדקו.")
    w("")
    w(f"בסך הכול נבדקו {len(ten)} שמות ({len(rl)} שברשימות המתוקנות, והשאר שמות שהיו ברשימות ההרצה הראשונה ויצאו מהן בתיקון): {tc.get('go', 0)} עברו, {tc.get('no', 0)} נפסלו ו-{tc.get('too_hard', 0)} סומנו \"קשה מדי\". "
      "הסיבות הנפוצות לפסילה: רווח שנשען על שנת שיא או על אירוע חד-פעמי, הצעת רכש או פירוק שכבר הוכרזו, עסק בירידה מבנית, ומאזן שהשתנה אחרי תום התקופה. הפירוט ב-`triage/ten_minute.csv`.")
    w("")

    # ---- triage
    w("## הקריאה הראשונית והבדיקה הנגדית")
    w("")
    w("\"מחיר מרבי לרכישה\" הוא המחיר הגבוה ביותר שעדיין משאיר את מרווח הביטחון הנדרש על שווי הבסיס. כשהבודק הנגדי תיקן את הערך, מוצג הערך המתוקן.")
    w("")
    w("| חברה | שוק | הכרעה | מחיר (27.11) | מחיר מרבי לרכישה | שינוי מחיר נדרש | הערה |")
    w("|---|---|---|---|---|---|---|")
    for d in tri:
        price, line = num(d.get("price")), num(d.get("final_max_price_for_margin"))
        need = (line / price - 1) if price and line else None
        note = NOTES_HE.get((d["market"], d["id"]), d.get("final_reason") or d.get("verdict_reason") or "")
        sym = d.get("symbol") or ""
        nm = f"{d['name']} ({sym})" if sym and d["market"] == "us" else d["name"]
        w(f"| {nm} | {MARKET_HE[d['market']]} | {VERDICT_HE.get(d['final_verdict'], d['final_verdict'])} | {f(price)} {d.get('currency', '')} | {f(line)} | {pct(need, 0)} | {note} |")
    w("")
    changed = [d for d in tri if d.get("first_verdict") != d.get("final_verdict")]
    corrected = [d for d in tri if num(d.get("challenge_max_price_for_margin")) is not None and num(d.get("max_price_for_margin"))
                 and abs(num(d["challenge_max_price_for_margin"]) / num(d["max_price_for_margin"]) - 1) > 0.01]
    ch_txt = "לא שינתה אף הכרעה" if not changed else ("שינתה הכרעה אחת (" + ", ".join(d.get("symbol") or d["name"] for d in changed) + ")" if len(changed) == 1
              else f"שינתה {len(changed)} הכרעות (" + ", ".join(d.get("symbol") or d["name"] for d in changed) + ")")
    w(f"הבדיקה הנגדית חישבה כל שם מחדש באופן עצמאי. היא {ch_txt} ותיקנה את המחיר המרבי ב-{len(corrected)} שמות: "
      + "; ".join(f"{d.get('symbol') or d['name']} מ-{f(num(d['max_price_for_margin']))} ל-{f(num(d['challenge_max_price_for_margin']))}" for d in corrected) + ".")
    w("")
    w("לכל שם יש מזכר בתיקייה `triage/` (פותח בהכרעה הסופית ומסתיים בבדיקה הנגדית) ותסריטי חישוב ב-`triage/calc/`.")
    w("")

    # ---- next steps
    w("## הצעות להמשך")
    w("")
    w("- **Adobe:** לחזור אליה אחרי דוחות הרבעון הרביעי ותחזית 2027 (10.12.2026 בקירוב), או אם המחיר ירד לסביבות 209 דולר. אם התחזית תתמוך בצמיחה של 10% ברווחי הבעלים, היא מועמדת למחקר מלא.")
    w("- **ראלקו:** ההכרעה תלויה בדוחות התקופתיים, שאינם נגישים מהענן. עם קובצי הדוחות (כפי שנעשה לפיימנט ולגילת טלקום) אפשר לסיים את הקריאה.")
    w("- **רשימת המעקב:** המחירים המרביים שבטבלה הם נקודות ההתעוררות. כשמחיר מגיע לקו, השם עובר למחקר מלא ולא לקנייה.")
    w("- **פערי כיסוי:** חברות זרות שמדווחות IFRS, חברות אחזקה ומניות דואליות לא נסרקו עד הסוף. סריקה שלהן דורשת את מערכת הסינון המלאה שבמחשב המקומי, או הרחבה של הסריקה בענן.")
    w("")

    # ---- limits
    w("## מגבלות")
    w("")
    w("- הסריקה המכנית נבנתה מחדש בענן מנתונים ציבוריים. מערכת הסינון המלאה של הקרן נמצאת במחשב המקומי ולא שימשה כאן.")
    w("- ישראל: נתוני ספק (ביזפורטל) של חמישה רבעונים בלבד, שלא אומתו מול הדוחות. מאיה ואתר הבורסה אינם נגישים מהענן; חלק מהדוחות נקראו כעותקים באתרים אחרים.")
    w("- ארה\"ב: מסמכי הדיווח עצמם (www.sec.gov) אינם נגישים מהענן. המספרים הם מדיווחי XBRL, ונוסח הדוחות נקרא דרך אתרי החברות ואתרי מראה.")
    w("- חברות זרות שמדווחות לפי IFRS, חברות אחזקה, מניות דואליות ומגזרים שאין להם מבחן מכני (יזמות נדל\"ן, חיפושי נפט, ביוטק) לא נסרקו עד הסוף, ומסומנים כך במשפך.")
    w("- ערכי השווי הם הערכות של שלב הקריאה, לא תוצאה של מחקר מלא עם 60 סעיפי הבדיקה ושער CIO.")
    w("- מחירי Samsung ו-Thor הם מהעיתונות ולא אומתו מול הבורסה.")
    w("")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote {OUT.name}: triage rows {len(tri)} {dict(vc)}; ten-minute rows {len(ten)} {dict(tc)}")


if __name__ == "__main__":
    main()
