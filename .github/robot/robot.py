"""Robot del panel HOS Tracker.

Corre cada hora en GitHub Actions. Lee la base de datos de Firebase con una
cuenta de servicio y:
  * manda el resumen diario por correo a la hora elegida en el panel,
  * crea alertas (errores que suben, consultas sin responder, baja de uso),
  * revisa los pagos de Stripe y activa o quita el plan Pro.

Lo que configura el dueño desde el panel vive en ops/notify. El estado del
robot (qué ya avisó, hasta dónde revisó Stripe) vive en ops/robotState.

Claves (secretos del repositorio):
  FIREBASE_SERVICE_ACCOUNT  JSON de la cuenta de servicio (obligatoria)
  MAIL_USER / MAIL_PASS     cuenta de Gmail y contraseña de aplicación (para correos)
  STRIPE_SECRET_KEY         clave de Stripe, solo lectura (para pagos)
"""
import json, os, smtplib, sys, time, traceback, urllib.parse, urllib.request
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

DB = "https://truck-precision-default-rtdb.firebaseio.com"
TZ = ZoneInfo("America/New_York")
HOUR, DAY = 3600_000, 86400_000
NOW = int(time.time() * 1000)

def token():
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    info = json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT"])
    cred = service_account.Credentials.from_service_account_info(info, scopes=[
        "https://www.googleapis.com/auth/firebase.database", "https://www.googleapis.com/auth/userinfo.email"])
    cred.refresh(Request())
    return cred.token

TOKEN = None
def db(method, path, body=None, **params):
    params["access_token"] = TOKEN
    q = urllib.parse.urlencode({k: (json.dumps(v) if k in ("orderBy", "startAt", "endAt", "equalTo") else v) for k, v in params.items()})
    req = urllib.request.Request(f"{DB}/{path}.json?{q}", method=method,
                                 data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or "null")

def get(path, **p): return db("GET", path, **p)
def since(path, field, start, end=None):
    p = {"orderBy": field, "startAt": start}
    if end is not None: p["endAt"] = end
    return get(path, **p) or {}

def stripe(path, **params):
    key = os.environ.get("STRIPE_SECRET_KEY", "")
    url = "https://api.stripe.com/v1/" + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())

def send_mail(to, subject, html):
    user, pw = os.environ.get("MAIL_USER", ""), os.environ.get("MAIL_PASS", "")
    if not (user and pw and to): return False
    msg = MIMEText(html, "html", "utf-8")
    msg["Subject"], msg["From"], msg["To"] = subject, f"HOS Tracker <{user}>", to
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
        s.login(user, pw.replace(" ", ""))
        s.sendmail(user, [x.strip() for x in to.split(",") if x.strip()], msg.as_string())
    return True

def esc(t): return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def fmt(n): return f"{n:,}"

def mail_box(title, rows, foot=""):
    trs = "".join(f'<tr><td style="padding:8px 0;color:#475569">{esc(k)}</td><td style="padding:8px 0;text-align:right;font-weight:700">{esc(v)}</td></tr>' for k, v in rows)
    return (f'<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden">'
            f'<div style="background:#0f172a;color:#fff;padding:16px 20px;font-size:16px;font-weight:700">HOS Tracker · {esc(title)}</div>'
            f'<div style="padding:8px 20px 16px"><table style="width:100%;border-collapse:collapse;font-size:14px">{trs}</table>'
            f'<p style="font-size:13px;color:#64748b">{foot}</p>'
            f'<a href="https://lloammes81.github.io/HOS-TRACKER/admin/" style="display:inline-block;background:#2563eb;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-size:14px">Abrir el panel</a></div></div>')

