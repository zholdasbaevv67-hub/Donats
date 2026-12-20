# -*- coding: utf-8 -*-
# DONAT SHOPS BOT v2: do'kon, hamyon, chek bilan to'ldirish, FazerCards avto buyurtma, narxlar so'mda.
# O'rnatish (Pydroid 3 -> Pip):  pyTelegramBotAPI   va   fazercards-python-sdk
# Ishga tushirish: bu faylni Run qiling.

import sqlite3, threading, html, re, time, math, random
import telebot
from telebot import types

# ============ SOZLAMALAR (faqat shu yerni to'ldiring) ============
BOT_TOKEN = "9225572610:AAEs0rfYd6QVImiNwLRHjZGPkH7Sf_XwYa0"   # @BotFather tokeni. Hech kimga ko'rsatmang!
ADMIN_ID = 9039433759                          # Sizning Telegram ID raqamingiz (@userinfobot)
FAZER_KEY = "fc_37a19ccec8b45833969adc88"                        # FazerCards API kaliti. Bo'sh qoldirsangiz: qo'lda rejim
KARTA = "9860 3501 4664 1146"
KARTA_EGASI = "Perizat Joldasbaeva"
MIN_SUM = 1000

# (id, nomi, so'raladi: id/tg/akk, birlik, [(miqdor, narx so'm)])  <- provayder topilmasa shu narxlar ishlaydi
GAMES = [
 ("ffc", "🇺🇿 Free Fire (CIS)", "id", "Olmos", [(100,12000),(310,36000),(520,60000),(1060,120000),(2180,240000),(5600,600000)]),
 ("ffp", "🇵🇱 Free Fire", "id", "Olmos", [(100,13000),(310,39000),(520,65000),(1060,130000),(2180,260000)]),
 ("tgp", "Telegram (premium)", "tg", "oy", [(1,60000),(3,160000),(6,290000),(12,500000)]),
 ("tgs", "Telegram (gift va stars)", "tg", "Stars", [(50,9500),(100,19000),(250,47500),(500,95000),(1000,190000)]),
 ("pubg", "PUBG Mobile", "id", "UC", [(60,15000),(325,75000),(660,150000),(1800,375000),(3850,750000)]),
 ("ml", "Mobile Legends", "id", "Olmos", [(86,20000),(172,40000),(257,60000),(429,100000),(878,200000)]),
 ("rb", "Roblox (akk kirib)", "akk", "Robux", [(400,70000),(800,135000),(1700,270000),(4500,680000)]),
 ("tt", "Tik-Tok (akk kirib)", "akk", "Tanga", [(70,16000),(350,78000),(700,155000),(1400,310000)]),
 ("dls", "DLS (akk kirib)", "akk", "Coin", [(500,20000),(1200,45000),(2600,90000)]),
 ("so", "Standoff 2", "id", "Gold", [(100,14000),(500,65000),(1000,125000),(2500,300000)]),
 ("efa", "E fudboll (android)", "akk", "Coin", [(130,25000),(300,55000),(550,100000),(1040,190000)]),
 ("efi", "E fudboll (ayfon)", "akk", "Coin", [(130,28000),(300,60000),(550,110000),(1040,205000)]),
 ("gm", "Garand mobile", "id", "Donat", [(100,15000),(500,70000),(1000,135000),(2500,330000)]),
 ("ffl", "Free Fire Lv up", "id", "Lv", [(20,25000),(40,50000),(60,75000),(70,90000)]),
]
G = {g[0]: g for g in GAMES}
LABEL = {"id": "Player ID", "tg": "Telegram username (@username)", "akk": "Akkaunt logini (parol so'ralmaydi)"}

# Provayder katalogidan avtomatik qidiriladigan o'yinlar: id -> [kalit so'zlar] (faqat o'yinlar)
MATCH = {"ffc": ["free fire", "cis"], "ffp": ["free fire"], "pubg": ["pubg"], "ml": ["mobile legends"], "so": ["standoff"]}
MATCH_NOT = {"ffp": ["cis"]}
UNIT = {"diamonds": "Olmos", "diamond": "Olmos", "uc": "UC", "gold": "Gold", "coins": "Coin", "coin": "Coin", "cp": "CP"}

