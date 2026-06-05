#!/usr/bin/env python3
from flask import Flask, request, jsonify, send_file
import csv, json, os, threading, time, schedule, base64, re, hashlib, secrets
from datetime import datetime, date, timedelta
from rubpy import Client

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
bot_running = False
send_log = []
stats = {"sent":0,"no_rubika":0,"blacklisted":0,"failed":0,"manual_sent":0}
login_session = {}
file_lock = threading.Lock()

def p(f): return os.path.join(BASE_DIR, f)

def load_json(f, d):
    try:
        with open(p(f),"r",encoding="utf-8") as fp: return json.load(fp)
    except: return d

def normalize_phone(phone):
    phone = re.sub(r"[^0-9]", "", str(phone or ""))
    if phone.startswith("98") and len(phone) > 10:
        phone = "0" + phone[2:]
    elif phone.startswith("9") and len(phone) == 10:
        phone = "0" + phone
    return phone

def ensure_data_files():
    defaults = {
        "panel_config.json": {"daily_limit": 100, "delay_seconds": 10, "send_hour": 10, "send_minute": 0},
        "messages.json": [{"id": 1, "title": "پیام پیش‌فرض", "text": "@keliptaj_e_m"}],
        "history.json": [],
        "licenses.json": {},
        "active_license.json": {},
        "rubika_contacts.json": [],
        "progress.json": {"index": 0, "total_sent": 0, "finished": False},
        "banner.json": {"banner": None},
    }
    for fname, default in defaults.items():
        if not os.path.exists(p(fname)):
            save_json(fname, default)
    if not os.path.exists(p("contacts.csv")):
        with open(p("contacts.csv"), "w", encoding="utf-8", newline="") as fp:
            csv.writer(fp).writerow(["phone", "name"])
    if not os.path.exists(p("blacklist.txt")):
        open(p("blacklist.txt"), "w", encoding="utf-8").close()


def save_json(f, data):
    with open(p(f),"w",encoding="utf-8") as fp: json.dump(data, fp, ensure_ascii=False, indent=2)

ensure_data_files()

def load_contacts():
    contacts = []
    try:
        with open(p("contacts.csv"),"r",encoding="utf-8") as fp:
            for row in csv.DictReader(fp):
                phone = normalize_phone(row.get("phone", ""))
                name = (row.get("name", "") or "").strip()
                if phone:
                    contacts.append({"phone": phone, "name": name, "last_online": 0})
    except: pass
    return contacts

def load_blacklist():
    try:
        with open(p("blacklist.txt"),"r",encoding="utf-8") as fp:
            return set(l.strip() for l in fp if l.strip())
    except: return set()

def load_config():
    return load_json("panel_config.json", {"daily_limit":100,"delay_seconds":10,"send_hour":10,"send_minute":0})

def load_history(): return load_json("history.json", [])

def save_history(e):
    h = load_history(); h.insert(0, e); h = h[:30]; save_json("history.json", h)

def load_messages():
    return load_json("messages.json", [{"id":1,"title":"پیام پیش‌فرض","text":"@keliptaj_e_m"}])

