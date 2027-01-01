"""نقل الدرجات إلى منصة الوزارة — name matching, and refusing to guess."""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _harness import boot, ok, teacher, one_grade, tool_named, section

A, t, _ = boot("moe")
teacher(t)
g, sec = one_grade(t)
tool = tool_named(g, "اختبار قصير 1")

section("the two normalisers must agree, or nothing matches")
# app.py normalises the teacher's roster; static/moe-fill.js normalises the
# ministry page. They run on different machines over the same names.
js = open(os.path.join(os.path.dirname(__file__), "..", "static", "moe-fill.js"),
          encoding="utf-8").read()
for ch in ["\\u064B-\\u0652\\u0670", "\\u0640", "\\u0623\\u0625\\u0622\\u0671",
           "\\u0649", "\\u0629", "\\u0624", "\\u0626"]:
    assert ch in js, f"the script no longer handles {ch}"
assert "'بن'" in js, "the script no longer drops بن"
for raw, want in [
    ("أحمد جمال", "احمد جمال"),
    ("الحوارى فهد", "الحواري فهد"),
    ("خليفة حمد", "خليفه حمد"),
    ("سلطان بن حمد", "سلطان حمد"),
    ("مؤيد سعد", "مويد سعد"),
    ("رائد رشيد", "رايد رشيد"),
    ("الخطّاب ابراهيم", "الخطاب ابراهيم"),
    ("محمـد   سالم", "محمد سالم"),
]:
    assert A.moe_norm(raw) == want, f"{raw!r} → {A.moe_norm(raw)!r}, wanted {want!r}"
print(" همزات · تاء مربوطة · ألف مقصورة · تشكيل · تطويل · «بن» ✓")

section("the command carries the marks, and never submits")
ok(t.post(f"/api/sections/{sec['id']}/students",
          json={"names": "أحمد سالم\nفاطمة علي\nمريم خالد"}), "students")
stids = [s["id"] for s in ok(t.get(f"/api/sections/{sec['id']}/students"), "list")["students"]]
ok(t.post(f"/api/sections/{sec['id']}/tools/{tool['id']}/roster-scores",
          json={"scores": {str(stids[0]): 9, str(stids[1]): 7.5}}), "marks")

d = ok(t.get(f"/api/sections/{sec['id']}/moe-fill?tool={tool['id']}"), "generate")
assert d["js"].startswith("javascript:"), d["js"][:40]
assert "احمد سالم" in d["js"] or "%D8%A7" in d["js"], "the roster is not in the command"
body = open(os.path.join(os.path.dirname(__file__), "..", "static", "moe-fill.js"),
            encoding="utf-8").read()
assert not re.search(r"\.(submit|click)\s*\(", body), "the script must never save for the teacher"
assert "احفظ بنفسك" in body, "the script must tell the teacher to save"
print(f" {d['ready']} من {d['roster']} جاهزة · الأمر لا يحفظ ✓")

section("a student with no mark is named, not silently skipped")
assert d["ready"] == 2 and len(d["blank"]) == 1, d
assert d["blank"][0]["name"] == "مريم خالد", d["blank"]
assert "لا درجة" in d["blank"][0]["why"]
print(f" {d['blank'][0]['name']} — {d['blank'][0]['why']}")

section("two names that normalise alike are refused, not guessed")
ok(t.post(f"/api/sections/{sec['id']}/students", json={"names": "أحمد سالم"}), "twin")
d2 = ok(t.get(f"/api/sections/{sec['id']}/moe-fill?tool={tool['id']}"), "regenerate")
assert d2["duplicates"], "a clash must be reported"
assert d2["duplicates"][0]["name"] == "احمد سالم", d2["duplicates"]
assert len(d2["duplicates"][0]["students"]) == 2
print(" «احمد سالم» مرّتين → تُخطّى وتُعرض، فلا تُكتب درجة على الطالب الخطأ")

section("the whole term is the default, one tool on request")
whole = ok(t.get(f"/api/sections/{sec['id']}/moe-fill"), "whole term")
assert whole["scope"] == "مجموع الفصل", whole["scope"]
one = ok(t.get(f"/api/sections/{sec['id']}/moe-fill?tool={tool['id']}"), "one tool")
assert one["scope"] == tool["name"], one["scope"]
assert one["out_of"] == tool["max_score"]
print(f" مجموع الفصل من {whole['out_of']} · {one['scope']} من {one['out_of']}")

section("another teacher's section is refused")
assert t.get("/api/sections/99999/moe-fill").status_code in (403, 404)
print(" 403/404 ✓")