# ============ BAZA ============
con = sqlite3.connect("donat2.db", check_same_thread=False)
con.row_factory = sqlite3.Row
lock = threading.Lock()


def x(sql, a=()):
    with lock:
        c = con.execute(sql, a)
        con.commit()
        return c


def q(sql, a=(), one=False):
    c = x(sql, a)
    return c.fetchone() if one else c.fetchall()


x("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, bal INTEGER DEFAULT 0)")
x("CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, game TEXT, label TEXT, offer TEXT, pid TEXT, price INTEGER, status TEXT, ts INTEGER)")
x("CREATE TABLE IF NOT EXISTS topups(id INTEGER PRIMARY KEY AUTOINCREMENT, uid INTEGER, amount INTEGER, status TEXT, ts INTEGER)")
x("CREATE TABLE IF NOT EXISTS packs(id INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT, label TEXT, offer TEXT, price INTEGER)")
x("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT)")


def get_s(k, d=""):
    r = q("SELECT v FROM settings WHERE k=?", (k,), True)
    return r["v"] if r else d


def set_s(k, v):
    x("INSERT OR REPLACE INTO settings(k,v) VALUES(?,?)", (k, str(v)))


for _g in GAMES:  # qo'lda narxlar bilan boshlang'ich paketlar
    if not q("SELECT 1 FROM packs WHERE game=?", (_g[0],), True):
        for qty, pr in _g[4]:
            x("INSERT INTO packs(game,label,offer,price) VALUES(?,?,?,?)", (_g[0], "%d %s" % (qty, _g[3]), "", pr))
if not get_s("ik"):
    set_s("ik", "%06d" % random.randint(0, 999999))

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")
PEND, ERR = {}, {}
MENU = {"🛍 Do‘kon", "💳 Hamyon", "🧾 Tarix", "👤 Profil"}
ST = {"wait": "⏳ Jarayonda", "done": "✅ Bajarildi", "cancel": "❌ Bekor qilindi", "ok": "✅ Tasdiqlandi", "no": "❌ Rad etildi"}


# ============ PROVAYDER (FazerCards) ============
def g_(o, *names):
    for n in names:
        if isinstance(o, dict):
            if n in o and o[n] is not None:
                return o[n]
        else:
            v = getattr(o, n, None)
            if v is not None and not callable(v):
                return v
    return None


def items_(o):
    for n in ("offers", "items", "data", "results"):
        v = g_(o, n)
        if v is not None and not isinstance(v, (str, bytes)):
            try:
                return list(v)
            except TypeError:
                pass
    try:
        return list(o)
    except TypeError:
        return []


_fc = None


def fc():
    global _fc
    if _fc is None:
        from fazercards_sdk import FazerCards
        _fc = FazerCards(FAZER_KEY)
    return _fc


def cats():
    return [(str(g_(c, "code", "id", "slug", "key")), str(g_(c, "name", "title") or "")) for c in items_(fc().topups.all_categories())]


def cat_code(gid, cl=None):
    pinned = get_s("code_" + gid)
    if pinned:
        return pinned
    for code, name in (cl if cl is not None else cats()):
        t = (code + " " + name).lower().replace("_", " ").replace("-", " ")
        if all(w in t for w in MATCH.get(gid, ["\0"])) and not any(w in t for w in MATCH_NOT.get(gid, [])):
            return code
    return None


def uz_label(code, name):
    s = str(name or code).replace("_", " ").strip()
    m = re.match(r"^(\d[\d,.]*)\s*([A-Za-z]+)", s)
    if m:
        return m.group(1) + " " + UNIT.get(m.group(2).lower(), m.group(2).title())
    return s.title()


def uzs(usd):
    rate, mk = float(get_s("rate", "12500")), float(get_s("markup", "15"))
    return int(math.ceil(float(usd) * rate * (1 + mk / 100.0) / 500.0) * 500)


