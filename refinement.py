"""Excel correction workflow. Approved examples are archival, never training inputs."""
import hashlib
import io
import json
import os
import shutil
import uuid
from datetime import datetime
from functools import lru_cache

import openpyxl
import pandas as pd
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import access_control as acl
import storage_manager as db
from utils import clean_dataframe, load_excel, safe_str

FIELDS = ["Customer Name", "Sales Rep Name", "Visit Notes", "Governorate", "District"]
NEW = "New Classification"
NOTE = "Reviewer Notes"
ID = "Visit ID"


def digest(values):
    return hashlib.sha256(json.dumps(values, default=str, ensure_ascii=False).encode()).hexdigest()


def ids(df):
    dates = pd.to_datetime(df["Visit Date"], errors="coerce")
    cols = [dates.map(str)]
    for name in FIELDS + ["Customer Category"]:
        base = df.get(name, pd.Series("", index=df.index))
        original = df.get(name + " Original", base)
        cols.append(original.fillna("").replace("", pd.NA).fillna(base).fillna("").astype(str))
    return pd.Series([digest(row) for row in zip(*cols)], index=df.index, dtype=str)


@lru_cache(maxsize=2)
def source_map(path, stamp):
    raw, err = load_excel(path, source_rows=True)
    if err:
        return {}
    raw = clean_dataframe(raw)
    # The original import keeps the first exact duplicate. Do not pick
    # between distinct source rows that happen to share an identity.
    raw = raw.sort_values("_source_row").drop_duplicates(subset=[c for c in raw if c != "_source_row"])
    keys = ids(raw)
    return dict(zip(keys[~keys.duplicated(False)], raw.loc[~keys.duplicated(False), "_source_row"]))


def prepare(frame):
    df = frame.copy()
    df[ID] = ids(df)
    path = db._paths()["raw_backup"]
    mapping = source_map(path, path.stat().st_mtime_ns) if path.exists() else {}
    df["Row Number"] = df[ID].map(mapping).map(lambda v: "" if pd.isna(v) else int(v))
    df[NEW] = df[NOTE] = ""
    cols = [ID, "Display Status", "Override Source", "Classification Reason"]
    df["Revision"] = [digest(r) for r in df.reindex(columns=cols).fillna("").itertuples(index=False, name=None)]
    return df


def style(ws, columns):
    for i, name in enumerate(columns, 1):
        ws.cell(2, i).value = name
        letter = get_column_letter(i)
        if name in (ID, "Revision"):
            ws.column_dimensions[letter].hidden = True
        if name in (NEW, NOTE):
            ws.column_dimensions[letter].width = 26 if name == NEW else 42
            for n in range(3, ws.max_row + 1):
                ws.cell(n, i).fill = openpyxl.styles.PatternFill("solid", fgColor="D9F4EF")
        if name == NEW and ws.max_row > 2:
            dv = DataValidation(type="list", formula1='"' + ",".join(db.VALID_STATUSES) + '"',
                                allow_blank=True, showErrorMessage=True)
            ws.add_data_validation(dv)
            dv.add(f"{letter}3:{letter}{ws.max_row}")
    ws.auto_filter.ref = f"A2:{get_column_letter(len(columns))}{ws.max_row}"
    for row in ws.iter_rows(min_row=3):
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"


