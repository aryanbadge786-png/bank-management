"""Bank Management System - Streamlit UI (new design)

Run:  pip install streamlit pandas
      streamlit run bank_app.py

Uses the same data.json as the console program and keeps a ledger.json
with every deposit and withdrawal. No config file needed: the dark theme
is applied by the app itself.
"""
import csv
import html
import io
import json
import random
import re
import string
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DB, LEDGER = Path("data.json"), Path("ledger.json")
CUR, MAX_DEPOSIT = "₹", 10000
GOLD, GREEN, RED = "#d4af37", "#34d399", "#f87171"
BAD_LOGIN = "Account number or PIN is incorrect."
esc = html.escape

st.set_page_config(page_title="Bank Management System", page_icon="🏛️", layout="wide")
st.markdown(
    """
<style>
.stApp{background:#0a1210;color:#e8efe9}
.stApp :is(p,label,li,h1,h2,h3,h4,span,small,div[data-testid="stMarkdownContainer"]){color:inherit}
header[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.block-container{padding-top:2rem;max-width:1180px}
input,textarea{color:#e8efe9!important;-webkit-text-fill-color:#e8efe9}
::placeholder{color:#6d857b!important;-webkit-text-fill-color:#6d857b!important}
[data-baseweb="input"],[data-baseweb="base-input"],[data-testid="stNumberInputContainer"]{background:#0c1613!important;border-color:#23382f!important}
[data-testid^="stNumberInputStep"]{background:#14231f!important;color:#e8efe9!important}
[data-testid="stForm"]{background:#101c19;border:1px solid #1d2e29;border-radius:16px;padding:1.3rem}
button[kind="primary"],button[kind="primaryFormSubmit"]{background:#d4af37;border:0;font-weight:600}
button[kind="primary"] p,button[kind="primaryFormSubmit"] p{color:#1a1405!important}
button[kind="secondary"],button[kind="secondaryFormSubmit"]{background:#14231f;border:1px solid #2a3f37}
button[data-baseweb="tab"] p{color:#8fa39a!important}
button[data-baseweb="tab"][aria-selected="true"] p{color:#d4af37!important}
[data-baseweb="tab-highlight"]{background:#d4af37!important}
[data-baseweb="tab-border"]{background:#1d2e29!important}
.hero{background:linear-gradient(135deg,#143027,#0a1210 70%);border:1px solid #23382f;border-radius:20px;padding:2rem 2.2rem;margin-bottom:1.2rem}
.hero h1{margin:0;font-size:2.2rem;letter-spacing:-.02em;color:#fff!important}
.hero p{margin:.4rem 0 0;color:#a9bbb2!important;max-width:560px}
.chips{display:flex;gap:.7rem;flex-wrap:wrap;margin-top:1.1rem}
.chip{border:1px solid #2a4a3e;border-radius:999px;padding:.35rem .9rem;font-size:.88rem;color:#e6c776}
.bal{background:linear-gradient(135deg,#142b24,#0d1a16);border:1px solid #2a4a3e;border-left:6px solid #d4af37;border-radius:18px;padding:1.5rem 1.8rem;margin:.6rem 0 1rem}
.bal small,.kpi small{display:block;color:#8fa39a}
.bal .amt{font-size:2.6rem;font-weight:700;color:#fff;letter-spacing:-.02em}
.bal .no{font-family:ui-monospace,Menlo,Consolas,monospace;color:#e6c776;letter-spacing:.06em;word-break:break-all}
.bal .row{display:flex;gap:2.2rem;flex-wrap:wrap;margin-top:1rem}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1rem;margin:.4rem 0 1rem}
.kpi{background:#101c19;border:1px solid #1d2e29;border-radius:14px;padding:1rem 1.2rem}
.kpi b{font-size:1.5rem;color:#fff}
.note{background:color-mix(in srgb,var(--c) 14%,#0a1210);border:1px solid color-mix(in srgb,var(--c) 45%,transparent);border-radius:12px;padding:.7rem 1rem;margin:.6rem 0}
.scroll{overflow-x:auto}
.tbl{width:100%;border-collapse:collapse;font-size:.92rem}
.tbl th{text-align:left;color:#8fa39a;font-weight:500;padding:.55rem .7rem;border-bottom:1px solid #1d2e29}
.tbl td{padding:.65rem .7rem;border-bottom:1px solid #15241f}
.tbl .r{text-align:right}.in{color:#34d399}.out{color:#f87171}
</style>
""",
    unsafe_allow_html=True,
)