def sync_catalog():
    if not FAZER_KEY:
        return "FAZER_KEY yozilmagan: qo‘lda narxlar ishlayapti."
    rep, cl = [], cats()
    for gid in MATCH:
        g = G[gid]
        code = cat_code(gid, cl)
        if not code:
            rep.append("⚠️ %s: provayderda topilmadi (/katalog, /kod)" % g[1])
            continue
        try:
            offs = items_(fc().topups.offers(code))
        except Exception as e:
            rep.append("❌ %s: %s" % (g[1], str(e)[:80]))
            continue
        rows = []
        for o in offs:
            oc, p = g_(o, "code", "id", "offer_id", "sku", "key"), g_(o, "price", "price_usd")
            if oc is not None and p is not None:
                rows.append((uz_label(oc, g_(o, "name", "title")), str(oc), uzs(p)))
        if not rows:
            rep.append("⚠️ %s: paketlar topilmadi (%s)" % (g[1], code))
            continue
        rows = sorted(rows, key=lambda r: r[2])[:12]
        x("DELETE FROM packs WHERE game=?", (gid,))
        for lb, oc, pr in rows:
            x("INSERT INTO packs(game,label,offer,price) VALUES(?,?,?,?)", (gid, lb, oc, pr))
        rep.append("✅ %s: %d paket (%s)" % (g[1], len(rows), code))
    return "\n".join(rep)


def provider_deliver(gid, offer, pid, oid):
    """True = donat tushdi, False = provayder rad etdi (pul qaytadi), None = qo'lda (admin hal qiladi)."""
    if not FAZER_KEY or not offer:
        return None
    code = cat_code(gid)
    if not code:
        return None
    try:
        o = fc().topups.order(code, offer, pid, idempotency_key="DS%s-%d" % (get_s("ik"), oid))
        st = str(g_(o, "status") or "").lower()
        if st not in ("completed", "failed", "refund", "refunded"):
            o = fc().orders.wait(g_(o, "id"))
            st = str(g_(o, "status") or "").lower()
    except Exception as e:
        print("Provayder xatosi:", e)
        ERR[oid] = "Provayder xatosi: " + str(e)[:150]
        return None
    if st == "completed":
        return True
    if st in ("failed", "refund", "refunded"):
        ERR[oid] = str(g_(o, "fail_reason") or st)
        return False
    ERR[oid] = "Provayder holati: " + st
    return None


# ============ UMUMIY ============
def fm(n):
    return "{:,}".format(n).replace(",", " ") + " so‘m"


def esc(s):
    return html.escape(str(s))


def menu():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True)
    m.add("🛍 Do‘kon", "💳 Hamyon")
    m.add("🧾 Tarix", "👤 Profil")
    return m


def user(u):
    q("INSERT OR IGNORE INTO users(id,name,bal) VALUES(?,?,0)", (u.id, u.first_name or ""))
    return q("SELECT * FROM users WHERE id=?", (u.id,), True)


def is_menu(m):
    if m.content_type == "text" and (m.text in MENU or m.text.startswith("/")):
        bot.send_message(m.chat.id, "Bekor qilindi. Kerakli tugmani qayta bosing.", reply_markup=menu())
        return True
    return False


def valid(t, v):
    if t == "id":
        return v.isdigit() and 6 <= len(v) <= 14
    if t == "tg":
        return bool(re.match(r"^@?\w{5,32}$", v))
    return len(v) >= 3


def btn(t, d):
    return types.InlineKeyboardButton(t, callback_data=d)


# ============ MIJOZ ============
@bot.message_handler(commands=["start"])
def start(m):
    user(m.from_user)
    bot.send_message(m.chat.id, "💎 <b>Donat Shops</b>ga xush kelibsiz!\nO‘yinlarga tez va ishonchli donat soling.", reply_markup=menu())


@bot.message_handler(func=lambda m: m.text == "🛍 Do‘kon")
def shop(m):
    user(m.from_user)
    k = types.InlineKeyboardMarkup(row_width=2)
    k.add(*[btn(g[1], "g:" + g[0]) for g in GAMES])
    bot.send_message(m.chat.id, "🎮 <b>O‘yin yoki xizmatni tanlang:</b>", reply_markup=k)


@bot.message_handler(func=lambda m: m.text == "💳 Hamyon")
def wallet(m):
    u = user(m.from_user)
    k = types.InlineKeyboardMarkup().add(btn("➕ Hisobni to‘ldirish", "top"))
    bot.send_message(m.chat.id, "💰 Balans: <b>%s</b>\n\n💳 Humo karta:\n<code>%s</code>\nEgasi: <b>%s</b>\nEng kam: %s\n\nKartaga o‘tkazing, so‘ng «Hisobni to‘ldirish» tugmasini bosib summa va chekni yuboring."
                     % (fm(u["bal"]), KARTA, esc(KARTA_EGASI), fm(MIN_SUM)), reply_markup=k)