def preview(blob, frame):
    wb = openpyxl.load_workbook(io.BytesIO(blob), read_only=True)
    try:
        rows = wb["Classification Results"].iter_rows(min_row=2, values_only=True)
        header = list(next(rows))
        needed = [ID, "Revision", NEW, NOTE, "Visit Date", "Display Status", *FIELDS]
        if any(header.count(c) != 1 for c in needed):
            raise ValueError("columns")
        edits = []
        for n, row in enumerate(rows, 3):
            item = dict(zip(header, row))
            if str(item.get(NEW) if item.get(NEW) is not None else "").strip():
                edits.append((n, item))
    finally:
        wb.close()
    data = prepare(frame)
    lookup = {k: i for i, k in data[ID].items() if k}
    ambiguous = set(data.loc[data[ID].duplicated(False), ID])
    from collections import Counter
    counts = Counter(row[ID] for _, row in edits)
    accepted, errors = [], []
    for n, row in edits:
        key = row[ID]
        status = str(row[NEW]).strip()
        note = str(row[NOTE] if row[NOTE] is not None else "").strip()
        if status not in db.VALID_STATUSES or len(note) > 3000 or note.startswith("="):
            errors.append((n, "invalid"))
            continue
        if counts[key] > 1 or key in ambiguous or key not in lookup:
            errors.append((n, "identity"))
            continue
        index = lookup[key]
        r = data.loc[index]
        if (row["Revision"] != r["Revision"] or pd.isna(r["Visit Date"])
                or str(row["Visit Date"])[:10] != str(r["Visit Date"])[:10]
                or any(safe_str(row[c]) != safe_str(r.get(c)) for c in FIELDS + ["Display Status"])):
            errors.append((n, "stale"))
            continue
        accepted.append({ID:key, "Row Number":r["Row Number"], **{c:safe_str(r.get(c)) for c in FIELDS},
                         "Visit Date":str(r["Visit Date"])[:10], "Before":r["Display Status"],
                         "Manual":r.get("Override Source") == "Manual", NEW:status, NOTE:note})
    if accepted:
        from transitions import conflicts
        bad = conflicts(data, {lookup[e[ID]]:e[NEW] for e in accepted})
        if bad:
            user = acl.principal() or {}
            admin = user.get("role") == "Admin" and acl.can("admin.manage")
            positions = {item[ID]:n for n,item in edits}
            for e in accepted:
                if lookup[e[ID]] in bad:
                    if not admin or not e[NOTE].strip():
                        errors.append((positions[e[ID]], "transition"))
                    else:
                        e["Admin exception"] = True
    return accepted, errors

def root():
    return db.get_data_dir() / "classification_reviews"


def generation():
    path = root() / "history.json"
    return (str(path), path.stat().st_mtime_ns if path.exists() else 0)


def history():
    path = root() / "history.json"
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else []


def actor(undo=False):
    user = acl.principal()
    if not user or user["role"] not in (["Admin"] if undo else ["Admin", "CRM"]):
        raise PermissionError()
    acl.require("classify:data.modify")
    acl.require("admin.manage" if undo else "classify:data.import")
    return user["username"]


FILES = ("classified", "journey", "rep_kpi", "overrides", "metadata")


def fingerprint(paths):
    return {k:hashlib.sha256(paths[k].read_bytes()).hexdigest() if paths[k].exists() else None
            for k in (*FILES, "raw_backup", "name_merges", "rep_merges", "gov_merges")}


def restore(folder, paths):
    for k in FILES:
        p = paths[k]
        if (folder / p.name).exists():
            tmp = p.with_suffix(".restore")
            shutil.copy2(folder / p.name, tmp)
            os.replace(tmp, p)
        else:
            p.unlink(missing_ok=True)


