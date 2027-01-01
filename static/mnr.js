/* المنارة — the handful of helpers every page uses.
   Kept small on purpose: one way to call the API, one way to tell
   the teacher a save worked, one way to write a date in Arabic. */

/* ── the "more" sheet on phones ── */
function mnrSheet(open){
  var s = document.getElementById('mnrSheet');
  if (!s) return;
  s.classList.toggle('open', open);
  document.body.style.overflow = open ? 'hidden' : '';
}
document.addEventListener('keydown', function(e){ if (e.key === 'Escape') mnrSheet(false); });

/* ── confirmation the teacher cannot miss ──
   Every write says what happened, in the same words as the button. */
var _flashTimer;
function flash(message, kind){
  kind = kind || 'ok';
  var old = document.querySelector('.flash');
  if (old) old.remove();
  clearTimeout(_flashTimer);
  var tick = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>';
  var bang = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5v.01"/></svg>';
  var el = document.createElement('div');
  el.className = 'flash ' + kind;
  el.setAttribute('role', kind === 'err' ? 'alert' : 'status');
  el.innerHTML = (kind === 'err' ? bang : tick) + '<span></span>';
  el.querySelector('span').textContent = message;
  document.body.appendChild(el);
  _flashTimer = setTimeout(function(){
    el.style.transition = 'opacity .25s'; el.style.opacity = '0';
    setTimeout(function(){ el.remove(); }, 260);
  }, kind === 'err' ? 5200 : 2800);
}

/* ── one way to call the API (mnrFetch — pages may define their own `api`) ──
   Returns parsed JSON, throws an Error carrying the server's Arabic message. */
async function mnrFetch(url, options){
  options = options || {};
  if (options.body && typeof options.body !== 'string'){
    options.body = JSON.stringify(options.body);
    options.headers = Object.assign({'Content-Type': 'application/json'}, options.headers || {});
  }
  var res = await fetch(url, options);
  var data = null;
  try { data = await res.json(); } catch (e) { /* 204 and file responses have no body */ }
  if (!res.ok){
    var err = new Error((data && (data.error || data.message)) || 'تعذّر الاتصال بالخادم');
    err.status = res.status; err.data = data;
    throw err;
  }
  return data;
}

/* ── dates, written the way they are read here ──
   "١٢ ديسمبر ٢٠٢٦" rather than an ambiguous 10/05/2026. */
var MNR_MONTHS = ['يناير','فبراير','مارس','أبريل','مايو','يونيو',
                  'يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
var MNR_DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];

function arDate(value, opts){
  if (!value) return '—';
  var d = (value instanceof Date) ? value : new Date(String(value).slice(0, 10) + 'T00:00:00');
  if (isNaN(d)) return '—';
  var text = d.getDate() + ' ' + MNR_MONTHS[d.getMonth()] + ' ' + d.getFullYear();
  if (opts && opts.weekday) text = MNR_DAYS[d.getDay()] + '، ' + text;
  return text;
}

/* "اليوم" / "أمس" / "قبل ٣ أيام" — for things that just happened. */
function arWhen(value){
  if (!value) return '—';
  var d = new Date(String(value).slice(0, 10) + 'T00:00:00');
  if (isNaN(d)) return '—';
  var today = new Date(); today.setHours(0, 0, 0, 0);
  var days = Math.round((today - d) / 86400000);
  if (days === 0) return 'اليوم';
  if (days === 1) return 'أمس';
  if (days > 1 && days < 7) return 'قبل ' + days + ' أيام';
  return arDate(d);
}

/* Today as YYYY-MM-DD in local time — `new Date().toISOString()` is UTC
   and rolls the date over a few hours early in Oman. */
function todayISO(){
  var d = new Date();
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0')
         + '-' + String(d.getDate()).padStart(2, '0');
}

/* Arabic-Indic digits typed on an Arabic keyboard, read as numbers. */
function arabicToLatinDigits(s){
  return String(s == null ? '' : s)
    .replace(/[\u0660-\u0669]/g, function(c){ return String(c.charCodeAt(0) - 0x0660); })
    .replace(/[\u06F0-\u06F9]/g, function(c){ return String(c.charCodeAt(0) - 0x06F0); });
}

function escapeHtml(s){
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

/* A browser renders <input type="date"> in its own locale, so an Arabic page
   still shows 10/05/2026. The control cannot be restyled, so the readable date
   goes beside it. Any input with data-ar-date gets one. */
function mnrDateLabels(root){
  (root || document).querySelectorAll('input[type=date][data-ar-date]').forEach(inp => {
    let tag = inp.parentElement.querySelector('.ardate');
    if (!tag){
      tag = document.createElement('span');
      tag.className = 'ardate';
      tag.setAttribute('aria-live', 'polite');
      inp.insertAdjacentElement('afterend', tag);
    }
    const paint = () => {
      tag.textContent = inp.value ? arDate(inp.value) : '';
      tag.hidden = !inp.value;
    };
    if (!inp.dataset.arBound){ inp.addEventListener('change', paint); inp.dataset.arBound = '1'; }
    paint();
  });
}
document.addEventListener('DOMContentLoaded', () => mnrDateLabels());