def log_add(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    entry = f"[{ts}] {msg}"
    send_log.insert(0, entry)
    if len(send_log) > 200: send_log.pop()
    print(entry)

# ===== لایسنس =====
def load_licenses(): return load_json("licenses.json", {})
def save_licenses(l): save_json("licenses.json", l)

def check_license(code, phone=""):
    licenses = load_licenses()
    if code not in licenses:
        return False, "کد لایسنس معتبر نیست"
    lic = licenses[code]
    if lic.get("expires"):
        exp = datetime.strptime(lic["expires"], "%Y-%m-%d").date()
        if date.today() > exp:
            return False, "لایسنس منقضی شده"
    if phone and lic.get("phone") and lic["phone"] != phone:
        return False, "این لایسنس برای شماره دیگه‌ایه"
    if phone and not lic.get("phone"):
        licenses[code]["phone"] = phone
        save_licenses(licenses)
    return True, "معتبر"

@app.route("/api/check_license", methods=["POST"])
def api_check_license():
    data = request.json
    code = data.get("code","").strip().upper()
    if not code: return jsonify({"ok":False,"msg":"کد لایسنس رو وارد کن"})
    ok, msg = check_license(code)
    if ok:
        save_json("active_license.json", {"code":code})
        return jsonify({"ok":True})
    return jsonify({"ok":False,"msg":msg})

@app.route("/api/check_active_license")
def api_check_active_license():
    lic = load_json("active_license.json", {})
    if not lic: return jsonify({"active":False})
    ok, msg = check_license(lic.get("code",""))
    return jsonify({"active":ok,"msg":msg})

@app.route("/api/gen_license", methods=["POST"])
def api_gen_license():
    if request.remote_addr not in ["127.0.0.1","::1"]:
        return jsonify({"ok":False,"msg":"دسترسی ندارید"})
    data = request.json
    days = data.get("days", 30)
    code = "RBT-" + secrets.token_hex(4).upper()
    expires = (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")
    licenses = load_licenses()
    licenses[code] = {"expires":expires,"phone":"","created":date.today().strftime("%Y-%m-%d")}
    save_licenses(licenses)
    return jsonify({"ok":True,"code":code,"expires":expires})

@app.route("/api/list_licenses")
def api_list_licenses():
    if request.remote_addr not in ["127.0.0.1","::1"]:
        return jsonify({"ok":False,"msg":"دسترسی ندارید"})
    return jsonify(load_licenses())

# ===== لاگین روبیکا =====
@app.route("/api/check_login")
def api_check_login():
    if not os.path.exists(p("rubika_session.rp")):
        return jsonify({"logged_in":False})
    try:
        with Client("rubika_session") as ac:
            info = ac.get_me()
            ph = str(info.phone) if hasattr(info,"phone") else ""
            if ph.startswith("98") and len(ph)>10: ph="0"+ph[2:]
            return jsonify({"logged_in":True,"phone":ph})
    except Exception as e:
        err = str(e).lower()
        if "invalid" in err or "phone" in err or "input" in err:
            try: os.remove(p("rubika_session.rp"))
            except: pass
        return jsonify({"logged_in":False})

@app.route("/api/send_code", methods=["POST"])
def api_send_code():
    global login_session
    phone = request.json.get("phone","").strip()
    if not phone: return jsonify({"ok":False,"msg":"شماره وارد کن"})
    try:
        client = Client("rubika_session", phone_number=phone)
        client.send_code(phone_number=phone)
        login_session = {"client":client,"phone":phone}
        return jsonify({"ok":True})
    except Exception as e:
        return jsonify({"ok":False,"msg":str(e)})

@app.route("/api/verify_code", methods=["POST"])
def api_verify_code():
    global login_session
    code = request.json.get("code","").strip()
    client = login_session.get("client")
    phone = login_session.get("phone","")
    if not client: return jsonify({"ok":False,"msg":"اول شماره بزن"})
    try:
        client.sign_in(phone_number=phone, phone_code=code)
        return jsonify({"ok":True,"phone":phone,"need_two_pass":False})
    except Exception as e:
        msg = str(e).lower()
        if "two" in msg or "password" in msg or "pass" in msg:
            return jsonify({"ok":True,"need_two_pass":True})
        return jsonify({"ok":False,"msg":str(e)})

@app.route("/api/verify_two_pass", methods=["POST"])
def api_verify_two_pass():
    global login_session
    pw = request.json.get("password","")
    client = login_session.get("client")
    phone = login_session.get("phone","")
    if not client: return jsonify({"ok":False,"msg":"اول شماره بزن"})
    try:
        client.sign_in(phone_number=phone, phone_code="", pass_key=pw)
        return jsonify({"ok":True,"phone":phone})
    except Exception as e:
        return jsonify({"ok":False,"msg":str(e)})

@app.route("/api/logout_all", methods=["POST"])
def api_logout_all():
    global login_session
    try: save_json("active_license.json", {})
    except: pass
    login_session = {}
    for fname in ["rubika_session.rp", "rubika_session.json"]:
        try:
            fp = p(fname)
            if os.path.exists(fp): os.remove(fp)
        except: pass
    return jsonify({"ok":True})

# ===== مخاطبین =====
def get_all_rubika_contacts(ac):
    contacts = []
    try:
        sid = None
        while True:
            r = ac.get_contacts(start_id=sid) if sid else ac.get_contacts()
            d = r.original_update
            for u in d.get("users",[]):
                ph = normalize_phone(u.get("phone", ""))
                if not ph:
                    continue
                fn = (u.get("first_name", "") or "").strip()
                ln = (u.get("last_name", "") or "").strip()
                name = f"{fn} {ln}".strip() or ph
                guid = u.get("user_guid", "")
                lo = u.get("last_online", 0)
                if ph and guid:
                    contacts.append({"phone": ph, "name": name, "guid": guid, "last_online": lo})
            if d.get("has_continue"): sid = d.get("next_start_id")
            else: break
    except Exception as e: log_add(f"❌ خطا: {e}")
    return contacts

@app.route("/api/sync_contacts", methods=["POST"])
def api_sync_contacts():
    def do_sync():
        try:
            log_add("🔄 دریافت مخاطبین از روبیکا...")
            with Client("rubika_session") as ac:
                contacts = get_all_rubika_contacts(ac)
                save_json("rubika_contacts.json", contacts)
                with open(p("contacts.csv"),"w",encoding="utf-8",newline="") as f:
                    w = csv.writer(f); w.writerow(["phone","name"])
                    for c in contacts: w.writerow([c["phone"],c["name"]])
                save_json("progress.json",{"index":0,"total_sent":0,"finished":False})
                log_add(f"✅ {len(contacts)} مخاطب دریافت شد")
        except Exception as e: log_add(f"❌ خطا در sync: {e}")
    t = threading.Thread(target=do_sync); t.daemon=True; t.start()
    return jsonify({"ok":True,"msg":"دریافت مخاطبین شروع شد..."})

@app.route("/api/contacts_all")
def api_contacts_all():
    rubika = load_json("rubika_contacts.json", [])
    if rubika: return jsonify(rubika)
    return jsonify(load_contacts())

@app.route("/api/clear_uploaded_contacts", methods=["POST"])
def api_clear_uploaded_contacts():
    rubika = load_json("rubika_contacts.json", [])
    if not rubika: return jsonify({"ok":False,"msg":"ابتدا مخاطبین روبیکا را sync کن"})
    with open(p("contacts.csv"),"w",encoding="utf-8",newline="") as f:
        w = csv.writer(f); w.writerow(["phone","name"])
        for c in rubika: w.writerow([c["phone"],c["name"]])
    save_json("progress.json",{"index":0,"total_sent":0,"finished":False})
    return jsonify({"ok":True,"count":len(rubika)})

@app.route("/api/contacts", methods=["GET","POST"])
def api_contacts():
    if request.method == "POST":
        if "file" not in request.files: return jsonify({"ok":False,"msg":"فایل نیست"})
        file = request.files["file"]; content = file.read().decode("utf-8"); contacts = []
        if file.filename.lower().endswith(".vcf"):
            for card in content.split("BEGIN:VCARD"):
                nm = re.search(r'FN:(.+)',card); tm = re.search(r'TEL[^:]*:(.+)',card)
                if nm and tm:
                    name = nm.group(1).strip().replace("\r","")
                    phone = normalize_phone(tm.group(1).strip())
                    if phone and name: contacts.append({"phone":phone,"name":name,"last_online":0})
        else:
            for line in content.split("\n")[1:]:
                if not line.strip():
                    continue
                parts = line.strip().split(",")
                if len(parts)>=2:
                    phone = normalize_phone(parts[0].strip())
                    name = parts[1].strip()
                    if phone and name: contacts.append({"phone":phone,"name":name,"last_online":0})
        with open(p("contacts.csv"),"w",encoding="utf-8",newline="") as f:
            w = csv.writer(f); w.writerow(["phone","name"])
            for c in contacts: w.writerow([c["phone"],c["name"]])
        save_json("progress.json",{"index":0,"total_sent":0,"finished":False})
        return jsonify({"ok":True,"count":len(contacts)})
    return jsonify(load_contacts()[:20])

# ===== ارسال =====
def do_send(phones_to_send=None, is_manual=False):
    global bot_running, stats
    if bot_running and not is_manual: log_add("⚠️ ربات در حال اجراست"); return
    if not is_manual:
        bot_running = True
        stats = {"sent":0,"no_rubika":0,"blacklisted":0,"failed":0,"manual_sent":stats.get("manual_sent",0)}
    config = load_config()
    dl = config.get("daily_limit",100)
    delay = config.get("delay_seconds",10)
    total_today = stats.get("sent",0) + stats.get("manual_sent",0)
    log_add("🚀 شروع ارسال" + (" دستی" if is_manual else " خودکار"))
    try:
        msgs = load_messages()
        aid = load_json("active_message.json",{"id":1}).get("id",1)
        message = next((m["text"] for m in msgs if m["id"]==aid), "@keliptaj_e_m")
        bd = load_json("banner.json",{"banner":None}); bb = bd.get("banner"); bp = None
        if bb:
            try:
                img = base64.b64decode(bb.split(",")[1]); bp = p("temp_banner.jpg")
                with open(bp,"wb") as f: f.write(img)
            except: bp = None
        contacts = load_contacts()
        blacklist = load_blacklist()
        progress = load_json("progress.json",{"index":0,"total_sent":0,"finished":False})
        if not is_manual and progress.get("finished"):
            log_add("🎉 همه مخاطبین قبلاً پیام گرفتن!"); bot_running = False; return
        with Client("rubika_session") as ac:
            log_add("📥 دریافت مخاطبین روبیکا...")
            all_rubika = get_all_rubika_contacts(ac)
            ptg = {c["phone"]:c["guid"] for c in all_rubika if c.get("guid")}
            log_add(f"✅ {len(ptg)} نفر روبیکا دارن")
            targets = contacts if not is_manual else [c for c in contacts if c.get("phone","").strip() in phones_to_send]
            start_i = 0 if is_manual else progress["index"]
            sent = 0
            src = targets if is_manual else contacts[start_i:]
            for i, contact in enumerate(src, start=start_i if not is_manual else 0):
                if not bot_running and not is_manual: log_add("⏹️ متوقف شد"); break
                if total_today + sent >= dl: log_add(f"⏸️ به سقف {dl} رسیدیم"); break
                ph = contact.get("phone","").strip()
                nm = contact.get("name","")
                if not is_manual:
                    if ph in blacklist:
                        log_add(f"⛔ بلک‌لیست: {nm}"); stats["blacklisted"]+=1
                        progress["index"]=i+1; save_json("progress.json",progress); continue
                    if ph not in ptg:
                        stats["no_rubika"]+=1; progress["index"]=i+1
                        save_json("progress.json",progress); continue
                if ph not in ptg: log_add(f"⚠️ روبیکا ندارد: {nm}"); continue
                try:
                    guid = ptg[ph]
                    if bp: ac.send_photo(guid, bp, caption=message)
                    else: ac.send_message(guid, message)
                    log_add(f"✅ ارسال شد: {nm}"); sent+=1
                    if is_manual: stats["manual_sent"]=stats.get("manual_sent",0)+1
                    else:
                        stats["sent"]+=1; progress["index"]=i+1
                        progress["total_sent"]=progress.get("total_sent",0)+1
                        save_json("progress.json",progress)
                    time.sleep(delay)
                except Exception as e:
                    log_add(f"❌ ارسال نشد: {nm} — {str(e)[:60]}")
                    stats["failed"]+=1
                    if not is_manual: progress["index"]=i+1; save_json("progress.json",progress)
                    time.sleep(3)
            if not is_manual and progress["index"] >= len(contacts):
                progress["finished"] = True; save_json("progress.json",progress)
                log_add("🎉 ارسال به همه تموم شد!")
                try: ac.send_message("me",f"🎉 تموم شد!\n✅ {sent} پیام ارسال شد")
                except: pass
        save_history({"date":datetime.now().strftime("%Y/%m/%d"),"time":datetime.now().strftime("%H:%M"),
                      "sent":sent,"no_rubika":stats["no_rubika"],"blacklisted":stats["blacklisted"],
                      "failed":stats["failed"],"index":progress.get("index",0) if not is_manual else 0,
                      "total":len(contacts)})
        log_add(f"✅ {sent} پیام ارسال شد")
    except Exception as e: log_add(f"❌ خطای کلی: {e}")
    if not is_manual: bot_running = False

@app.route("/api/status")
def api_status():
    config = load_config()
    progress = load_json("progress.json",{"index":0,"total_sent":0,"finished":False})
    contacts = load_contacts()
    return jsonify({"running":bot_running,"index":progress.get("index",0),"total":len(contacts),
                    "total_sent":progress.get("total_sent",0),"finished":progress.get("finished",False),
                    "stats":stats,"config":config})

@app.route("/api/start", methods=["POST"])
def api_start():
    if bot_running: return jsonify({"ok":False,"msg":"ربات در حال اجراست"})
    t = threading.Thread(target=do_send); t.daemon=True; t.start()
    return jsonify({"ok":True,"msg":"ربات شروع کرد"})

@app.route("/api/stop", methods=["POST"])
def api_stop():
    global bot_running; bot_running = False
    return jsonify({"ok":True,"msg":"متوقف شد"})

@app.route("/api/reset", methods=["POST"])
def api_reset():
    save_json("progress.json",{"index":0,"total_sent":0,"finished":False})
    return jsonify({"ok":True})

@app.route("/api/log")
def api_log(): return jsonify({"log":send_log[:100]})

@app.route("/api/config", methods=["GET","POST"])
def api_config():
    if request.method == "POST":
        data = request.json; save_json("panel_config.json",data)
        schedule.clear()
        h,m = data.get("send_hour",10), data.get("send_minute",0)
        schedule.every().day.at(f"{h:02d}:{m:02d}").do(lambda:threading.Thread(target=do_send,daemon=True).start())
        return jsonify({"ok":True})
    return jsonify(load_config())

@app.route("/api/messages", methods=["GET","POST"])
def api_messages():
    if request.method == "POST": save_json("messages.json",request.json); return jsonify({"ok":True})
    return jsonify(load_messages())

@app.route("/api/active_message", methods=["GET","POST"])
def api_active_message():
    if request.method == "POST": save_json("active_message.json",request.json); return jsonify({"ok":True})
    return jsonify(load_json("active_message.json",{"id":1}))

@app.route("/api/banner", methods=["GET","POST"])
def api_banner():
    if request.method == "POST": save_json("banner.json",request.json); return jsonify({"ok":True})
    return jsonify(load_json("banner.json",{"banner":None}))

@app.route("/api/history")
def api_history(): return jsonify(load_history())

@app.route("/api/blacklist", methods=["GET","POST"])
def api_blacklist():
    if request.method == "POST":
        phones = request.json.get("phones",[])
        with open(p("blacklist.txt"),"w",encoding="utf-8") as f: f.write("\n".join(phones))
        return jsonify({"ok":True})
    return jsonify(list(load_blacklist()))

@app.route("/api/send_manual", methods=["POST"])
def api_send_manual():
    phones = set(request.json.get("phones",[]))
    if not phones: return jsonify({"ok":False,"msg":"مخاطبی انتخاب نشده"})
    config = load_config(); dl = config.get("daily_limit",100)
    remaining = dl - stats.get("sent",0) - stats.get("manual_sent",0)
    if remaining <= 0: return jsonify({"ok":False,"msg":"به سقف روزانه رسیدی"})
    phones = set(list(phones)[:remaining])
    t = threading.Thread(target=do_send, kwargs={"phones_to_send":phones,"is_manual":True})
    t.daemon=True; t.start()
    return jsonify({"ok":True,"msg":f"ارسال به {len(phones)} نفر شروع شد"})

@app.route("/")
def index(): return send_file(p("panel.html"))

@app.route("/manifest.json")
def manifest(): return send_file(p("manifest.json"),mimetype="application/manifest+json")

@app.route("/sw.js")
def sw(): return send_file(p("sw.js"),mimetype="application/javascript")

@app.route("/icon-192.png")
def icon192(): return send_file(p("icon-192.png"),mimetype="image/png")

@app.route("/icon-512.png")
def icon512(): return send_file(p("icon-512.png"),mimetype="image/png")

def scheduler_loop():
    config = load_config()
    h,m = config.get("send_hour",10), config.get("send_minute",0)
    schedule.every().day.at(f"{h:02d}:{m:02d}").do(lambda:threading.Thread(target=do_send,daemon=True).start())
    while True: schedule.run_pending(); time.sleep(30)

if __name__ == "__main__":
    print("🤖 ربات روبیکا"); print("📱 http://localhost:5000")
    t = threading.Thread(target=scheduler_loop); t.daemon=True; t.start()
    app.run(host="0.0.0.0", port=5000, debug=False)