def main():
    global TOKEN
    TOKEN = token()
    notify = get("ops/notify") or {}
    state = get("ops/robotState") or {}
    to = notify.get("to", "")
    new_alerts = []

    def alert(kind, text, enabled=True):
        if enabled: new_alerts.append({"ts": NOW, "kind": kind, "text": text[:300]})

    local = datetime.now(TZ)
    today = local.strftime("%Y-%m-%d")

    # ── Alertas: errores que suben ──
    errs_24 = since("errors", "ts", NOW - 25 * HOUR)
    last_h = [e for e in errs_24.values() if isinstance(e, dict) and e.get("ts", 0) >= NOW - HOUR]
    base = max(1, (len(errs_24) - len(last_h)) / 24)
    if notify.get("errors", True) and len(last_h) >= int(notify.get("errorsMin", 10)) and len(last_h) >= 3 * base \
            and NOW - state.get("lastErrAlert", 0) > 3 * HOUR:
        top = {}
        for e in last_h: top[str(e.get("msg", "?"))[:80]] = top.get(str(e.get("msg", "?"))[:80], 0) + 1
        msg = max(top, key=top.get)
        alert("errores", f"{len(last_h)} errores en la última hora (lo normal son {round(base)}). El más repetido: «{msg}»")
        state["lastErrAlert"] = NOW

    # ── Alertas: consultas sin responder ──
    sup = get("support") or {}
    limit = float(notify.get("supportHours", 4)) * HOUR
    alerted = state.get("supAlerted", {}) or {}
    for tid, t in sup.items():
        if not isinstance(t, dict) or t.get("status") == "closed" or t.get("lastFrom") == "admin":
            alerted.pop(tid, None); continue
        wait = NOW - (t.get("updatedAt") or t.get("ts") or NOW)
        if wait > limit and not alerted.get(tid):
            alert("soporte", f"{t.get('name','Un usuario')} lleva {int(wait/HOUR)} horas esperando respuesta: «{str(t.get('subject') or t.get('message',''))[:80]}»", notify.get("support", True))
            alerted[tid] = 1
    state["supAlerted"] = alerted

    # ── Alertas: baja de uso (usuarios activos en la última hora vs. ayer a esta hora) ──
    active_h = len(since("users", "lastSeen", NOW - HOUR))
    hourly = state.get("hourly", {}) or {}
    key = local.strftime("%Y-%m-%d-%H")
    hourly[key] = active_h
    yday = (local - timedelta(days=1)).strftime("%Y-%m-%d-%H")
    prev = hourly.get(yday)
    if notify.get("drop", True) and prev and prev >= 20 and active_h < prev / 2 and state.get("lastDropDay") != today:
        alert("uso", f"En la última hora usaron la app {active_h} personas; ayer a esta hora fueron {prev}.")
        state["lastDropDay"] = today
    state["hourly"] = {k: v for k, v in sorted(hourly.items())[-60:]}

    # ── Pagos de Stripe ──
    pays_today = []
    if os.environ.get("STRIPE_SECRET_KEY"):
        start = int(state.get("stripeSince", (NOW - 2 * DAY) // 1000))
        newest = start
        params = {"limit": 100, "created[gte]": start}
        while True:
            page = stripe("checkout/sessions", **params)
            for cs in page.get("data", []):
                newest = max(newest, cs.get("created", 0))
                dev = cs.get("client_reference_id")
                if cs.get("status") != "complete" or cs.get("payment_status") not in ("paid", "no_payment_required") or not dev: continue
                if state.get("sessions", {}).get(cs["id"]): continue
                user = get(f"users/{dev}")
                if not user: continue
                plan = {"tier": "pro", "since": NOW, "source": "stripe", "session": cs["id"], "customer": cs.get("customer") or ""}
                if cs.get("subscription"):
                    sub = stripe(f"subscriptions/{cs['subscription']}")
                    end = sub.get("current_period_end") or (sub.get("items", {}).get("data") or [{}])[0].get("current_period_end")
                    plan["subscription"] = cs["subscription"]
                    if end: plan["until"] = int(end) * 1000 + DAY  # un día de gracia
                db("PUT", f"users/{dev}/plan", plan)
                amount = (cs.get("amount_total") or 0) / 100
                alert("pago", f"{user.get('name','Usuario')} ({user.get('regCode','')}) se hizo Pro · ${amount:.2f}", notify.get("payments", True))
                db("POST", "activity", {"ts": NOW, "src": "app", "action": "pro_pago", "who": str(user.get("name", ""))[:60],
                                         "code": str(user.get("regCode", ""))[:16], "device": dev[:64], "detail": f"Pagó ${amount:.2f} en Stripe"})
                state.setdefault("sessions", {})[cs["id"]] = 1
                pays_today.append(amount)
            if not page.get("has_more"): break
            params["starting_after"] = page["data"][-1]["id"]
        state["stripeSince"] = max(start, newest - 3600)  # se solapa una hora por si acaso
        state["sessions"] = dict(list((state.get("sessions") or {}).items())[-500:])

        # Una vez al día: renovar o quitar Pro según el estado de cada suscripción
        if state.get("subsCheckedDay") != today:
            pros = get("users", orderBy="plan/tier", equalTo="pro") or {}
            for dev, u in pros.items():
                p = (u or {}).get("plan") or {}
                if p.get("source") != "stripe" or not p.get("subscription"): continue
                sub = stripe(f"subscriptions/{p['subscription']}")
                if sub.get("status") in ("active", "trialing", "past_due"):
                    end = sub.get("current_period_end") or (sub.get("items", {}).get("data") or [{}])[0].get("current_period_end")
                    if end: db("PATCH", f"users/{dev}/plan", {"until": int(end) * 1000 + DAY})
                else:
                    db("PATCH", f"users/{dev}/plan", {"tier": "free", "endedAt": NOW})
                    alert("cancelacion", f"{u.get('name','Usuario')} ({u.get('regCode','')}) dejó de ser Pro (suscripción {sub.get('status')})", notify.get("payments", True))
                    db("POST", "activity", {"ts": NOW, "src": "app", "action": "pro_fin", "who": str(u.get("name", ""))[:60],
                                             "code": str(u.get("regCode", ""))[:16], "device": dev[:64], "detail": f"Suscripción {sub.get('status')}"})
            state["subsCheckedDay"] = today

    # ── Resumen diario ──
    if notify.get("daily", True) and local.hour == int(notify.get("hour", 7)) and state.get("lastDaily") != today:
        y0 = int(datetime(local.year, local.month, local.day, tzinfo=TZ).timestamp() * 1000) - DAY
        y1 = y0 + DAY - 1
        total = len(get("users", shallow="true") or {})
        new_u = len(since("users", "createdAt", y0, y1))
        act7 = len(since("users", "lastSeen", NOW - 7 * DAY))
        tk_new = sum(1 for t in sup.values() if isinstance(t, dict) and y0 <= (t.get("ts") or 0) <= y1)
        tk_open = sum(1 for t in sup.values() if isinstance(t, dict) and t.get("status") != "closed" and t.get("lastFrom") != "admin")
        err_y = len(since("errors", "ts", y0, y1))
        pros = get("users", orderBy="plan/tier", equalTo="pro") or {}
        pro_n = sum(1 for u in pros.values() if not (u.get("plan") or {}).get("until") or u["plan"]["until"] > NOW)
        pays = [a for a in (get("ops/alerts", orderBy="ts", startAt=y0, endAt=y1) or {}).values() if a.get("kind") == "pago"]
        ydate = datetime.fromtimestamp(y0 / 1000, TZ).strftime("%d/%m/%Y")
        rows = [("Usuarios registrados", fmt(total)), ("Nuevos ayer", fmt(new_u)), ("Activos últimos 7 días", fmt(act7)),
                ("Consultas nuevas ayer", fmt(tk_new)), ("Consultas sin responder", fmt(tk_open)), ("Errores ayer", fmt(err_y)),
                ("Usuarios Pro", fmt(pro_n)), ("Pagos nuevos ayer", fmt(len(pays)))]
        text = f"Ayer: {new_u} nuevos, {act7} activos en 7 días, {tk_new} consultas, {err_y} errores, {len(pays)} pagos"
        mailed = False
        try: mailed = send_mail(to, f"Resumen de HOS Tracker · {ydate}", mail_box(f"Resumen del {ydate}", rows))
        except Exception as e: print("correo falló:", e)
        db("POST", "ops/alerts", {"ts": NOW, "kind": "resumen", "text": text, "mailed": mailed})
        state["lastDaily"] = today

    # ── Guardar y mandar alertas ──
    LBL = {"errores": "Errores que suben", "soporte": "Consulta sin responder", "uso": "Baja de uso", "pago": "Nuevo pago", "cancelacion": "Cancelación de Pro"}
    for a in new_alerts:
        try: a["mailed"] = send_mail(to, f"Alerta HOS Tracker · {LBL.get(a['kind'], a['kind'])}", mail_box(LBL.get(a["kind"], a["kind"]), [], esc(a["text"])))
        except Exception as e: print("correo falló:", e); a["mailed"] = False
        db("POST", "ops/alerts", a)

    db("PUT", "ops/robotState", state)
    db("PUT", "ops/robot", {"lastRun": NOW, "ok": True, "mail": bool(os.environ.get("MAIL_PASS")), "stripe": bool(os.environ.get("STRIPE_SECRET_KEY")), "alerts": len(new_alerts)})
    print(f"Listo: {len(new_alerts)} alertas, {len(pays_today)} pagos")

if __name__ == "__main__":
    if not os.environ.get("FIREBASE_SERVICE_ACCOUNT"):
        print("Falta el secreto FIREBASE_SERVICE_ACCOUNT: el robot no puede leer la base de datos todavía."); sys.exit(0)
    try:
        main()
    except Exception as e:
        traceback.print_exc()
        try: db("PUT", "ops/robot", {"lastRun": NOW, "ok": False, "error": str(e)[:200]})
        except Exception: pass
        sys.exit(1)
