"""القياس — totals, bands, and the rounding that the bot must agree with."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _harness import boot, ok, teacher, one_grade, tool_named, section

A, t, _ = boot("measurement")
teacher(t)
g, sec = one_grade(t)

section("rounding is exact decimal, not binary float")
# 19.9 out of 40 is exactly 49.75%. In float it comes out 49.74999999999999
# and the naive round() gives 49.7, while Postgres, Excel and the ministry's
# sheets all say 49.8. A bot reading the database would contradict the site.
assert (19.9 / 40) * 100 != 49.75, "the float hazard this guards against is gone"
assert A.pct_of(19.9, 40) == 49.8, A.pct_of(19.9, 40)
assert A.pct_of(11.3 + 8.6, 40) == 49.8
print(f" 19.9/40 → {A.pct_of(19.9, 40)}% (float path would say {round(19.9 / 40 * 100, 1)})")

section("half goes away from zero, at every scale")
for value, places, want in [(49.75, 1, 49.8), (0.125, 2, 0.13), (2.5, 0, 3.0), (54.95, 1, 55.0)]:
    got = A.r(value, places)
    assert got == want, f"r({value}, {places}) = {got}, wanted {want}"
print(" 49.75→49.8 · 0.125→0.13 · 2.5→3 · 54.95→55.0")

section("a mark on a band boundary lands in the higher band")
# 54.95 rounds to 55.0, and 55 is قيد التطوّر. Rounding down would have
# dropped the student a whole level on a hundredth of a mark.
assert A.band_of(A.pct_of(21.98, 40)) == "قيد التطوّر", A.pct_of(21.98, 40)
assert A.band_of(55) == "قيد التطوّر"
assert A.band_of(54.9) == "مبتدئ"
assert A.band_of(85) == "متقدّم" and A.band_of(70) == "متمكّن"
print(" 21.98/40 = 54.95 → 55.0 → قيد التطوّر, not مبتدئ")

section("banked out of the term is not the same as standing so far")
r = ok(t.post(f"/api/sections/{sec['id']}/students",
              json={"names": "سالم ناصر\nهدى راشد"}), "students")
stid = r["students"][0]["id"]
quiz = tool_named(g, "اختبار قصير 1")
ok(t.post(f"/api/sections/{sec['id']}/tools/{quiz['id']}/roster-scores",
          json={"scores": {str(stid): quiz["max_score"]}}), "full marks on one tool")

rec = ok(t.get(f"/api/students/{stid}/record"), "record")
assert rec["percent"] == 100.0, rec["percent"]          # perfect in what was measured
assert rec["earned"] < rec["full_total"], rec           # but most of the term is unbanked
assert rec["earned"] == quiz["max_score"], rec["earned"]
print(f" full marks on one tool → standing {rec['percent']}%,"
      f" banked {rec['earned']} of {rec['full_total']}")
print(" the two numbers stay separate, so week 3 never looks like failure")