@bot.message_handler(func=lambda m: m.text == "🧾 Tarix")
def history(m):
    u = user(m.from_user)
    a = [(o["ts"], "🎮 #%d %s · %s · %s · %s" % (o["id"], esc(G[o["game"]][1]), esc(o["label"]), fm(o["price"]), ST[o["status"]]))
         for o in q("SELECT * FROM orders WHERE uid=? ORDER BY id DESC LIMIT 8", (u["id"],))]
    a += [(t["ts"], "💰 To‘ldirish %s · %s" % (fm(t["amount"]), ST[t["status"]]))
          for t in q("SELECT * FROM topups WHERE uid=? ORDER BY id DESC LIMIT 8", (u["id"],))]
    a.sort(key=lambda r: -r[0])
    bot.send_message(m.chat.id, "🧾 <b>Tarix</b>\n\n" + ("\n".join(r[1] for r in a[:10]) if a else "Hozircha amallar yo‘q."))


@bot.message_handler(func=lambda m: m.text == "👤 Profil")
def profile(m):
    u = user(m.from_user)
    bot.send_message(m.chat.id, "👤 <b>%s</b>\nID: <code>%d</code>\nBalans: <b>%s</b>" % (esc(u["name"]), u["id"], fm(u["bal"])))


def got_id(m, pk):
    if is_menu(m):
        return
    p = q("SELECT * FROM packs WHERE id=?", (pk,), True)
    if not p:
        return bot.send_message(m.chat.id, "Paket yangilandi. Qaytadan boshlang: 🛍 Do‘kon")
    g = G[p["game"]]
    v = (m.text or "").strip()
    if not valid(g[2], v):
        msg = bot.send_message(m.chat.id, "❌ Noto‘g‘ri kiritildi. Qayta yuboring:")
        return bot.register_next_step_handler(msg, got_id, pk)
    PEND[m.from_user.id] = (pk, v)
    k = types.InlineKeyboardMarkup().add(btn("✅ Tasdiqlash", "ok"), btn("❌ Bekor", "no"))
    bot.send_message(m.chat.id, "🧾 <b>Buyurtmani tekshiring</b>\n\n%s\nPaket: <b>%s</b>\n%s: <code>%s</code>\nNarxi: <b>%s</b>"
                     % (esc(g[1]), esc(p["label"]), LABEL[g[2]].split(" (")[0], esc(v), fm(p["price"])), reply_markup=k)


def got_amount(m):
    if is_menu(m):
        return
    t = (m.text or "").replace(" ", "")
    if not t.isdigit() or int(t) < MIN_SUM:
        msg = bot.send_message(m.chat.id, "❌ Summani raqam bilan yozing (eng kam %s):" % fm(MIN_SUM))
        return bot.register_next_step_handler(msg, got_amount)
    msg = bot.send_message(m.chat.id, "📎 Endi to‘lov chekini (rasm yoki PDF) yuboring:")
    bot.register_next_step_handler(msg, got_chek, int(t))


def got_chek(m, amount):
    if is_menu(m):
        return
    if m.content_type not in ("photo", "document"):
        msg = bot.send_message(m.chat.id, "❌ Chek rasm yoki PDF fayl bo‘lishi kerak. Qayta yuboring:")
        return bot.register_next_step_handler(msg, got_chek, amount)
    u = user(m.from_user)
    tid = x("INSERT INTO topups(uid,amount,status,ts) VALUES(?,?,?,?)", (u["id"], amount, "wait", int(time.time()))).lastrowid
    bot.send_message(m.chat.id, "✅ So‘rov yuborildi. Admin tekshirgach balansingiz to‘ldiriladi.", reply_markup=menu())
    k = types.InlineKeyboardMarkup().add(btn("✅ Tasdiqlash", "t:ok:%d" % tid), btn("❌ Rad etish", "t:no:%d" % tid))
    cap = "💰 To‘ldirish #%d\n<a href=\"tg://user?id=%d\">%s</a> · %s" % (tid, u["id"], esc(u["name"]), fm(amount))
    if m.content_type == "photo":
        bot.send_photo(ADMIN_ID, m.photo[-1].file_id, caption=cap, reply_markup=k)
    else:
        bot.send_document(ADMIN_ID, m.document.file_id, caption=cap, reply_markup=k)