# ---------- data ----------
def read_json(path):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def write_json(path, data):
    path.write_text(json.dumps(data))


def log(acc, kind, amount=0):
    items = read_json(LEDGER)
    items.append({"acc": acc["accountNo."], "kind": kind, "amount": amount,
                  "balance": acc["balance"], "time": datetime.now().isoformat(timespec="seconds")})
    write_json(LEDGER, items[-500:])


def new_account_no(existing):
    while True:
        chars = random.choices(string.digits, k=3) + random.choices(string.ascii_letters, k=2) + random.choices("!@#$%^&*()", k=2)
        random.shuffle(chars)
        number = "".join(chars)
        if number not in existing:
            return number


def find(data, number, pin):
    pin = pin.strip()
    if not pin.isdigit():
        return None
    return next((a for a in data if a["accountNo."] == number.strip() and a["pin"] == int(pin)), None)


# ---------- helpers ----------
money = lambda x: f"{CUR}{x:,}"
fmt = lambda t: datetime.fromisoformat(t).strftime("%d %b %Y, %I:%M %p")
valid_email = lambda e: re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e.strip()) is not None
LABEL = {"open": "Account opened", "deposit": "Deposit", "withdraw": "Withdrawal"}


def notice(kind, msg):
    color = {"ok": GREEN, "err": RED, "info": GOLD}[kind]
    st.markdown(f'<div class="note" style="--c:{color}">{esc(msg)}</div>', unsafe_allow_html=True)


def flash(kind, msg):
    st.session_state["flash"] = (kind, msg)


def show_flash():
    f = st.session_state.pop("flash", None)
    if f:
        notice(*f)


def kpis(items):
    st.markdown(
        '<div class="kpis">' + "".join(f'<div class="kpi"><small>{l}</small><b>{v}</b></div>' for l, v in items) + "</div>",
        unsafe_allow_html=True,
    )


