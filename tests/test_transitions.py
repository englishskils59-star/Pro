import unittest
from unittest.mock import patch
import pandas as pd
import classification_engine as engine
from transitions import *

class Transitions(unittest.TestCase):
    def series(self,*notes):
        return pd.DataFrame({"Customer Name":"عميل تجريبي","Governorate":"القاهرة","Visit Date":pd.date_range("2025-01-01",periods=len(notes)),"Visit Notes":notes})

    def test_rules(self):
        for result in (POTENTIAL,NEW,TARGET,REFUSED):
            self.assertEqual(decide(CURRENT,result,True,"رفض السعر"), CURRENT)
        self.assertEqual(decide(CURRENT,REFUSED,True,"رفض استمرار التعامل معنا"),FORMER)
        self.assertEqual(decide(CURRENT,REFUSED,True,"لم يرفض استمرار التعامل"),CURRENT)
        self.assertEqual(decide(FORMER,REFUSED,True,"رفض العودة"),FORMER)
        self.assertEqual(decide(POTENTIAL,TARGET,False,""),POTENTIAL)
        self.assertEqual(decide(FORMER,NEW,True,"بدأ السحب"),CURRENT)

    def test_new_is_not_repeated(self):
        d=engine.classify_dataframe(self.series("تم تنفيذ أول طلبية من الوادي","لم تتم المقابلة","مهتم","رفض العرض"))
        self.assertEqual(d["Display Status"].tolist(),[NEW,MISSED,CURRENT,CURRENT])

    def test_sequence(self):
        d=engine.classify_dataframe(self.series("متابعة","مهتم","رفض الشروط المعروضة","رفض استمرار التعامل معنا","وافق على العودة","تم تنفيذ أول طلبية من الوادي"))
        self.assertEqual(d["Display Status"].tolist(),[CURRENT,CURRENT,CURRENT,FORMER,POTENTIAL,CURRENT])

    def test_missed(self):
        d=engine.classify_dataframe(self.series("تم تنفيذ أول طلبية من الوادي","لم تتم المقابلة","لم يكن موجودا"))
        self.assertEqual(d["Display Status"].tolist(),[NEW,MISSED,MISSED])
        self.assertEqual(engine.build_customer_journey(d.tail(1),history=d).iloc[0]["Latest Status"],NEW)
        self.assertEqual(engine.final_status_per_customer(d.tail(1),history=d).iloc[0]["Display Status"],NEW)

    def test_batch(self):
        d=engine.classify_dataframe(self.series("مهتم","مهتم","مهتم"))
        self.assertEqual(conflicts(d,{0:CURRENT,1:POTENTIAL,2:NEW}),{1,2})
        d.loc[0,"Governorate"]="الجيزة"
        self.assertEqual(conflicts(d,{0:CURRENT,1:POTENTIAL,2:NEW}),{1,2})
        d["Customer ID"] = [1,2,2]
        self.assertFalse(conflicts(d,{0:CURRENT,1:POTENTIAL,2:NEW}))
        d.loc[1,"Override Source"]="Manual"
        d.loc[1,"Display Status"]=TARGET
        self.assertEqual(engine.classify_dataframe(d,preserve_manual=True).iloc[1]["Display Status"],TARGET)
    def test_admin_exception(self):
        import refinement as r, io, openpyxl
        d=engine.classify_dataframe(self.series("متابعة","مهتم"))
        with patch.object(r.db,"_paths",return_value={"raw_backup":__import__("pathlib").Path("absent.xlsx")}),patch.object(r.acl,"principal") as user,patch.object(r.acl,"can",return_value=True):
            row=r.prepare(d).iloc[1].to_dict()
            row.update({r.NEW:TARGET,r.NOTE:"سبب معتمد","District":"","Sales Rep Name":"","Visit Date":"2025-01-02"})
            def preview():
                w=openpyxl.Workbook()
                ws=w.active
                ws.title="Classification Results"
                ws.append(["title"])
                ws.append(list(row))
                ws.append(list(row.values()))
                b=io.BytesIO()
                w.save(b)
                return r.preview(b.getvalue(),d)
            user.return_value={"role":"CRM"}
            self.assertEqual(preview()[1],[(3,"transition")])
            user.return_value={"role":"Admin"}
            self.assertTrue(preview()[0][0]["Admin exception"])
            row[r.NOTE]=" "
            self.assertEqual(preview()[1],[(3,"transition")])