# ============ BUYURTMA ============
def finish(oid, st):
    c = x("UPDATE orders SET status=? WHERE id=? AND status='wait'", (st, oid))
    if c.rowcount == 0:
        return False
    o = q("SELECT * FROM orders WHERE id=?", (oid,), True)
    if st == "cancel":
        x("UPDATE users SET bal=bal+? WHERE id=?", (o["price"], o["uid"]))
        txt = "❌ Buyurtma #%d bekor qilindi. %s hisobingizga qaytarildi." % (oid, fm(o["price"]))
    else:
        txt = "✅ Buyurtma #%d bajarildi! Xaridingiz uchun rahmat 💎" % oid
    try:
        bot.send_message(o["uid"], txt)
    except Exception:
        pass
    return True


def process_order(oid):
    o = q("SELECT * FROM orders WHERE id=?", (oid,), True)
    try:
        res = provider_deliver(o["game"], o["offer"], o["pid"], oid)
    except Exception as e:
        print("Xato:", e)
        ERR[oid] = str(e)[:150]
        res = None
    if res is True:
        return finish(oid, "done")
    if res is False:
        bot.send_message(ADMIN_ID, "ℹ️ Buyurtma #%d provayderda bajarilmadi, pul mijozga qaytarildi. Sabab: %s" % (oid, esc(ERR.get(oid, "?"))))
        return finish(oid, "cancel")
    g = G[o["game"]]
    u = q("SELECT * FROM users WHERE id=?", (o["uid"],), True)
    note = ("\n⚠️ " + esc(ERR[oid])) if oid in ERR else ""
    if g[2] == "akk":
        note += "\n⚠️ Akkaunt: mijozdan parolni o‘zingiz so‘rang."
    k = types.InlineKeyboardMarkup().add(btn("✅ Bajarildi", "a:ok:%d" % oid), btn("❌ Bekor qilish", "a:no:%d" % oid))
    bot.send_message(ADMIN_ID, "🆕 <b>Buyurtma #%d</b> (qo‘lda)\n<a href=\"tg://user?id=%d\">%s</a>\n%s · <b>%s</b>\n%s: <code>%s</code>\nNarxi: %s%s"
                     % (oid, u["id"], esc(u["name"]), esc(g[1]), esc(o["label"]), LABEL[g[2]].split(" (")[0], esc(o["pid"]), fm(o["price"]), note), reply_markup=k)


def topup_decide(tid, ok):
    c = x("UPDATE topups SET status=? WHERE id=? AND status='wait'", ("ok" if ok else "no", tid))
    if c.rowcount == 0:
        return False
    t = q("SELECT * FROM topups WHERE id=?", (tid,), True)
    if ok:
        x("UPDATE users SET bal=bal+? WHERE id=?", (t["amount"], t["uid"]))
    try:
        bot.send_message(t["uid"], ("✅ Hisobingiz %s ga to‘ldirildi!" % fm(t["amount"])) if ok else "❌ To‘ldirish so‘rovingiz rad etildi. Chek noto‘g‘ri bo‘lsa, qayta yuboring.")
    except Exception:
        pass
    return True


