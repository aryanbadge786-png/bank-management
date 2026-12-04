"""
Meridian Bank - Streamlit front end for the bank management system.

Run it with:   streamlit run app.py

Accounts are stored in data.json next to this file. Records keep the same keys
as the original command-line version ("accountNo.", "pin", "balance" ...), so
existing accounts keep working. A "transactions" list is added per account.
"""

import html
import json
import random
import re
import string
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
BANK_NAME = "Meridian Bank"
CURRENCY = "₹"
DATA_FILE = Path(__file__).with_name("data.json")
MAX_DEPOSIT = 10_000          # per deposit, same limit as the original code
MIN_AGE = 18
CONTACT_LENGTH = 10           # digits in a mobile number
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"

GUEST_PAGES = ["Home", "Open an account", "Sign in"]
MEMBER_PAGES = ["Overview", "Deposit", "Withdraw", "Profile", "Close account"]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def money(value):
    return f"{CURRENCY}{value:,}"


def esc(value):
    """Escape text before putting it inside HTML."""
    return html.escape(str(value))


def parse_pin(text):
    """Return the PIN as an int if it is 4 digits and doesn't start with 0."""
    text = text.strip()
    return int(text) if re.fullmatch(r"[1-9][0-9]{3}", text) else None


def valid_contact(text):
    return re.fullmatch(rf"[0-9]{{{CONTACT_LENGTH}}}", text.strip()) is not None


def valid_email(text):
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", text.strip()) is not None


def profile_errors(name, age, contact, email, pin, pin2, pin_required, current=None):
    """Validate the sign-up / profile form. Returns a list of messages."""
    errors = []
    if not name.strip():
        errors.append("Enter your full name.")
    if age < MIN_AGE:
        errors.append(f"You must be at least {MIN_AGE} years old.")
    if (current is None or contact.strip() != str(current["contact"])) and not valid_contact(contact):
        errors.append(f"Mobile number must be {CONTACT_LENGTH} digits.")
    if (current is None or email.strip() != current["email"]) and not valid_email(email):
        errors.append("Enter a valid email address.")
    if pin_required or pin or pin2:
        if parse_pin(pin) is None:
            errors.append("PIN must be 4 digits and cannot start with 0.")
        elif pin.strip() != pin2.strip():
            errors.append("The two PINs don't match.")
    return errors


# ---------------------------------------------------------------------------
# Data layer (same logic as the original Bank class, minus input()/print())
# ---------------------------------------------------------------------------
class Bank:
    @staticmethod
    def load():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    @staticmethod
    def save(data):
        tmp = DATA_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(DATA_FILE)

    @staticmethod
    def find(data, account_no):
        for acct in data:
            if acct["accountNo."] == account_no:
                return acct
        return None

    @classmethod
    def login(cls, account_no, pin_text):
        acct = cls.find(cls.load(), account_no.strip())
        pin = parse_pin(pin_text)
        if acct is not None and pin is not None and acct["pin"] == pin:
            return acct
        return None

    @staticmethod
    def _new_account_no(data):
        taken = {a["accountNo."] for a in data}
        while True:
            chars = (
                random.choices(string.digits, k=3)
                + random.choices(string.ascii_letters, k=2)
                + random.choices("!@#$%^&*()", k=2)
            )
            random.shuffle(chars)
            number = "".join(chars)
            if number not in taken:
                return number

    @staticmethod
    def _log(acct, kind, amount):
        acct.setdefault("transactions", []).append(
            {
                "type": kind,
                "amount": amount,
                "balance": acct["balance"],
                "time": datetime.now().strftime(TIME_FORMAT),
            }
        )

    @classmethod
    def create(cls, name, age, contact, email, pin):
        data = cls.load()
        acct = {
            "name": name.strip(),
            "age": age,
            "contact": int(contact),
            "email": email.strip(),
            "pin": pin,
            "accountNo.": cls._new_account_no(data),
            "balance": 0,
            "transactions": [],
        }
        data.append(acct)
        cls.save(data)
        return acct

    @classmethod
    def deposit(cls, account_no, amount):
        if not 1 <= amount <= MAX_DEPOSIT:
            return False, f"Enter an amount between {money(1)} and {money(MAX_DEPOSIT)}."
        data = cls.load()
        acct = cls.find(data, account_no)
        if acct is None:
            return False, "Account not found."
        acct["balance"] += amount
        cls._log(acct, "Deposit", amount)
        cls.save(data)
        return True, f"{money(amount)} deposited. New balance: {money(acct['balance'])}."

    @classmethod
    def withdraw(cls, account_no, amount):
        if amount < 1:
            return False, f"Enter an amount of at least {money(1)}."
        data = cls.load()
        acct = cls.find(data, account_no)
        if acct is None:
            return False, "Account not found."
        if amount > acct["balance"]:
            return False, f"Insufficient funds. Your available balance is {money(acct['balance'])}."
        acct["balance"] -= amount
        cls._log(acct, "Withdrawal", amount)
        cls.save(data)
        return True, f"{money(amount)} withdrawn. New balance: {money(acct['balance'])}."

    @classmethod
    def update(cls, account_no, name, age, contact, email, new_pin=None):
        data = cls.load()
        acct = cls.find(data, account_no)
        if acct is None:
            return False, "Account not found."
        acct.update(name=name.strip(), age=age, contact=int(contact), email=email.strip())
        if new_pin is not None:
            acct["pin"] = new_pin
        cls.save(data)
        return True, "Your details have been updated."

    @classmethod
    def delete(cls, account_no, pin):
        data = cls.load()
        acct = cls.find(data, account_no)
        if acct is None or pin is None or acct["pin"] != pin:
            return False, "Incorrect PIN."
        data.remove(acct)
        cls.save(data)
        return True, "Your account has been closed."


# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Serif:wght@500;600&family=IBM+Plex+Mono:wght@500&display=swap');

:root {
  --ink: #12263A; --paper: #F3F5F8; --surface: #FFFFFF; --teal: #0F6B63;
  --brass: #B58A3C; --brick: #A83A2F; --line: #DCE1E8; --muted: #5B6B7C;
}

.stApp { background: var(--paper); color: var(--ink); }
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp li, .stApp td, .stApp th { font-family: 'IBM Plex Sans', system-ui, sans-serif; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; max-width: 1100px; }

/* Page headings */
.page-title { font-family: 'IBM Plex Serif', Georgia, serif; font-size: 2rem; font-weight: 600;
  color: var(--ink); line-height: 1.2; margin: 0 0 .3rem; }
.page-sub { color: var(--muted); margin-bottom: 1.5rem; }
.section-title { font-family: 'IBM Plex Serif', Georgia, serif; font-size: 1.25rem; font-weight: 600;
  color: var(--ink); margin: 2rem 0 .8rem; }

/* Sidebar */
[data-testid="stSidebar"] { background: var(--ink); border-right: 0; }
[data-testid="stSidebar"] * { color: #E6ECF2; }
[data-testid="stSidebar"] .brand-name { font-family: 'IBM Plex Serif', Georgia, serif;
  font-size: 1.4rem; font-weight: 600; color: #FFFFFF; }
[data-testid="stSidebar"] .brand-sub { color: #9FB0C2; font-size: .85rem; margin-bottom: 1.4rem; }
[data-testid="stSidebar"] .who { border-top: 1px solid rgba(255,255,255,.15);
  border-bottom: 1px solid rgba(255,255,255,.15); padding: .8rem 0; margin-bottom: 1rem; }
[data-testid="stSidebar"] .who-label { color: #9FB0C2; font-size: .8rem; }
[data-testid="stSidebar"] .who-name { font-weight: 600; }
[data-testid="stSidebar"] [role="radiogroup"] { gap: .25rem; }
[data-testid="stSidebar"] [role="radiogroup"] label { padding: .55rem .8rem; border-radius: 8px;
  width: 100%; margin: 0; cursor: pointer; }
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child { display: none; }
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(255,255,255,.08); }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
  background: rgba(181,138,60,.22); box-shadow: inset 3px 0 0 var(--brass); }
[data-testid="stSidebar"] [role="radiogroup"] label:focus-within { outline: 2px solid var(--brass); }
[data-testid="stSidebar"] .stButton > button { background: transparent; color: #FFFFFF;
  border: 1px solid rgba(255,255,255,.35); }
[data-testid="stSidebar"] .stButton > button:hover { background: rgba(255,255,255,.1); }

/* Buttons and inputs */
.stButton > button, [data-testid="stFormSubmitButton"] > button { border-radius: 10px;
  font-weight: 600; padding: .55rem 1.2rem; width: 100%; border: 1px solid var(--line); }
[data-testid^="stBaseButton-primary"], button[kind="primary"], button[kind="primaryFormSubmit"] {
  background: var(--teal); border-color: var(--teal); color: #FFFFFF; }
[data-testid^="stBaseButton-primary"]:hover, button[kind="primary"]:hover,
button[kind="primaryFormSubmit"]:hover { background: #0B544E; border-color: #0B544E; color: #FFFFFF; }
.stTextInput input, .stNumberInput input { border-radius: 8px; }
[data-testid="stForm"] { background: var(--surface); border: 1px solid var(--line);
  border-radius: 14px; padding: 1.4rem 1.5rem; }
[data-testid="stMetric"] { background: var(--surface); border: 1px solid var(--line);
  border-radius: 12px; padding: 1rem 1.1rem; }
[data-testid="stMetricValue"] { font-family: 'IBM Plex Serif', Georgia, serif; }

/* Account card */
.acct-card { background: var(--ink); color: #F3F5F8; border-radius: 18px;
  border-top: 4px solid var(--brass); padding: 1.5rem 1.7rem; max-width: 480px; }
.acct-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1.6rem; }
.acct-bank { font-family: 'IBM Plex Serif', Georgia, serif; font-size: 1.05rem; font-weight: 600; }
.acct-chip { width: 38px; height: 28px; border-radius: 6px; background: var(--brass); }
.acct-label { font-size: .8rem; color: #9FB0C2; }
.acct-balance { font-family: 'IBM Plex Serif', Georgia, serif; font-size: 2.5rem; font-weight: 600;
  margin: .1rem 0 1.5rem; font-variant-numeric: tabular-nums; }
.acct-bottom { display: flex; justify-content: space-between; gap: 1.2rem; flex-wrap: wrap; }
.acct-value { font-weight: 500; }
.acct-number { font-family: 'IBM Plex Mono', monospace; letter-spacing: .08em; }

/* Notes */
.note { background: #FBF5E9; border-left: 4px solid var(--brass); border-radius: 8px;
  padding: .9rem 1.1rem; color: var(--ink); }
.note.danger { background: #FBECEA; border-left-color: var(--brick); margin-bottom: 1rem; }
.note ul { margin: .5rem 0 0 1.1rem; padding: 0; }

/* Transactions */
.txn-wrap { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; overflow-x: auto; }
.txn-wrap table.txn { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
.txn-wrap table.txn th { text-align: left; font-weight: 600; color: var(--muted); font-size: .85rem;
  padding: .8rem 1rem; border: 0; border-bottom: 1px solid var(--line); background: transparent; }
.txn-wrap table.txn td { padding: .75rem 1rem; border: 0; border-bottom: 1px solid #EEF1F5; }
.txn-wrap table.txn tr:last-child td { border-bottom: 0; }
.txn-wrap table.txn .num { text-align: right; }
.txn-wrap .credit { color: var(--teal); font-weight: 600; }
.txn-wrap .debit { color: var(--brick); font-weight: 600; }
</style>"""


def html_block(markup):
    """Render HTML. Lines are joined so Markdown never mistakes indentation for code."""
    st.markdown("".join(line.strip() for line in markup.splitlines()), unsafe_allow_html=True)


def header(title, subtitle=""):
    html_block(f'<div class="page-title">{esc(title)}</div><div class="page-sub">{esc(subtitle)}</div>')


def account_card(acct):
    html_block(
        f"""
        <div class="acct-card">
          <div class="acct-top">
            <span class="acct-bank">{esc(BANK_NAME)}</span><span class="acct-chip"></span>
          </div>
          <div class="acct-label">Available balance</div>
          <div class="acct-balance">{esc(money(acct['balance']))}</div>
          <div class="acct-bottom">
            <div><div class="acct-label">Account holder</div><div class="acct-value">{esc(acct['name'])}</div></div>
            <div><div class="acct-label">Account number</div><div class="acct-number">{esc(acct['accountNo.'])}</div></div>
          </div>
        </div>
        """
    )


def transactions_table(txns):
    rows = []
    for t in reversed(txns):
        credit = t["type"] == "Deposit"
        when = datetime.strptime(t["time"], TIME_FORMAT).strftime("%d %b %Y, %I:%M %p")
        sign = "+" if credit else "−"
        css = "credit" if credit else "debit"
        rows.append(
            f"<tr><td>{esc(when)}</td><td>{esc(t['type'])}</td>"
            f"<td class='num {css}'>{sign}{esc(money(t['amount']))}</td>"
            f"<td class='num'>{esc(money(t['balance']))}</td></tr>"
        )
    html_block(
        '<div class="txn-wrap"><table class="txn"><thead><tr><th>Date</th><th>Type</th>'
        '<th class="num">Amount</th><th class="num">Balance</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table></div>"
    )


# ---------------------------------------------------------------------------
# Session state and navigation
# ---------------------------------------------------------------------------
def go(page):
    st.session_state.page = page


def nav_changed():
    st.session_state.page = st.session_state.nav_radio


def sign_out():
    st.session_state.account_no = None
    st.session_state.page = "Home"


def set_amount(key, value):
    st.session_state[key] = value


def flash(kind, message):
    st.session_state.flash = (kind, message)


def show_flash():
    item = st.session_state.get("flash")
    if item:
        st.session_state.flash = None
        kind, message = item
        getattr(st, kind)(message)


def current_account():
    account_no = st.session_state.get("account_no")
    if not account_no:
        return None
    acct = Bank.find(Bank.load(), account_no)
    if acct is None:
        st.session_state.account_no = None
    return acct


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def page_home(account):
    data = Bank.load()
    total = sum(a.get("balance", 0) for a in data)
    average = total // len(data) if data else 0

    header(f"Welcome to {BANK_NAME}", "Open an account, move money and keep your details up to date in one place.")
    c1, c2, c3 = st.columns(3)
    c1.metric("Accounts open", f"{len(data):,}")
    c2.metric("Total deposits", money(total))
    c3.metric("Average balance", money(average))

    st.write("")
    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown(f"**New to {BANK_NAME}?**")
            st.write(f"Open an account in about a minute. You need to be {MIN_AGE} or older.")
            st.button("Open an account", type="primary", on_click=go, args=("Open an account",), key="home_open")
    with right:
        with st.container(border=True):
            st.markdown("**Already have an account?**")
            st.write("Sign in with your account number and PIN to see your balance and activity.")
            st.button("Sign in", on_click=go, args=("Sign in",), key="home_sign_in")


def page_open(account):
    created = st.session_state.get("created")
    if created:
        st.session_state.created = None
        header("Your account is open", "Keep your account number safe. You need it, with your PIN, to sign in.")
        account_card(created)
        st.write("")
        st.button("Continue to sign in", type="primary", on_click=go, args=("Sign in",), key="after_signup")
        return

    header("Open an account", "It takes about a minute.")
    form_col, info_col = st.columns([1.5, 1])
    with form_col:
        with st.form("open_account"):
            name = st.text_input("Full name")
            c1, c2 = st.columns(2)
            age = c1.number_input("Age", min_value=0, max_value=120, value=MIN_AGE, step=1)
            contact = c2.text_input("Mobile number", max_chars=CONTACT_LENGTH)
            email = st.text_input("Email address")
            c3, c4 = st.columns(2)
            pin = c3.text_input("PIN (4 digits)", type="password", max_chars=4)
            pin2 = c4.text_input("Confirm PIN", type="password", max_chars=4)
            submitted = st.form_submit_button("Open account", type="primary")
        if submitted:
            errors = profile_errors(name, age, contact, email, pin, pin2, pin_required=True)
            if errors:
                for message in errors:
                    st.error(message)
            else:
                st.session_state.created = Bank.create(name, age, contact, email, parse_pin(pin))
                st.rerun()
    with info_col:
        html_block(
            f"""
            <div class="note"><b>Before you start</b>
              <ul>
                <li>You must be {MIN_AGE} or older.</li>
                <li>Use a {CONTACT_LENGTH}-digit mobile number.</li>
                <li>Choose a 4-digit PIN that doesn't start with 0.</li>
                <li>We'll generate your account number. Write it down.</li>
              </ul>
            </div>
            """
        )


def page_sign_in(account):
    header("Sign in", "Use your account number and PIN.")
    form_col, info_col = st.columns([1.5, 1])
    with form_col:
        with st.form("sign_in"):
            account_no = st.text_input("Account number")
            pin = st.text_input("PIN", type="password", max_chars=4)
            submitted = st.form_submit_button("Sign in", type="primary")
        if submitted:
            acct = Bank.login(account_no, pin)
            if acct is None:
                st.error("Account number or PIN is incorrect.")
            else:
                st.session_state.account_no = acct["accountNo."]
                st.session_state.page = "Overview"
                first = acct["name"].split()[0] if acct["name"].split() else acct["name"]
                flash("success", f"Welcome back, {first}.")
                st.rerun()
    with info_col:
        html_block(
            """
            <div class="note">Account numbers mix letters, digits and symbols, and they are
            case-sensitive. Copy yours exactly as it was shown when you opened the account.</div>
            """
        )
        st.write("")
        st.button("Open an account", on_click=go, args=("Open an account",), key="signin_open")


def page_overview(account):
    parts = account["name"].split()
    header(f"Hello, {parts[0] if parts else account['name']}", "Here's where your account stands today.")

    txns = account.get("transactions", [])
    deposited = sum(t["amount"] for t in txns if t["type"] == "Deposit")
    withdrawn = sum(t["amount"] for t in txns if t["type"] == "Withdrawal")

    left, right = st.columns([1.3, 1])
    with left:
        account_card(account)
    with right:
        st.metric("Total deposited", money(deposited))
        st.metric("Total withdrawn", money(withdrawn))

    st.write("")
    a, b, _spacer = st.columns([1, 1, 2])
    a.button("Deposit money", type="primary", on_click=go, args=("Deposit",), key="ov_deposit")
    b.button("Withdraw money", on_click=go, args=("Withdraw",), key="ov_withdraw")

    html_block('<div class="section-title">Recent activity</div>')
    if txns:
        transactions_table(txns[-10:])
        if len(txns) >= 2:
            html_block('<div class="section-title">Balance over time</div>')
            df = pd.DataFrame(
                {"Balance": [t["balance"] for t in txns]},
                index=pd.to_datetime([t["time"] for t in txns]),
            )
            st.line_chart(df, color="#0F6B63")
    else:
        html_block('<div class="note">No transactions yet. Make a deposit and it will show up here.</div>')


def money_page(account, kind):
    is_deposit = kind == "Deposit"
    key = "deposit_amount" if is_deposit else "withdraw_amount"
    st.session_state.setdefault(key, 1000 if is_deposit else 500)

    if is_deposit:
        header("Deposit money", f"You can deposit up to {money(MAX_DEPOSIT)} at a time.")
    else:
        header("Withdraw money", f"Available balance: {money(account['balance'])}.")

    left, right = st.columns([1.2, 1])
    with left:
        with st.container(border=True):
            st.caption("Quick amounts")
            presets = (500, 1000, 5000)
            for col, value in zip(st.columns(len(presets)), presets):
                col.button(money(value), key=f"{key}_{value}", on_click=set_amount, args=(key, value))
            amount = st.number_input(
                "Amount",
                min_value=1,
                max_value=MAX_DEPOSIT if is_deposit else None,
                step=100,
                key=key,
            )
            if st.button(f"{kind} money", type="primary", key=f"{key}_go"):
                action = Bank.deposit if is_deposit else Bank.withdraw
                ok, message = action(account["accountNo."], int(amount))
                if ok:
                    flash("success", message)
                    st.rerun()
                else:
                    st.error(message)
    with right:
        account_card(account)


def page_deposit(account):
    money_page(account, "Deposit")


def page_withdraw(account):
    money_page(account, "Withdraw")


def page_profile(account):
    header("Profile", "Update your contact details or change your PIN.")
    form_col, info_col = st.columns([1.5, 1])
    with form_col:
        with st.form("profile_form"):
            name = st.text_input("Full name", value=account["name"])
            c1, c2 = st.columns(2)
            age = c1.number_input(
                "Age", min_value=MIN_AGE, max_value=120, value=max(int(account["age"]), MIN_AGE), step=1
            )
            contact = c2.text_input("Mobile number", value=str(account["contact"]))
            email = st.text_input("Email address", value=account["email"])
            c3, c4 = st.columns(2)
            new_pin = c3.text_input("New PIN (leave blank to keep)", type="password", max_chars=4)
            new_pin2 = c4.text_input("Confirm new PIN", type="password", max_chars=4)
            saved = st.form_submit_button("Save changes", type="primary")
        if saved:
            errors = profile_errors(
                name, age, contact, email, new_pin, new_pin2, pin_required=False, current=account
            )
            if errors:
                for message in errors:
                    st.error(message)
            else:
                pin_value = parse_pin(new_pin) if new_pin else None
                ok, message = Bank.update(account["accountNo."], name, age, contact, email, pin_value)
                flash("success" if ok else "error", message)
                st.rerun()
    with info_col:
        st.text_input("Account number", value=account["accountNo."], disabled=True)
        st.text_input("Balance", value=money(account["balance"]), disabled=True)
        st.caption("Your account number and balance can't be changed here.")


def page_close(account):
    header("Close account", "This permanently deletes your account and its history.")
    html_block(
        f"""
        <div class="note danger">Closing your account can't be undone. Your balance is
        <b>{esc(money(account['balance']))}</b>. Withdraw it first if you want to keep it.</div>
        """
    )
    form_col, _spacer = st.columns([1.5, 1])
    with form_col:
        with st.form("close_form"):
            pin = st.text_input("Confirm your PIN", type="password", max_chars=4)
            sure = st.checkbox("I understand this can't be undone")
            submitted = st.form_submit_button("Close my account permanently", type="primary")
        if submitted:
            if not sure:
                st.error("Tick the box to confirm.")
            else:
                ok, message = Bank.delete(account["accountNo."], parse_pin(pin))
                if ok:
                    st.session_state.account_no = None
                    st.session_state.page = "Home"
                    flash("success", message)
                    st.rerun()
                else:
                    st.error(message)


PAGES = {
    "Home": page_home,
    "Open an account": page_open,
    "Sign in": page_sign_in,
    "Overview": page_overview,
    "Deposit": page_deposit,
    "Withdraw": page_withdraw,
    "Profile": page_profile,
    "Close account": page_close,
}


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
def main():
    st.set_page_config(page_title=BANK_NAME, page_icon="🏦", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)

    st.session_state.setdefault("page", "Home")
    st.session_state.setdefault("account_no", None)
    st.session_state.setdefault("flash", None)

    account = current_account()
    pages = MEMBER_PAGES if account else GUEST_PAGES
    if st.session_state.page not in pages:
        st.session_state.page = pages[0]

    with st.sidebar:
        html_block(f'<div class="brand-name">{esc(BANK_NAME)}</div><div class="brand-sub">Account management</div>')
        if account:
            html_block(
                f'<div class="who"><div class="who-label">Signed in as</div>'
                f'<div class="who-name">{esc(account["name"])}</div></div>'
            )
        st.session_state["nav_radio"] = st.session_state.page
        st.radio("Menu", pages, key="nav_radio", on_change=nav_changed, label_visibility="collapsed")
        if account:
            st.write("")
            st.button("Sign out", on_click=sign_out, key="sign_out")

    show_flash()
    PAGES[st.session_state.page](account)


if __name__ == "__main__":
    main()
