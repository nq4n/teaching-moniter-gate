#!/usr/bin/env python3
"""المنارة — تشغيل محلّي في المدرسة.

Run this on the teacher's laptop. Every device in the lab opens the address it
prints, and the whole exam — papers, answers, marking — happens on the school's
own network. Nothing but a small sync file needs the internet.

Why this exists instead of `python app.py`: that starts Werkzeug's development
server, which is fine for one person and wrong for thirty. This starts waitress,
which is a real WSGI server, pure Python, and needs nothing compiled — so it
runs the same on the laptop as it does on a server.

    python serve.py                 # يخدم الشبكة المحلّية على المنفذ 5000
    python serve.py --port 8080
    python serve.py --only-me       # للجهاز نفسه فقط، لا للشبكة
"""
import argparse
import os
import socket
import sys
import threading
import time

BOLD, DIM, BLUE, GREEN, YELLOW, RESET = (
    "\033[1m", "\033[2m", "\033[94m", "\033[92m", "\033[93m", "\033[0m")


def lan_ip():
    """The address other devices on this network can actually reach.

    Reading the hostname gives 127.0.0.1 on most machines, which no other
    device can open. Asking the routing table which interface would carry a
    packet out gives the real one, and opens no connection.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))          # UDP: nothing is sent
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def qr(text):
    try:
        import qrcode
    except ImportError:
        return None
    q = qrcode.QRCode(border=1)
    q.add_data(text)
    q.make(fit=True)
    m = q.get_matrix()
    # two rows per line via half-blocks, so the square fits a terminal
    out = []
    for y in range(0, len(m), 2):
        line = ""
        for x in range(len(m[0])):
            top = m[y][x]
            bot = m[y + 1][x] if y + 1 < len(m) else False
            line += "█" if top and bot else "▀" if top else "▄" if bot else " "
        out.append(line)
    return "\n".join(out)


def port_free(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--port", type=int, default=int(os.getenv("PORT", 5000)))
    ap.add_argument("--only-me", action="store_true",
                    help="اخدم هذا الجهاز وحده، لا الشبكة")
    ap.add_argument("--threads", type=int, default=16,
                    help="عدد الطلبات المتزامنة (الافتراضي ١٦، يكفي صفًّا كاملًا)")
    ap.add_argument("--no-qr", action="store_true")
    args = ap.parse_args()

    host = "127.0.0.1" if args.only_me else "0.0.0.0"
    if not port_free(host, args.port):
        print(f"{YELLOW}المنفذ {args.port} مشغول.{RESET} "
              f"جرّب:  python serve.py --port {args.port + 1}")
        return 1

    if not os.getenv("SECRET_KEY"):
        # Sessions are signed with this. Left at the default, a student who
        # knows it can forge another student's session.
        print(f"{YELLOW}تنبيه: SECRET_KEY غير مضبوط.{RESET} "
              "للاستخدام الحقيقي اضبطه قبل التشغيل:")
        print(f"  {DIM}export SECRET_KEY='<نص طويل عشوائي>'{RESET}\n")

    from app import app                      # imported late: it runs init_db()

    ip = None if args.only_me else lan_ip()
    local = f"http://127.0.0.1:{args.port}"
    shared = f"http://{ip}:{args.port}" if ip else None

    print(f"\n{BOLD}المنارة — تشغيل محلّي{RESET}")
    print("─" * 46)
    print(f"  على هذا الجهاز   {BLUE}{local}{RESET}")
    if shared:
        print(f"  لأجهزة الطلبة    {GREEN}{BOLD}{shared}/exam{RESET}")
        print(f"  {DIM}يجب أن تكون الأجهزة على شبكة المدرسة نفسها.{RESET}")
        if not args.no_qr:
            art = qr(f"{shared}/exam")
            if art:
                print()
                for line in art.splitlines():
                    print("  " + line)
                print(f"  {DIM}امسح الرمز بكاميرا الجهاز لفتح صفحة الاختبار.{RESET}")
    else:
        print(f"  {DIM}وضع «هذا الجهاز وحده» — لا تصل إليه أجهزة أخرى.{RESET}")
    print("─" * 46)
    print(f"  {DIM}للإيقاف: Ctrl+C{RESET}\n")

    from waitress import serve
    try:
        serve(app, host=host, port=args.port, threads=args.threads,
              ident="Manarah", clear_untrusted_proxy_headers=True)
    except KeyboardInterrupt:
        print("\nتوقّف الخادم. الدرجات محفوظة في قاعدة البيانات.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