def table(head, rows, right=()):
    cls = lambda i: ' class="r"' if i in right else ""
    th = "".join(f"<th{cls(i)}>{h}</th>" for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(f"<td{cls(i)}>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows)
    st.markdown(f'<div class="scroll"><table class="tbl"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>', unsafe_allow_html=True)


def tx_rows(entries):
    rows = []
    for e in entries:
        sign, cls = {"deposit": ("+", "in"), "withdraw": ("−", "out")}.get(e["kind"], ("", ""))
        amt = f'<span class="{cls}">{sign}{money(e["amount"])}</span>' if e["amount"] else "–"
        rows.append([fmt(e["time"]), LABEL.get(e["kind"], e["kind"]), amt, money(e["balance"])])
    return rows


# ---------- bank overview ----------
def overview(data):
    if not data:
        notice("info", "No accounts yet. Open the first one from the “Open account” tab.")
        return
    total = sum(a["balance"] for a in data)
    kpis([("Accounts", len(data)), ("Total deposits", money(total)),
          ("Average balance", money(round(total / len(data)))), ("Highest balance", money(max(a["balance"] for a in data)))])
    ranked = sorted(data, key=lambda a: a["balance"], reverse=True)
    seen, labels = {}, []
    for a in ranked[:8]:
        first = (a["name"].split() or ["?"])[0]
        seen[first] = seen.get(first, 0) + 1
        labels.append(first if seen[first] == 1 else f"{first} {seen[first]}")
    df = pd.DataFrame({"Name": labels, "Balance": [a["balance"] for a in ranked[:8]]})
    chart = (
        alt.Chart(df).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color=GOLD)
        .encode(x=alt.X("Name:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Balance:Q", title=None), tooltip=["Name", "Balance"])
        .properties(height=260)
        .configure(background="transparent")
        .configure_axis(labelColor="#8fa39a", gridColor="#1d2e29", domain=False, tickColor="#1d2e29")
        .configure_view(strokeWidth=0)
    )
    st.altair_chart(chart, theme=None)
    q = st.text_input("Search accounts", placeholder="Search by name", label_visibility="collapsed")
    rows = [[esc(str(a["name"])), f'<code>{esc(a["accountNo."][:2])}•••••</code>', a["age"], money(a["balance"])]
            for a in ranked if q.lower() in str(a["name"]).lower()]
    table(["Name", "Account", "Age", "Balance"], rows or [["No account matches your search.", "", "", ""]], right=(3,))


# ---------- signed-out view ----------
def landing(data):
    total = sum(a["balance"] for a in data)
    st.markdown(
        '<div class="hero"><h1>Bank management system</h1>'
        "<p>Open an account, move money and keep an eye on every balance, all in one place.</p>"
        f'<div class="chips"><span class="chip">{len(data)} accounts</span><span class="chip">{money(total)} on deposit</span></div></div>',
        unsafe_allow_html=True,
    )
    show_flash()
    t_in, t_new, t_bank = st.tabs(["Sign in", "Open account", "Bank overview"])
    with t_in:
        _, mid, _ = st.columns([1, 2, 1])
        with mid, st.form("signin"):
            number = st.text_input("Account number")
            pin = st.text_input("PIN", type="password", max_chars=4)
            go = st.form_submit_button("Sign in", type="primary")
        if go:
            acc = find(data, number, pin)
            if acc:
                st.session_state["acct"] = acc["accountNo."]
                st.rerun()
            with mid:
                notice("err", BAD_LOGIN)
    with t_new:
        _, mid, _ = st.columns([1, 2, 1])
        with mid, st.form("signup"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Full name")
            age = c2.number_input("Age", min_value=1, max_value=120, value=18, step=1)
            contact = c1.text_input("Contact number (10 digits)", max_chars=10)
            email = c2.text_input("Email")
            pin = c1.text_input("Choose a 4-digit PIN", type="password", max_chars=4)
            go = st.form_submit_button("Open account", type="primary")
        if go:
            errors = [m for bad, m in [
                (not name.strip(), "Enter the account holder’s name."),
                (age < 18, "The account holder must be 18 or older."),
                (not (contact.isdigit() and len(contact) == 10), "Contact number must be 10 digits."),
                (not valid_email(email), "Enter a valid email address."),
                (not (pin.isdigit() and len(pin) == 4), "PIN must be exactly 4 digits."),
            ] if bad]
            with mid:
                for m in errors:
                    notice("err", m)
            if not errors:
                acc = {"name": name.strip(), "age": int(age), "contact": int(contact), "email": email.strip(),
                       "pin": int(pin), "accountNo.": new_account_no({a["accountNo."] for a in data}), "balance": 0}
                data.append(acc)
                write_json(DB, data)
                log(acc, "open")
                st.session_state["acct"] = acc["accountNo."]
                flash("ok", f"Account opened. Your account number is {acc['accountNo.']}. Keep it safe: you need it to sign in.")
                st.rerun()
    with t_bank:
        overview(data)


# ---------- signed-in view ----------
def portal(data, acc):
    mine = [e for e in read_json(LEDGER) if e.get("acc") == acc["accountNo."]]
    c1, c2 = st.columns([6, 1])
    c1.markdown(f"## Welcome back, {esc((str(acc['name']).split() or ['there'])[0])}")
    if c2.button("Sign out"):
        st.session_state.pop("acct", None)
        st.rerun()
    show_flash()
    st.markdown(
        f'<div class="bal"><small>Available balance</small><div class="amt">{money(acc["balance"])}</div>'
        f'<div class="row"><div><small>Account number</small><span class="no">{esc(acc["accountNo."])}</span></div>'
        f'<div><small>Account holder</small>{esc(acc["name"])}</div></div></div>',
        unsafe_allow_html=True,
    )
    kpis([("Total deposited", money(sum(e["amount"] for e in mine if e["kind"] == "deposit"))),
          ("Total withdrawn", money(sum(e["amount"] for e in mine if e["kind"] == "withdraw"))),
          ("Transactions", sum(1 for e in mine if e["kind"] != "open"))])

    t_home, t_stmt, t_prof, t_close = st.tabs(["Move money", "Statement", "Profile", "Close account"])
    with t_home:
        left, right = st.columns(2)
        with left, st.form("dep"):
            st.markdown("**Deposit**")
            amount = st.number_input(f"Amount ({CUR}), up to {money(MAX_DEPOSIT)}", min_value=0, max_value=MAX_DEPOSIT, value=0, step=100, key="dep_amt")
            go = st.form_submit_button("Deposit", type="primary")
        if go:
            if amount <= 0:
                with left:
                    notice("err", "Enter an amount greater than zero.")
            else:
                acc["balance"] += int(amount)
                write_json(DB, data)
                log(acc, "deposit", int(amount))
                flash("ok", f"{money(int(amount))} deposited.")
                st.rerun()
        with right, st.form("wd"):
            st.markdown("**Withdraw**")
            amount = st.number_input(f"Amount ({CUR})", min_value=0, value=0, step=100, key="wd_amt")
            go = st.form_submit_button("Withdraw", type="primary")
        if go:
            if amount <= 0:
                with right:
                    notice("err", "Enter an amount greater than zero.")
            elif amount > acc["balance"]:
                with right:
                    notice("err", f"Insufficient funds. Available balance is {money(acc['balance'])}.")
            else:
                acc["balance"] -= int(amount)
                write_json(DB, data)
                log(acc, "withdraw", int(amount))
                flash("ok", f"{money(int(amount))} withdrawn.")
                st.rerun()
        st.markdown("**Recent activity**")
        if mine:
            table(["Date", "Type", "Amount", "Balance"], tx_rows(mine[::-1][:5]), right=(2, 3))
        else:
            notice("info", "No activity yet.")

    with t_stmt:
        if mine:
            table(["Date", "Type", "Amount", "Balance"], tx_rows(mine[::-1]), right=(2, 3))
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["Date", "Type", "Amount", "Balance"])
            for e in mine:
                w.writerow([fmt(e["time"]), LABEL.get(e["kind"], e["kind"]), e["amount"], e["balance"]])
            st.download_button("Download statement (CSV)", buf.getvalue(), file_name="statement.csv", mime="text/csv")
        else:
            notice("info", "Your statement will list every deposit and withdrawal.")

    with t_prof:
        with st.form("profile"):
            st.caption("Leave a field blank to keep it as it is. Account number and balance can’t be changed.")
            c1, c2 = st.columns(2)
            name = c1.text_input("Name", placeholder=str(acc["name"]))
            age = c2.text_input("Age", placeholder=str(acc["age"]))
            email = c1.text_input("Email", placeholder=str(acc["email"]))
            contact = c2.text_input("Contact (10 digits)", placeholder=str(acc["contact"]), max_chars=10)
            new_pin = c1.text_input("New PIN", type="password", max_chars=4)
            go = st.form_submit_button("Save changes", type="primary")
        if go:
            changes, errors = {}, []
            if name.strip():
                changes["name"] = name.strip()
            if age.strip():
                changes["age"] = int(age) if age.strip().isdigit() and int(age) >= 18 else errors.append("Age must be a number, 18 or above.")
            if email.strip():
                changes["email"] = email.strip() if valid_email(email) else errors.append("Enter a valid email address.")
            if contact.strip():
                changes["contact"] = int(contact) if contact.strip().isdigit() and len(contact.strip()) == 10 else errors.append("Contact number must be 10 digits.")
            if new_pin.strip():
                changes["pin"] = int(new_pin) if new_pin.strip().isdigit() and len(new_pin.strip()) == 4 else errors.append("PIN must be exactly 4 digits.")
            for m in errors:
                notice("err", m)
            if not errors and not changes:
                notice("info", "Nothing to update.")
            elif not errors:
                acc.update(changes)
                write_json(DB, data)
                flash("ok", "Profile updated.")
                st.rerun()

    with t_close:
        with st.form("close"):
            st.caption("Closing an account permanently removes it and its balance.")
            pin = st.text_input("Confirm with your PIN", type="password", max_chars=4)
            sure = st.checkbox("I understand this can’t be undone")
            go = st.form_submit_button("Close account")
        if go:
            if not find(data, acc["accountNo."], pin):
                notice("err", "PIN is incorrect.")
            elif not sure:
                notice("err", "Tick the box to confirm.")
            else:
                data.remove(acc)
                write_json(DB, data)
                st.session_state.pop("acct", None)
                flash("ok", "Account closed.")
                st.rerun()


# ---------- app ----------
data = read_json(DB)
current = next((a for a in data if a["accountNo."] == st.session_state.get("acct")), None)
portal(data, current) if current else landing(data)
