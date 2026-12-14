"""Chronological commercial standing, distinct from the outcome of a visit."""
import re
import pandas as pd
from classification_context import text_value, normalize_note

CURRENT, NEW, FORMER = "Current Customer", "New Customer", "Former Customer"
TARGET, POTENTIAL = "Target Customer", "Potential Customer"
REFUSED, MISSED = "Not Interested", "No Meeting"
TRADED = {CURRENT, NEW, FORMER}
NONE = {MISSED, "Unclassified", ""}
BLOCK = {
    CURRENT: {POTENTIAL, TARGET, NEW, REFUSED},
    NEW: {POTENTIAL, TARGET, NEW, REFUSED},
    FORMER: {NEW, TARGET, REFUSED},
    POTENTIAL: {TARGET},
}
END = re.compile(r"(?<!\w)(?:و|ف)?(?:رفض|يرفض|رافض|لن|مش هيكمل|قرر عدم)\s+(?:نهائيا\s+)?(?:استمرار التعامل|الاستمرار في التعامل|الاستمرار معنا|استكمال التعامل|يكمل التعامل|يستمر في التعامل|يواصل التعامل|يتعامل معنا مره اخري)|(?:توقف|انقطع|امتنع) عن (?:التعامل|السحب|الشراء) (?:معنا|مننا|مع الوادي|من الوادي)|(?:انهي|اوقف) التعامل (?:معنا|مع الوادي)")
RETURN_REFUSAL = re.compile(r"(?:رفض|رافض|يرفض|لا يريد|لا يرغب في|لن) (?:العوده|الرجوع|يرجع|يعود)")


def identity(row):
    for col in ("Customer ID", "Customer Code"):
        if text_value(row.get(col)):
            return col, text_value(row[col])
    name = text_value(row.get("Customer Name Original")) or text_value(row.get("Customer Name"))
    gov, district = (text_value(row.get(c)) for c in ("Governorate", "District"))
    if len(name.split()) >= 2 and (gov or district):
        return name, gov, district


def prohibited(previous, proposed, traded):
    return proposed in BLOCK.get(previous, ()) or (traded and proposed == NEW)


def decide(previous, proposed, traded, note, fallback=False):
    if proposed in NONE:
        return proposed
    text = normalize_note(note)
    if previous in (CURRENT, NEW):
        match = END.search(text)
        if match and not re.search(r"(?:لم|لا|مش|غير|ليس|لم يتم|لم يكن|جاره|المنافس)\s*$", text[:match.start()]) and not re.search(r"مع (?:المنافس|شركه اخري)|بسبب.*ثم عاد", text[match.end():]):
            return FORMER
    if traded and previous in (FORMER, POTENTIAL) and RETURN_REFUSAL.search(text) and not re.search(r"لم يرفض|لا يرفض|غير رافض", text):
        return FORMER
    if fallback and previous:
        return CURRENT if previous == NEW else previous
    if traded and proposed == NEW:
        return CURRENT
    if prohibited(previous, proposed, traded):
        return CURRENT if previous == NEW else previous
    if traded and previous == POTENTIAL and proposed == REFUSED:
        return FORMER
    return proposed


def journey_key(row):
    # Match the existing journey partition inside the active dataset only.
    for col in ("Customer ID","Customer Code","Customer Name"):
        if text_value(row.get(col)):
            return col, text_value(row[col])


