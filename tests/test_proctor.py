"""الاختبار المراقَب — what the page records, and what it honestly cannot."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _harness import boot, ok, teacher, one_grade, tool_named, section

A, t, _ = boot("proctor")
teacher(t)
g, sec = one_grade(t)
tool = tool_named(g, "اختبار قصير 1")

r = ok(t.post(f"/api/sections/{sec['id']}/students", json={"names": "نورة سالم\nبدر خالد"}), "students")
codes = [s["code"] for s in r["students"]]
sids = [s["sid"] for s in r["students"]]

ok(t.post(f"/api/tools/{tool['id']}/questions",
          json={"text": "ما وحدة التخزين؟", "qtype": "mcq",
                "options": ["بايت", "متر"], "correct": "0", "points": 5}), "q1")
ok(t.post(f"/api/tools/{tool['id']}/questions",
          json={"text": "الخوارزمية خطوات مرتّبة.", "qtype": "tf",
                "correct": "true", "points": 5}), "q2")

section("a watched run is opt-in, and off by default")
plain = ok(t.post(f"/api/tools/{tool['id']}/runs",
                  json={"section_id": sec["id"]}), "plain run")
assert plain["locked"] is False, plain
run = ok(t.post(f"/api/tools/{tool['id']}/runs",
                json={"section_id": sec["id"],
                      "locked": True, "max_violations": 3}), "watched run")
assert run["locked"] is True and run["max_violations"] == 3
print(" off unless the teacher asks for it ✓")

section("the student is told before they start")
s1 = A.app.test_client()
ok(s1.post("/api/student/login", json={"code": codes[0]}), "student login")
listing = ok(s1.get("/api/student/me"), "exams")
watched = next(e for e in listing["exams"] if e["run_id"] == run["id"])
assert watched["locked"] is True and watched["max_violations"] == 3, watched
print(" the exam is marked مراقَب in the list, with its limit, before entering")

paper = ok(s1.post(f"/api/student/runs/{run['id']}", json={}), "start")
assert paper["locked"] is True and paper["violations"] == 0

section("leaving the page is recorded, with what and when")
d = ok(s1.post(f"/api/student/runs/{run['id']}/violation", json={"kind": "hidden"}), "v1")
assert d == {"count": 1, "max": 3, "submitted": False}, d
ok(s1.post(f"/api/student/runs/{run['id']}/violation", json={"kind": "copy"}), "v2")
rid = run["id"]
aid = next(x["attempt_id"] for x in ok(t.get(f"/api/runs/{rid}"), "run")["roster"]
           if x["attempt_id"])
a = ok(t.get(f"/api/runs/{rid}/attempts/{aid}"), "review")["attempt"]
assert a["violation_count"] == 2, a
assert [v["kind"] for v in a["violations"]] == ["hidden", "copy"], a["violations"]
assert all(v["at"] and v["label"] for v in a["violations"]), a["violations"]
print(f" teacher reads: {', '.join(v['label'] for v in a['violations'])}")

section("an unknown kind is stored as a plain leave, never as free text")
ok(s1.post(f"/api/student/runs/{run['id']}/violation",
           json={"kind": "<script>alert(1)</script>"}), "junk kind")
a = ok(t.get(f"/api/runs/{rid}/attempts/{aid}"), "review2")["attempt"]
assert a["violations"][-1]["kind"] == "blur", a["violations"][-1]
print(" the log cannot be used to inject text into the teacher's page ✓")

section("at the limit the paper is submitted, and graded like any other")
assert a["violation_count"] == 3
assert a["auto_submitted"] is True, a
assert a["status"] == "submitted", a
assert a["score"] is not None
print(f" auto-submitted at 3 · graded {a['score']}/{a['max_score']}")

section("the count only ever goes up")
# A student's own browser reports these, so it must not be able to clear them.
before = a["violation_count"]
s1.post(f"/api/student/runs/{run['id']}/violation", json={"kind": "blur", "count": 0})
a2 = ok(t.get(f"/api/runs/{rid}/attempts/{aid}"), "review3")["attempt"]
assert a2["violation_count"] >= before, (before, a2["violation_count"])
print(" a client cannot lower its own count ✓")

section("a run the teacher did not watch records nothing")
s2 = A.app.test_client()
ok(s2.post("/api/student/login", json={"code": codes[1]}), "login 2")
p2 = ok(s2.post(f"/api/student/runs/{plain['id']}", json={}), "plain start")
assert p2["locked"] is False and p2.get("max_violations") is None, p2
print(" an ordinary exam stays an ordinary exam ✓")
print("\n NOTE: all of this watches ONE browser tab. It cannot see a second")
print(" device, a book, or the student next to them. It is evidence, not a lock.")