def persist(frame, edits, username, now, paths):
    from classification_engine import build_customer_journey
    from dashboard import sales_rep_kpi
    old = db._parquet_to_df(paths["overrides"], False) if paths["overrides"].exists() else pd.DataFrame(columns=["Key"])
    if "Key" not in old:
        raise ValueError("legacy")
    keys = db._visit_key_series(frame)
    lookup = {k:i for i,k in ids(frame).items()}
    replacements, remove = [], set()
    unique = set(keys[~keys.duplicated(False)])
    for edit in edits:
        uid = edit[ID]
        k = keys.at[lookup[uid]]
        remove.add("visit:" + uid)
        if k in unique:
            remove.add(k)
        replacements.append({"Key":"visit:" + uid, "Manual Status":edit[NEW],
                             "Approval Source":"Classification Refinement / " + username,
                             "Approved At":now, "Reviewer Note":edit[NOTE],
                             **{c:edit[c] for c in ("Customer Name","Visit Date","Sales Rep Name")}})
    combined = pd.concat([old[~old.Key.isin(remove)], pd.DataFrame(replacements)], ignore_index=True)
    db._df_to_parquet(db._as_text(combined), paths["overrides"])
    from transitions import operational
    changed = operational(frame, frame)
    lookup = {k:i for i,k in ids(changed).items()}
    for edit in edits:
        row = changed.loc[lookup[edit[ID]]]
        if row["Display Status"] != edit[NEW] or row["Override Source"] != "Manual" or now not in row["Classification Reason"]:
            raise ValueError("override")
    journey = build_customer_journey(changed)
    kpi, _ = sales_rep_kpi(changed, journey)
    db._df_to_parquet(changed, paths["classified"])
    db._df_to_parquet(journey.drop(columns=["_journey"], errors="ignore"), paths["journey"])
    db._df_to_parquet(kpi, paths["rep_kpi"])
    db._save_metadata(dict(db._load_metadata(), override_count=len(combined)))


def commit(expected, blob=None, reviewed=None):
    undo = blob is None
    username = actor(undo)
    with db._write_lock():
        paths = db._paths()
        events = history()
        if generation() != expected:
            raise ValueError("stale")
        if undo:
            if not events or events[-1]["action"] != "apply" or fingerprint(paths) != events[-1]["after"]:
                raise ValueError("stale")
        else:
            ok, saved = db.load_session()
            if not ok:
                raise ValueError("storage")
            frame = saved["classified_df"]
            edits, errors = preview(blob, frame)
            if not edits or errors or edits != reviewed:
                raise ValueError("stale")
        now = datetime.now().isoformat(timespec="seconds")
        batch = uuid.uuid4().hex
        folder = root() / batch
        folder.mkdir(parents=True)
        for k in FILES:
            if paths[k].exists():
                shutil.copy2(paths[k], folder / paths[k].name)
        event = dict(batch=batch, time=now, user=username, action="undo" if undo else "apply")
        try:
            if undo:
                event.update(reverts=events[-1]["batch"], count=events[-1]["count"])
                restore(root() / event["reverts"], paths)
            else:
                event.update(count=len(edits))
                persist(frame, edits, username, now, paths)
                (folder / "approved.json").write_text(json.dumps(edits, default=str, ensure_ascii=False), encoding="utf8")
            event["after"] = fingerprint(paths)
            tmp = root() / "history.tmp"
            tmp.write_text(json.dumps(events + [event], ensure_ascii=False), encoding="utf8")
            os.replace(tmp, root() / "history.json")
        except Exception:
            restore(folder, paths)
            raise


