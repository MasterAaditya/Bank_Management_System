"""MyBank - Streamlit interface. Run: streamlit run streamlit_app.py"""

import html
import json
import os
import random
import string
import threading

import streamlit as st

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.json")


# ---------------------------------------------------------------- Bank logic
class BankError(Exception):
    """An error message that is safe to show to the user."""


def to_int(text, label):
    text = str(text).strip()
    if not (text.isascii() and text.isdigit()):
        raise BankError(f"{label} must contain digits only.")
    return int(text)


class Bank:
    def __init__(self, path=DATABASE):
        self.path = path
        self.data = []
        if os.path.exists(path):
            with open(path, "r") as fs:
                content = fs.read().strip()
            self.data = json.loads(content) if content else []

    def save(self):
        # Write to a temporary file first so a crash cannot damage the data
        temp = self.path + ".tmp"
        with open(temp, "w") as fs:
            json.dump(self.data, fs)
        os.replace(temp, self.path)

    def _generate_account_no(self):
        while True:
            chars = (random.choices(string.digits, k=3)
                     + random.choices(string.ascii_letters, k=2)
                     + random.choices("!@#$%^&*()", k=2))
            random.shuffle(chars)
            number = "".join(chars)
            if all(u["accountNo."] != number for u in self.data):
                return number

    def _validate(self, name, age, contact, email, pin):
        name, email = name.strip(), email.strip()
        if not name:
            raise BankError("Name is required.")
        age = to_int(age, "Age")
        if age < 18:
            raise BankError("You must be at least 18 years old.")
        contact = to_int(contact, "Contact")
        if "@" not in email or "." not in email.split("@")[-1]:
            raise BankError("Enter a valid email address.")
        pin = to_int(pin, "PIN")
        if len(str(pin)) != 4:
            raise BankError("PIN must be 4 digits and cannot start with 0.")
        return {"name": name, "age": age, "contact": contact,
                "email": email, "pin": pin}

    def find(self, account_no, pin):
        pin = to_int(pin, "PIN")
        for user in self.data:
            if user["accountNo."] == account_no.strip() and user["pin"] == pin:
                return user
        raise BankError("No such user. Check the account number and PIN.")

    def create(self, name, age, contact, email, pin):
        user = self._validate(name, age, contact, email, pin)
        user["accountNo."] = self._generate_account_no()
        user["balance"] = 0
        self.data.append(user)
        self.save()
        return user

    def deposit(self, account_no, pin, amount):
        user = self.find(account_no, pin)
        amount = to_int(amount, "Amount")
        if not 0 < amount <= 10000:
            raise BankError("Deposit must be between 1 and 10,000.")
        user["balance"] += amount
        self.save()
        return user

    def withdraw(self, account_no, pin, amount):
        user = self.find(account_no, pin)
        amount = to_int(amount, "Amount")
        if amount <= 0:
            raise BankError("Amount must be greater than 0.")
        if amount > user["balance"]:
            raise BankError("Insufficient funds.")
        user["balance"] -= amount
        self.save()
        return user

    def update(self, account_no, pin, changes):
        user = self.find(account_no, pin)
        fields = ("name", "age", "contact", "email", "pin")
        merged = {k: str(changes.get(k, "")).strip() or str(user[k]) for k in fields}
        user.update(self._validate(**merged))
        self.save()
        return user

    def delete(self, account_no, pin):
        self.data.remove(self.find(account_no, pin))
        self.save()


# ---------------------------------------------------------------- Interface
st.set_page_config(page_title="MyBank", page_icon="🏦", layout="centered")