@bot.callback_query_handler(func=lambda c: True)
def cb(c):
    d = c.data.split(":")
    u = c.from_user.id
    cid = c.message.chat.id
    bot.answer_callback_query(c.id)
    if d[0] == "g":
        g = G[d[1]]
        k = types.InlineKeyboardMarkup(row_width=1)
        k.add(*[btn("%s — %s" % (p["label"], fm(p["price"])), "p:%d" % p["id"]) for p in q("SELECT * FROM packs WHERE game=? ORDER BY price", (g[0],))])
        bot.send_message(cid, "%s\n<b>Paketni tanlang:</b>" % esc(g[1]), reply_markup=k)
    elif d[0] == "p":
        p = q("SELECT * FROM packs WHERE id=?", (int(d[1]),), True)
        if not p:
            return bot.send_message(cid, "Paket yangilandi. Qaytadan boshlang: 🛍 Do‘kon")
        g = G[p["game"]]
        msg = bot.send_message(cid, "%s · %s\n%s yuboring:" % (esc(g[1]), esc(p["label"]), LABEL[g[2]]))
        bot.register_next_step_handler(msg, got_id, p["id"])
    elif d[0] == "no":
        PEND.pop(u, None)
        bot.send_message(cid, "Bekor qilindi.", reply_markup=menu())
    elif d[0] == "ok":
        pp = PEND.pop(u, None)
        if not pp:
            return bot.send_message(cid, "Muddati o‘tdi. Qaytadan boshlang: 🛍 Do‘kon")
        p = q("SELECT * FROM packs WHERE id=?", (pp[0],), True)
        if not p:
            return bot.send_message(cid, "Paket yangilandi. Qaytadan boshlang: 🛍 Do‘kon")
        user(c.from_user)
        if x("UPDATE users SET bal=bal-? WHERE id=? AND bal>=?", (p["price"], u, p["price"])).rowcount == 0:
            return bot.send_message(cid, "❌ Hisobda mablag‘ yetarli emas. 💳 Hamyon orqali to‘ldiring.")
        oid = x("INSERT INTO orders(uid,game,label,offer,pid,price,status,ts) VALUES(?,?,?,?,?,?,?,?)",
                (u, p["game"], p["label"], p["offer"], pp[1], p["price"], "wait", int(time.time()))).lastrowid
        bot.send_message(cid, "✅ Buyurtma #%d qabul qilindi. Natija shu yerga yuboriladi." % oid, reply_markup=menu())
        threading.Thread(target=process_order, args=(oid,), daemon=True).start()
    elif d[0] == "top":
        msg = bot.send_message(cid, "💵 To‘langan summani yozing (so‘m):")
        bot.register_next_step_handler(msg, got_amount)
    elif d[0] in ("a", "t") and u == ADMIN_ID:
        ok = d[1] == "ok"
        done = finish(int(d[2]), "done" if ok else "cancel") if d[0] == "a" else topup_decide(int(d[2]), ok)
        try:
            bot.edit_message_reply_markup(cid, c.message.message_id, reply_markup=None)
        except Exception:
            pass
        bot.send_message(cid, ("✔️ Qaror qabul qilindi: %s" % ("tasdiqlandi" if ok else "rad etildi/bekor qilindi")) if done else "Bu so‘rov allaqachon ko‘rib chiqilgan.")


# ============ ADMIN BUYRUQLARI ============
def adm(m):
    return m.from_user.id == ADMIN_ID


@bot.message_handler(commands=["admin"])
def admin(m):
    if not adm(m):
        return
    n = q("SELECT COUNT(*) c, COALESCE(SUM(bal),0) s FROM users", one=True)
    w = q("SELECT COUNT(*) c FROM orders WHERE status='wait'", one=True)["c"]
    t = q("SELECT COUNT(*) c FROM topups WHERE status='wait'", one=True)["c"]
    bot.send_message(m.chat.id, "🛠 <b>Admin</b>\nFoydalanuvchilar: %d\nUmumiy balans: %s\nKutilayotgan buyurtma: %d\nKutilayotgan to‘ldirish: %d\n\n"
                     "Kurs: 1$ = %s so‘m, ustama: %s%%\nProvayder: %s\n\n"
                     "/kurs 12600 — dollar kursi\n/ustama 15 — foyda foizi\n/yangila — provayder narxlarini yangilash\n/katalog — provayderdagi o‘yinlar\n"
                     "/kod ID KOD — o‘yinga provayder kodini qo‘lda yozish\n/pb — provayderdagi balans\n/add ID SUMMA — mijoz balansi\n/say MATN — hammaga xabar"
                     % (n["c"], fm(n["s"]), w, t, get_s("rate", "12500"), get_s("markup", "15"), "ulangan" if FAZER_KEY else "ulanmagan (qo‘lda rejim)"))


@bot.message_handler(commands=["kurs", "ustama"])
def setnum(m):
    if not adm(m):
        return
    try:
        v = float(m.text.split()[1].replace(",", "."))
        assert v > 0 if m.text.startswith("/kurs") else v >= 0
    except Exception:
        return bot.send_message(m.chat.id, "Namuna: /kurs 12600  yoki  /ustama 15")
    set_s("rate" if m.text.startswith("/kurs") else "markup", v)
    bot.send_message(m.chat.id, "✅ Saqlandi. Narxlarni yangilash uchun: /yangila")