def walk(df, refs=None, changes=None):
    """Replay only earlier timestamps. Ties never supply evidence for one another."""
    from classification_engine import STATUS_DISPLAY
    reverse = {v:k for k,v in STATUS_DISPLAY.items()}
    changes = changes or {}
    violations = set()
    groups = {}
    aliases = {}
    for external, frame in ((False,df),(True,refs)):
        if frame is None or frame.empty or "Visit Date" not in frame:
            continue
        dates = pd.to_datetime(frame["Visit Date"], errors="coerce", utc=True, format="mixed")
        for i, date, row in zip(frame.index, dates, frame.to_dict("records")):
            strict = identity(row)
            if external:
                keys = aliases.get(strict,set())
                if len(keys) != 1:
                    continue
                key = next(iter(keys))
            else:
                key = journey_key(row)
                if key and strict:
                    aliases.setdefault(strict,set()).add(key)
            if key is None or pd.isna(date):
                continue
            group = groups.setdefault(key,{})
            if external and date >= group["_start"]:
                continue
            if not external:
                group["_start"] = min(group.get("_start",date),date)
            group.setdefault(date,[]).append((external,i,row))
    for group in groups.values():
        group.pop("_start")
        previous = source = None
        traded = False
        for date, visits in sorted(group.items()):
            candidates = []
            for external,i,row in visits:
                status = row.get("Display Status","")
                manual = row.get("Override Source") == "Manual"
                basis = row.get("Classification Basis")
                if external and (not status or basis in {"History","DefaultTarget","Transition","SupplierReference"}):
                    continue
                fallback = basis in {"History","DefaultTarget"}
                if not external and i in changes:
                    status = changes[i]
                    manual = True
                    if prohibited(previous,status,traded) or (previous == POTENTIAL and traded and status == REFUSED):
                        violations.add(i)
                if manual or external:
                    result = status
                else:
                    result = decide(previous,status,traded,row.get("Visit Notes"),fallback)
                    if result != status and previous:
                        df.at[i,"Display Status"] = result
                        df.at[i,"Suggested Status"] = reverse[result]
                        df.at[i,"Classification Basis"] = "Transition"
                        df.at[i,"Classification Reason"] = (
                            f"قاعدة انتقال الحالة: {previous} بتاريخ {source.date()}؛ نتيجة الزيارة المقترحة {status}؛ المعتمد {result}. "
                            + ("ثبوت انتهاء التعامل أو رفض العودة" if result == FORMER and previous != FORMER else
                               "عودة للتعامل بعد تعامل سابق" if status == NEW and previous != CURRENT else "تطبيق ضوابط انتقال الحالة التجارية")
                            + " | " + str(row.get("Classification Reason","")))
                        df.at[i,"Matched Keywords"] = ""
                        df.at[i,"Confidence Score"] = 0.0
                        df.at[i,"Raw Score"] = 0
                if result in NONE:
                    continue
                if manual or not fallback or (previous and result != previous):
                    candidates.append((manual,result))
            if candidates:
                chosen = {s for m,s in candidates if m} or {s for _,s in candidates}
                if visits[0][0] and len(chosen) != 1:
                    continue
                # Only later days see the last visit in the journey's stable
                # order. A blocked suggestion never refreshes its evidence date.
                last = next(iter(chosen)) if visits[0][0] else candidates[-1][1]
                if last != previous:
                    source = date
                previous = last
                traded |= any(s in TRADED for _,s in candidates)
    return violations


def conflicts(frame, changes):
    if not changes:
        return set()
    return walk(frame.copy(), changes=changes)


def operational(frame, refs):
    from classification_engine import classify_dataframe
    from storage_manager import apply_saved_overrides
    return classify_dataframe(frame, reference_records=refs, apply_manual=apply_saved_overrides)


def prior_rows(missed, history):
    wanted = {}
    for row in missed.to_dict("records"):
        key = journey_key(row)
        if key and row["Display Status"] == MISSED:
            wanted[key] = pd.Timestamp(row["Visit Date"])
    prior = {}
    for i,row in history.iterrows():
        if row["Display Status"] in NONE:
            continue
        key = journey_key(row)
        if key in wanted and pd.Timestamp(row["Visit Date"]) < wanted[key]:
            if key not in prior or row["Visit Date"] > history.at[prior[key],"Visit Date"]:
                prior[key] = i
    return history.loc[list(prior.values())]


def carry_missed(out, missed, history):
    for _, row in prior_rows(missed, history).iterrows():
        name = row["Customer Name"]
        out.at[name, "Latest Status"] = row["Display Status"]
        out.at[name, "Latest Confidence"] = row.get("Confidence Score",0.0)

