"""نسخة احتياطية تُفتح فعلًا — one machine holds everything, so this is the only copy."""
import os
import sqlite3
import sys
import threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _harness import boot, ok, teacher, one_grade, tool_named, section

A, t, _ = boot("backup")
teacher(t)
g, sec = one_grade(t)
tool = tool_named(g, "اختبار قصير 1")
ok(t.post(f"/api/sections/{sec['id']}/students", json={"count": 5}), "students")
roster = ok(t.get(f"/api/sections/{sec['id']}/students"), "roster")["students"]
ok(t.post(f"/api/sections/{sec['id']}/tools/{tool['id']}/roster-scores",
          json={"scores": {str(roster[0]["id"]): 9, str(roster[1]["id"]): 7}}), "marks")

section("a backup is taken, opened and checked before it is kept")
made = ok(t.post("/api/backup"), "backup")
assert os.path.exists(made["path"]), made
c = sqlite3.connect(made["path"])
try:
    assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    students = c.execute("SELECT COUNT(*) FROM student").fetchone()[0]
    marks = c.execute("SELECT COUNT(*) FROM score_entry").fetchone()[0]
finally:
    c.close()
assert students == made["students"] and marks == made["marks"]
assert marks >= 2, marks
print(f" {made['name']} — {made['bytes']/1024:.0f} ك.ب · {students} طالبًا · {marks} درجة")

section("the copy carries everything, not just the marks")
c = sqlite3.connect(made["path"])
try:
    for table in ("user", "grade", "section", "student", "tool", "score_entry"):
        n = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert n > 0, f"{table} is empty in the backup — it could not rebuild"
finally:
    c.close()
print(" المستخدم · الصفوف · الشعب · الطلبة · الأدوات · الدرجات")

section("taken while the class is still writing")
stop = threading.Event()
errors = []


def hammer():
    cl = A.app.test_client()
    # sign in, not register: teacher() would try to create t1 again and the
    # client would be left signed out, turning every write into a redirect
    cl.post("/login", data={"username": "t1", "password": "pw"},
            follow_redirects=True)
    while not stop.is_set():
        r = cl.post(f"/api/sections/{sec['id']}/tools/{tool['id']}/roster-scores",
                    json={"scores": {str(roster[2]["id"]): 5}})
        if r.status_code not in (200, 201):
            errors.append(r.status_code)


threads = [threading.Thread(target=hammer, daemon=True) for _ in range(4)]
[th.start() for th in threads]
under_load = ok(t.post("/api/backup"), "backup under load")
stop.set()
[th.join(timeout=5) for th in threads]
assert not errors, f"writes failed during the backup: {errors[:5]}"
c = sqlite3.connect(under_load["path"])
try:
    assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
finally:
    c.close()
print(" الكتابة لم تتوقّف، والنسخة سليمة")

section("the whole database is refused when it is not one teacher's alone")
with A.app.app_context():
    A.db.session.add(A.User(username="other", school="مدرسة ثانية", email="o@s.om",
                            password_hash=A.generate_password_hash("x")))
    A.db.session.commit()
resp = t.get("/api/backup/download")
assert resp.status_code == 403, resp.status_code
assert "بيانات الجميع" in resp.get_json()["error"]
print(" ٤٠٣ — الملف يحمل كل المعلّمين، فلا يُنزّله واحد منهم")

section("and handed over when the machine is one teacher's")
with A.app.app_context():
    A.db.session.delete(A.User.query.filter_by(username="other").first())
    A.db.session.commit()
resp = t.get("/api/backup/download")
assert resp.status_code == 200, resp.status_code
assert "attachment" in resp.headers["Content-Disposition"]
assert resp.data[:16].startswith(b"SQLite format 3"), "that is not a database file"
print(f" {len(resp.data)/1024:.0f} ك.ب، وتبدأ بترويسة SQLite")

section("old copies are rotated, recent ones kept")
folder = os.path.abspath(A.backup_dir())
kept = [f for f in os.listdir(folder) if f.startswith("manarah-")]
assert len(kept) <= A.BACKUP_KEEP, f"{len(kept)} copies, keep is {A.BACKUP_KEEP}"
print(f" {len(kept)} نسخة محفوظة، الحدّ {A.BACKUP_KEEP}")
