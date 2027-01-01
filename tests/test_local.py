"""التشغيل المحلّي — a class of 60 on the school's own network, a small file out."""
import gzip
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _harness import boot, ok, teacher, one_grade, tool_named, section

A, t, _ = boot("local")
teacher(t)
g, sec = one_grade(t)
tool = tool_named(g, "اختبار قصير 1")

section("SQLite is set up for a whole class writing at once")
with A.app.app_context():
    mode = A.db.session.execute(A.db.text("PRAGMA journal_mode")).scalar()
    busy = A.db.session.execute(A.db.text("PRAGMA busy_timeout")).scalar()
assert str(mode).lower() == "wal", f"journal_mode is {mode}, not WAL"
assert int(busy) >= 10000, f"busy_timeout is {busy}ms — a blocked write fails too fast"
print(f" journal_mode={mode} · busy_timeout={busy}ms")

section("a double-tap on «ابدأ» does not 500 the student")
ok(t.post(f"/api/sections/{sec['id']}/students", json={"count": 3}), "students")
roster = ok(t.get(f"/api/sections/{sec['id']}/students"), "roster")["students"]
ok(t.post(f"/api/tools/{tool['id']}/questions",
          json={"text": "ما وحدة التخزين؟", "qtype": "mcq",
                "options": ["بايت", "متر"], "correct": "0", "points": 5}), "q")
run = ok(t.post(f"/api/tools/{tool['id']}/runs", json={"section_id": sec["id"]}), "run")

s1 = A.app.test_client()
ok(s1.post("/api/student/login", json={"code": roster[0]["code"]}), "login")
first = ok(s1.post(f"/api/student/runs/{run['id']}", json={}), "tap 1")
again = s1.post(f"/api/student/runs/{run['id']}", json={})
assert again.status_code != 500, f"a second tap returned {again.status_code}"
assert again.status_code in (200, 409), again.status_code
if again.status_code == 200:
    assert again.get_json()["run_id"] == first["run_id"]
print(f" الضغطة الثانية ترجع {again.status_code}، لا 500")

section("the exam payload is small enough for a school's wifi")
paper = s1.get(f"/api/student/runs/{run['id']}")
size = len(paper.data)
assert size < 20000, f"the paper is {size} bytes"
print(f" ورقة الاختبار {size:,} بايت — تبقى على الشبكة المحلّية")

section("the sync file carries the result and nothing else")
ok(t.post(f"/api/sections/{sec['id']}/tools/{tool['id']}/roster-scores",
          json={"scores": {str(roster[0]["id"]): 8, str(roster[1]["id"]): 6}}), "marks")
raw = t.get("/api/sync/export")
assert raw.status_code == 200, raw.status_code
assert raw.headers["Content-Type"] == "application/gzip"
blob = gzip.decompress(raw.data)
data = json.loads(blob)
assert data["v"] == A.SYNC_VERSION
assert data["n"] >= 2, data
row = data["rows"][0]
assert set(row) == {"s", "t", "v", "m", "k", "a"}, row
assert row["s"].startswith("G"), row            # the readable id, not a local row id
assert "answers" not in blob.decode() and "code" not in str(data)
print(f" {data['n']} درجة في {len(raw.data):,} بايت مضغوطة"
      f" ({len(raw.data)/max(data['n'],1):.1f} بايت للدرجة)")
print(" لا إجابات ولا رموز دخول — النتيجة فقط")

section("sending the same file twice changes nothing")
with A.app.app_context():
    before = A.ScoreEntry.query.count()
r1 = ok(t.post("/api/sync/import", data=raw.data,
               content_type="application/gzip"), "import 1")
r2 = ok(t.post("/api/sync/import", data=raw.data,
               content_type="application/gzip"), "import 2")
with A.app.app_context():
    after = A.ScoreEntry.query.count()
assert before == after, f"{before} → {after}: the second upload duplicated rows"
assert r2["added"] == 0, r2
print(f" {r1['updated']} محدَّثة · {r2['added']} مضافة في الثانية · العدد ثابت {after}")

section("a corrupt or foreign file is refused, not half-applied")
for bad, why in [(b"", "ملف فارغ"), (b"not a sync file", "نص عشوائي"),
                 (gzip.compress(b'{"v":999,"rows":[]}'), "إصدار غير مدعوم")]:
    resp = t.post("/api/sync/import", data=bad, content_type="application/gzip")
    assert resp.status_code == 400, f"{why} → {resp.status_code}"
with A.app.app_context():
    assert A.ScoreEntry.query.count() == after
print(" 400 لكل منها، والدرجات لم تُمسّ")

section("an id this account does not know is named, not invented")
foreign = gzip.compress(json.dumps({
    "v": A.SYNC_VERSION, "rows": [
        {"s": "G9s9n99", "t": tool["name"], "v": 5, "m": 10, "k": "m", "a": None},
        {"s": roster[0]["sid"], "t": "أداة لا وجود لها", "v": 5, "m": 10, "k": "m", "a": None},
    ]}, ensure_ascii=False).encode())
d = ok(t.post("/api/sync/import", data=foreign, content_type="application/gzip"), "foreign")
assert d["skipped_students"] == ["G9s9n99"], d
assert d["skipped_tools"] == ["أداة لا وجود لها"], d
assert d["added"] == 0
print(f" تخطّى {d['skipped_students']} و{d['skipped_tools']} وسمّاهما")

section("the launcher finds an address other devices can reach")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import serve
ip = serve.lan_ip()
assert ip and not ip.startswith("127."), f"lan_ip() gave {ip}, which no other device can open"
assert serve.qr(f"http://{ip}:5000/exam"), "no QR produced"
print(f" {ip} — ليست 127.0.0.1، ومعها رمز QR")