def render(frame, lang):
    import streamlit as st
    acl.require("classify:page.view")
    def t(ar, en):
        return ar if lang == "ar" else en
    st.subheader(t("تحسين التصنيف", "Classification Refinement"))
    user = acl.principal() or {}
    events = history()
    revision = st.session_state["_ref_revision"]
    if msg := st.session_state.pop("_review_notice", None):
        st.success(msg)
    if user.get("role") in ("Admin", "CRM") and acl.can("classify:data.import") and acl.can("classify:data.modify"):
        st.info(t("من تبويب التصدير، حمّل نتائج التصنيف. اختر التصنيف الجديد وأضف ملاحظاتك اختياريًا. اترك التصنيف فارغًا لتجاهل الصف. احتفظ بالأعمدة المخفية عند حذف الصفوف.",
                  "Export Classification Results. Fill New Classification and optional Reviewer Notes. Blank decisions are ignored. Keep hidden columns when removing rows."))
        upload = st.file_uploader(t("ملف التصحيحات", "Upload corrections"), type=["xlsx"], key="review_"+str(revision[1]))
        if upload:
            blob = upload.getvalue()
            try:
                edits, errors = preview(blob, frame)
            except Exception:
                st.error(t("تعذّر قراءة الملف. استخدم نسخة تصدير حديثة.", "Cannot read file. Use a fresh export."))
            else:
                for col, label, value in zip(st.columns(4),
                    [t("زيارات البرنامج","Stored visits"),t("قرارات مدخلة","Decisions"),t("صالحة","Valid"),t("تحتاج مراجعة","Issues")],
                    [len(frame),len(edits)+len(errors),len(edits),len(errors)]):
                    col.metric(label, value)
                if errors:
                    reasons = {"transition":t("انتقال مخالف يتطلب حساب Admin وسببًا في Reviewer Notes","Restricted transition requires Admin and a reason in Reviewer Notes"),
                               "invalid":t("تصنيف أو ملاحظة غير صالحين","Invalid decision or note"),
                               "identity":t("معرف مكرر أو غير مطابق","Duplicate or unknown ID"),
                               "stale":t("بيانات متغيرة أو إصدار قديم","Changed record or stale export")}
                    st.error(t("صحح الصفوف التالية قبل الاعتماد.", "Correct these rows before applying."))
                    st.dataframe(pd.DataFrame([(n,reasons[e]) for n,e in errors], columns=["Excel Row","Issue"]), hide_index=True)
                if edits:
                    show(edits, t)
                    if any(e.get("Admin exception") for e in edits):
                        st.warning(t("تتضمن الدفعة استثناءً إداريًا من قواعد الانتقال سيُسجّل مع السبب.", "An Admin transition exception will be recorded with its reason."))
                    if any(e["Manual"] for e in edits):
                        st.warning(t("تشمل الدفعة اعتمادات يدوية سابقة ستُستبدل.", "This batch replaces existing manual approvals."))
                    if not errors and st.button(t("اعتماد وحفظ التصحيحات","Approve and save corrections"), type="primary", key=digest(edits)):
                        submit(st,t,revision,blob,edits)
    st.divider()
    st.subheader(t("سجل التغييرات", "Change history"))
    if not events:
        st.caption(t("لا توجد دفعات معتمدة بعد.", "No batches yet."))
        return
    undone = {e.get("reverts") for e in events}
    for event in reversed(events):
        label = t("تراجع","Undo") if event["action"] == "undo" else t("اعتماد","Approval")
        if event["batch"] in undone:
            label += t(" • تم التراجع"," • reverted")
        with st.expander(f"{label}  ·  {event['time']}  ·  {event['user']}  ·  {event['count']}"):
            if event["action"] == "apply":
                show(json.loads((root()/event["batch"]/"approved.json").read_text(encoding="utf8")),t)
    if events[-1]["action"] == "apply" and user.get("role") == "Admin" and acl.can("admin.manage") and acl.can("classify:data.modify"):
        if st.checkbox(t("تأكيد استعادة البيانات السابقة لآخر دفعة","Confirm restore before last batch"), key="restore_"+events[-1]["batch"]):
            if st.button(t("التراجع عن آخر دفعة","Undo last batch")):
                submit(st,t,revision)


def show(edits,t):
    import streamlit as st
    data = pd.DataFrame(edits)[["Row Number","Customer Name","Visit Date","Before",NEW,"Manual",NOTE,"Visit Notes"]]
    data.columns = t(["الصف الأصلي","العميل","التاريخ","السابق","الجديد","يدوي سابق","ملاحظات المراجع","نص الزيارة"],list(data.columns))
    st.dataframe(data,hide_index=True,use_container_width=True)


def submit(st,t,*args):
    try:
        commit(*args)
    except Exception:
        st.error(t("تعذّر إتمام العملية. تحقق من الصلاحيات وتغيّر البيانات منذ التصدير أو آخر دفعة.", "Cannot complete operation. Check permissions and changes since export or last batch."))
        return
    st.session_state["_review_notice"] = t("تم الحفظ وتحديث التحليلات.", "Saved and refreshed analytics.")
    st.rerun()
