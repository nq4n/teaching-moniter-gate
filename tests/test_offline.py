"""انقطاع الشبكة أثناء الاختبار — the answers wait on the device and send themselves."""
import os
import re
import sys
from datetime import timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _harness import boot, ok, teacher, one_grade, tool_named, section

A, t, _ = boot("offline")
teacher(t)
g, sec = one_grade(t)
tool = tool_named(g, "اختبار قصير 1")
ok(t.post(f"/api/sections/{sec['id']}/students", json={"count": 3}), "students")
roster = ok(t.get(f"/api/sections/{sec['id']}/students"), "roster")["students"]
ok(t.post(f"/api/tools/{tool['id']}/questions",
          json={"text": "ما وحدة التخزين؟", "qtype": "mcq",
                "options": ["بايت", "متر"], "correct": "0", "points": 10}), "q")
run = ok(t.post(f"/api/tools/{tool['id']}/runs", json={"section_id": sec["id"]}), "run")
RID = run["id"]


def student(idx):
    c = A.app.test_client()
    ok(c.post("/api/student/login", json={"code": roster[idx]["code"]}), "login")
    ok(c.post(f"/api/student/runs/{RID}", json={}), "open")
    return c


section("a hand-in made while offline is accepted when it finally arrives")
s = student(0)
with A.app.app_context():
    handed_in = A.utcnow() - timedelta(minutes=12)
d = ok(s.post(f"/api/student/runs/{RID}/submit",
              json={"answers": {"1": "0"}, "offline_at": handed_in.isoformat() + "Z"}),
       "late submit")
with A.app.app_context():
    a = A.ExamAttempt.query.filter_by(run_id=RID).join(A.Student).filter(
        A.Student.sid == roster[0]["sid"]).first()
    assert a.status == "submitted", a.status
    assert a.offline_at is not None, "the time the student handed in was not kept"
    gap = (a.submitted_at - a.offline_at).total_seconds()
    assert gap > 600, f"only {gap}s between handing in and arriving"
print(f" سُلّم قبل {gap/60:.0f} دقيقة من وصوله، والوقتان محفوظان")

section("the teacher is told it arrived late, and that the time is a claim")
rows = ok(t.get(f"/api/runs/{RID}"), "run detail")["roster"]
mine = [r for r in rows if r["sid"] == roster[0]["sid"]][0]
assert mine["offline_at"], mine
page = t.get("/exams").data.decode()
assert "سُلّم بلا اتصال" in page
assert "حسب ساعة جهازه" in page, "the teacher is not told whose clock this is"
print(" يظهر للمعلّم مع التنبيه أن الوقت من جهاز الطالب")

section("a device clock set to the future is not believed")
s2 = student(1)
with A.app.app_context():
    ahead = A.utcnow() + timedelta(days=3)
ok(s2.post(f"/api/student/runs/{RID}/submit",
           json={"answers": {"1": "0"}, "offline_at": ahead.isoformat() + "Z"}), "future")
with A.app.app_context():
    a2 = A.ExamAttempt.query.filter_by(run_id=RID).join(A.Student).filter(
        A.Student.sid == roster[1]["sid"]).first()
    assert a2.status == "submitted"
    assert a2.offline_at is None, "a future hand-in time was stored as fact"
print(" وقتٌ في المستقبل يُتجاهل، والتسليم يُقبل")

section("sending the queued hand-in twice does not change the mark")
again = s.post(f"/api/student/runs/{RID}/submit", json={"answers": {"1": "1"}})
assert again.status_code == 409, again.status_code
# the client treats 409 as a success and clears its queue, so the device must
# never be left holding a hand-in the server already has
page0 = A.app.test_client().get("/exam").data.decode()
assert "r.status === 409" in page0, "a 409 would leave the hand-in queued forever"
with A.app.app_context():
    a3 = A.ExamAttempt.query.filter_by(run_id=RID).join(A.Student).filter(
        A.Student.sid == roster[0]["sid"]).first()
    assert a3.score == a.score, f"the mark moved: {a.score} → {a3.score}"
print(f" محاولة ثانية ترجع 409 والدرجة ثابتة عند {a3.score}")

section("the device keeps the answers itself, before any network call")
page = A.app.test_client().get("/exam").data.decode()
assert "localStorage" in page, "nothing is written to the device"
assert "vaultWrite" in page and "recoverPending" in page
# the answer must reach storage without awaiting the network
pick = re.search(r"function pick\(qid,v,node\)\{(.*?)\n\}", page, re.S).group(1)
assert "vaultWrite()" in pick, "an answer is not stored until the autosave timer"
assert "await" not in pick, "storing an answer waits on the network"
print(" كل إجابة تُكتب على الجهاز فورًا، بلا انتظار الشبكة")

section("a queued hand-in is sent on load, not only when the paper is reopened")
assert "window.addEventListener('online', recoverPending)" in page
assert re.search(r"setInterval\(\(\) => \{ if \(navigator\.onLine\) recoverPending", page)
assert "ME_ID=d.student.id;\n  recoverPending();" in page, \
    "recovery does not run as soon as the student is known"
print(" يُرسل عند عودة الشبكة، وعند كل فتح للصفحة، وكل ٣٠ ثانية")

section("two students on one device never read each other's answers")
assert "vaultKey(runId, studentId){ return `mnr.exam.${runId}.${studentId}`" in page
assert ".endsWith('.' + ME_ID)" in page, "recovery would pick up another student's work"
print(" المفتاح يحمل رقم الطالب، والاسترجاع يأخذ مفاتيحه وحدها")

section("the student is told which state they are in")
for phrase in ["لا اتصال — إجاباتك محفوظة على جهازك",
               "سُلّم — بانتظار الشبكة لإرساله",
               "لا تمسح بيانات المتصفّح"]:
    assert phrase in page, f"missing: {phrase}"
print(" الحالات الثلاث مكتوبة للطالب بلا مصطلحات")
