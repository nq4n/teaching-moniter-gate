(function () {
  /* تعبئة درجات منصة وزارة التربية — المنارة
     يملأ الخانات ويقف. لا يحفظ: المعلّم يراجع ما نزل ثم يحفظ بنفسه.
     سكربتٌ يكتب ويحفظ معًا هو سكربت لا يراجعه أحد. */
  var G = /*__MARKS__*/{};

  /* Must stay identical to moe_norm() in app.py. The two run on different
     machines over the same names; one rule out of step is a silent non-match
     that the teacher only finds as an empty box. */
  function norm(s) {
    s = String(s)
      .replace(/[\u064B-\u0652\u0670]/g, '')   // حركات
      .replace(/\u0640/g, '')                  // تطويل
      .replace(/[\u0623\u0625\u0622\u0671]/g, '\u0627')  // أإآٱ → ا
      .replace(/\u0649/g, '\u064A')            // ى → ي
      .replace(/\u0629/g, '\u0647')            // ة → ه
      .replace(/\u0624/g, '\u0648')            // ؤ → و
      .replace(/\u0626/g, '\u064A');           // ئ → ي
    return s.split(/\s+/).filter(function (t) { return t && t !== 'بن'; }).join(' ');
  }

  var filled = 0, onPageOnly = [], seen = {};
  var boxes = document.querySelectorAll('input[id$="_tbMark"]');

  if (!boxes.length) {
    alert('لم أجد خانات الدرجات في هذه الصفحة.\n\n'
        + 'افتح صفحة إدخال الدرجات في منصة الوزارة أولًا، '
        + 'وتأكّد أن كشف الطلبة ظاهر، ثم شغّل الأمر مرة أخرى.');
    return;
  }

  boxes.forEach(function (inp) {
    var el = inp, item = null;
    for (var i = 0; i < 20 && el; i++) {
      if (/اسم الطالب/.test(el.textContent || '')) { item = el; break; }
      el = el.parentElement;
    }
    if (!item) return;

    var c = item.cloneNode(true);
    c.querySelectorAll('select').forEach(function (x) { x.remove(); });
    var txt = c.textContent.replace(/\s+/g, ' ').trim();
    var m = txt.match(/اسم الطالب\s*(.+?)\s*(?:-\s*\d|التقويم)/);
    var nm = m ? norm(m[1]) : null;
    if (!nm) return;

    seen[nm] = 1;
    if (G[nm] != null) {
      inp.value = String(G[nm]);
      inp.dispatchEvent(new Event('input', {bubbles: true}));
      inp.dispatchEvent(new Event('change', {bubbles: true}));
      filled++;
    } else {
      onPageOnly.push(nm);
    }
  });

  var mineOnly = Object.keys(G).filter(function (k) { return !seen[k]; });
  var total = Object.keys(G).length;
  var msg = 'عُبّئت ' + filled + ' من ' + total + ' درجة.';
  if (onPageOnly.length)
    msg += '\n\nفي الصفحة ولم أجد له درجة عندك (' + onPageOnly.length + '):\n'
         + onPageOnly.join('\n');
  if (mineOnly.length)
    msg += '\n\nعندك ولم أجده في الصفحة (' + mineOnly.length + '):\n'
         + mineOnly.join('\n');
  msg += '\n\nراجع الخانات ثم احفظ بنفسك.';
  alert(msg);
})();