st.markdown("""
<style>
.hero {background: linear-gradient(135deg, #14213d, #2563eb); color: #fff;
       padding: 26px 30px; border-radius: 18px; margin-bottom: 20px;}
.hero h1 {color: #fff; margin: 0; padding: 0; font-size: 2rem;}
.hero p {margin: 6px 0 0; opacity: .85;}
.stFormSubmitButton button {width: 100%; border-radius: 10px; font-weight: 600;}
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_lock():
    return threading.Lock()  # one lock shared by all browser sessions


def run(action):
    """Load fresh data, run one operation, and show any error."""
    try:
        with get_lock():
            return True, action(Bank())
    except BankError as err:
        st.error(str(err), icon="⚠️")
    except (OSError, ValueError) as err:
        st.error(f"data.json could not be read or saved: {err}", icon="🚨")
    return False, None


def hero(title, subtitle):
    st.markdown(f'<div class="hero"><h1>{html.escape(title)}</h1>'
                f'<p>{html.escape(subtitle)}</p></div>', unsafe_allow_html=True)


def login_fields():
    account = st.text_input("Account number")
    pin = st.text_input("4-digit PIN", type="password", max_chars=4)
    return account, pin


def show_account(user):
    left, right = st.columns(2)
    left.metric("Balance", f"₹{user['balance']:,}", border=True)
    right.metric("Age", user["age"], border=True)
    with st.container(border=True):
        for label, key in (("Name", "name"), ("Contact", "contact"), ("Email", "email")):
            st.text(f"{label}: {user[key]}")
        st.caption("Account number")
        st.code(user["accountNo."], language=None)


def create_page():
    hero("Create Account", "Open your account in a minute. Age must be 18 or above.")
    with st.form("create"):
        name = st.text_input("Full name")
        left, right = st.columns(2)
        age = left.text_input("Age", max_chars=3)
        contact = right.text_input("Contact number", max_chars=15)
        email = st.text_input("Email ID")
        pin = st.text_input("Set a 4-digit PIN", type="password", max_chars=4)
        submitted = st.form_submit_button("Create Account", type="primary")
    if submitted:
        ok, user = run(lambda b: b.create(name, age, contact, email, pin))
        if ok:
            st.success("Account created! Save your account number.", icon="🎉")
            st.balloons()
            show_account(user)


def money_page(title, subtitle, method, past):
    hero(title, subtitle)
    with st.form(method):
        account, pin = login_fields()
        amount = st.number_input("Amount (₹)", min_value=1, step=100, value=500,
                                 max_value=10000 if method == "deposit" else None)
        submitted = st.form_submit_button(title, type="primary")
    if submitted:
        ok, user = run(lambda b: getattr(b, method)(account, pin, int(amount)))
        if ok:
            st.success(f"₹{int(amount):,} {past} successfully.", icon="✅")
            st.metric("New balance", f"₹{user['balance']:,}", border=True)


def details_page():
    hero("Account Details", "Log in to see your balance and profile.")
    with st.form("details"):
        account, pin = login_fields()
        submitted = st.form_submit_button("Show Details", type="primary")
    if submitted:
        ok, user = run(lambda b: b.find(account, pin))
        if ok:
            show_account(user)


def update_page():
    hero("Update Details", "Leave a field blank to keep the old value.")
    with st.form("update"):
        account, pin = login_fields()
        st.divider()
        changes = {"name": st.text_input("New name")}
        left, right = st.columns(2)
        changes["age"] = left.text_input("New age", max_chars=3)
        changes["contact"] = right.text_input("New contact number", max_chars=15)
        changes["email"] = st.text_input("New email ID")
        changes["pin"] = st.text_input("New PIN", type="password", max_chars=4)
        submitted = st.form_submit_button("Save Changes", type="primary")
    if submitted:
        if not any(v.strip() for v in changes.values()):
            st.warning("Fill in at least one field to update.")
            return
        ok, user = run(lambda b: b.update(account, pin, changes))
        if ok:
            st.success("Details updated successfully.", icon="✅")
            show_account(user)


def delete_page():
    hero("Delete Account", "This action cannot be undone.")
    with st.form("delete", clear_on_submit=True):
        account, pin = login_fields()
        confirm = st.checkbox("Yes, permanently delete my account")
        submitted = st.form_submit_button("Delete Account", type="primary")
    if submitted:
        if not confirm:
            st.warning("Tick the confirmation box first.")
            return
        ok, _ = run(lambda b: b.delete(account, pin))
        if ok:
            st.success("Account deleted successfully.", icon="🗑️")


PAGES = {
    "➕ Create Account": create_page,
    "💰 Deposit": lambda: money_page(
        "Deposit Money", "Up to ₹10,000 per deposit.", "deposit", "deposited"),
    "💸 Withdraw": lambda: money_page(
        "Withdraw Money", "Withdraw up to your balance.", "withdraw", "withdrawn"),
    "📄 Show Details": details_page,
    "✏️ Update Details": update_page,
    "🗑️ Delete Account": delete_page,
}

with st.sidebar:
    st.title("🏦 MyBank")
    choice = st.radio("Menu", list(PAGES), label_visibility="collapsed")
    st.divider()
    st.caption("Practice banking project")

PAGES[choice]()