@bot.message_handler(commands=["yangila"])
def yangila(m):
    if not adm(m):
        return
    bot.send_message(m.chat.id, "⏳ Provayder narxlari olinmoqda…")
    try:
        bot.send_message(m.chat.id, sync_catalog() or "Hech narsa yangilanmadi.")
    except Exception as e:
        bot.send_message(m.chat.id, "❌ Xato: %s" % esc(str(e)[:300]))


@bot.message_handler(commands=["katalog"])
def katalog(m):
    if not adm(m):
        return
    if not FAZER_KEY:
        return bot.send_message(m.chat.id, "Avval faylga FAZER_KEY ni yozing.")
    try:
        cl = cats()
    except Exception as e:
        return bot.send_message(m.chat.id, "❌ Katalog olinmadi: %s" % esc(str(e)[:300]))
    out = ["Provayderda jami %d ta o‘yin/kategoriya." % len(cl)]
    for gid in MATCH:
        hit = [c for c in cl if all(w in (c[0] + " " + c[1]).lower().replace("_", " ") for w in MATCH[gid][:1])]
        out.append("<b>%s</b> (tanlangan: %s)\n%s" % (esc(G[gid][1]), esc(str(get_s("code_" + gid) or cat_code(gid, cl))), "\n".join("• <code>%s</code> %s" % (esc(c[0]), esc(c[1])) for c in hit[:6]) or "— topilmadi"))
    bot.send_message(m.chat.id, "\n\n".join(out)[:4000])


@bot.message_handler(commands=["kod"])
def kod(m):
    if not adm(m):
        return
    p = m.text.split()
    if len(p) != 3 or p[1] not in MATCH:
        return bot.send_message(m.chat.id, "Namuna: /kod pubg KATEGORIYA_KODI\nO‘yin idlari: " + ", ".join(MATCH))
    set_s("code_" + p[1], p[2])
    bot.send_message(m.chat.id, "✅ Saqlandi. Endi /yangila ni bosing.")


@bot.message_handler(commands=["pb"])
def pb(m):
    if not adm(m):
        return
    try:
        bot.send_message(m.chat.id, "💼 Provayder balansi: <code>%s</code>" % esc(str(fc().account.balance())[:300]))
    except Exception as e:
        bot.send_message(m.chat.id, "❌ %s" % esc(str(e)[:300]))


@bot.message_handler(commands=["add"])
def add(m):
    if not adm(m):
        return
    try:
        _, uid, s = m.text.split()
        uid, s = int(uid), int(s)
    except Exception:
        return bot.send_message(m.chat.id, "Namuna: /add 123456789 50000")
    if x("UPDATE users SET bal=MAX(0,bal+?) WHERE id=?", (s, uid)).rowcount == 0:
        return bot.send_message(m.chat.id, "Bunday foydalanuvchi topilmadi.")
    bot.send_message(m.chat.id, "✅ Yangi balans: %s" % fm(q("SELECT bal FROM users WHERE id=?", (uid,), True)["bal"]))
    try:
        bot.send_message(uid, "💰 Balansingiz o‘zgardi: %s%s" % ("+" if s > 0 else "−", fm(abs(s))))
    except Exception:
        pass


@bot.message_handler(commands=["say"])
def say(m):
    if not adm(m):
        return
    t = m.text[4:].strip()
    if not t:
        return bot.send_message(m.chat.id, "Namuna: /say Yangi aksiya boshlandi!")
    n = 0
    for r in q("SELECT id FROM users"):
        try:
            bot.send_message(r["id"], t)
            n += 1
            time.sleep(0.05)
        except Exception:
            pass
    bot.send_message(m.chat.id, "Yuborildi: %d ta" % n)


if __name__ == "__main__":
    if BOT_TOKEN.startswith("BOT_TOKEN") or not ADMIN_ID:
        print("Avval faylning tepasidagi BOT_TOKEN va ADMIN_ID ni to‘ldiring!")
    else:
        if FAZER_KEY:
            try:
                print(sync_catalog())
            except Exception as e:
                print("Katalog yangilanmadi:", e)
        print("Bot ishga tushdi...")
        bot.infinity_polling(skip_pending=True)
