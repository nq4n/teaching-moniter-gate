"""لا شيء يخرج للإنترنت — the lab has none, so the page must not need it."""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _harness import boot, section

A, t, _ = boot("assets")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

section("no page reaches outside the teacher's own machine")
offenders = []
for folder, exts in (("templates", (".html",)), ("static", (".css", ".js"))):
    for name in sorted(os.listdir(os.path.join(ROOT, folder))):
        if not name.endswith(exts):
            continue
        text = open(os.path.join(ROOT, folder, name), encoding="utf-8").read()
        for url in re.findall(r'https?://[^\s"\'()<>]+', text):
            if "claude.ai" in url or url.startswith("http://www.w3.org"):
                continue          # a comment link, or an XML namespace
            offenders.append(f"{folder}/{name}: {url}")
assert not offenders, (
    "these would need the internet during an exam:\n  " + "\n  ".join(offenders))
print(" لا رابط خارجي في أي قالب أو ملف تنسيق")

section("the font is on disk, in the weights the pages use")
fonts = os.path.join(ROOT, "static", "fonts")
files = [f for f in os.listdir(fonts) if f.endswith(".woff2")]
assert files, "no font files — the page would fall back to a system font"
css = open(os.path.join(ROOT, "static", "fonts.css"), encoding="utf-8").read()
for weight in ("400", "500", "600", "700"):
    assert f"font-weight:{weight}" in css, f"weight {weight} is used but not served"
for ref in re.findall(r"url\('/static/fonts/([^']+)'\)", css):
    assert os.path.exists(os.path.join(fonts, ref)), f"fonts.css points at a missing {ref}"
total = sum(os.path.getsize(os.path.join(fonts, f)) for f in files)
print(f" {len(files)} ملفات · {total/1024:.0f} ك.ب · كلها من الجهاز")

section("every page asks for the local font, none for Google's")
for name in ("base.html", "login.html", "register.html", "student.html"):
    text = open(os.path.join(ROOT, "templates", name), encoding="utf-8").read()
    assert "/static/fonts.css" in text, f"{name} does not load the local font"
    assert "fonts.googleapis" not in text and "fonts.gstatic" not in text, name
print(" base · login · register · student")

section("marks are never cached, the font always is")
c = A.app.test_client()
assert c.get("/static/fonts/" + files[0]).headers["Cache-Control"] == \
    "public, max-age=31536000, immutable"
assert "no-store" in c.get("/api/student/me").headers.get("Cache-Control", "")
print(" الخط سنة · /api لا يُخزَّن إطلاقًا")

section("the install button cannot show where it cannot work")
page = c.get("/exam").data.decode()
assert "installBtn" in page and "hidden" in page
assert ".install[hidden]{display:none}" in page, \
    "an author display rule would override the hidden attribute"
print(" مخفي حتى يقول المتصفّح إن التثبيت ممكن")

section("the service worker never caches a mark")
sw = open(os.path.join(ROOT, "static", "sw.js"), encoding="utf-8").read()
assert "url.pathname.startsWith('/api/')" in sw and "return;" in sw
assert "req.method !== 'GET'" in sw, "a saved answer could be served from cache"
print(" يخزّن الصفحة فقط، لا الورقة ولا الإجابات ولا الدرجات")
