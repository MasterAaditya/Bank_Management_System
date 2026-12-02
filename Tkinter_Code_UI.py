"""Bank Management System with a Tkinter interface. Run: python bank_app.py"""

import json
import os
import random
import string
import tkinter as tk
from tkinter import messagebox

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
NAVY, BLUE, RED = "#14213d", "#2563eb", "#dc2626"
BG, CARD, TEXT, MUTED = "#f1f5f9", "#ffffff", "#0f172a", "#64748b"
FONT = "Segoe UI"

LOGIN = [("account", "Account number"), ("pin", "4-digit PIN")]
PROFILE = [("name", "Full name"), ("age", "Age"), ("contact", "Contact number"),
           ("email", "Email ID"), ("pin", "4-digit PIN")]


class BankApp(tk.Tk):
    def __init__(self, bank):
        super().__init__()
        self.bank = bank
        self.title("Bank Management System")
        self.geometry("900x680")
        self.minsize(780, 640)
        self.configure(bg=BG)

        sidebar = tk.Frame(self, bg=NAVY, width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="🏦 MyBank", bg=NAVY, fg="white",
                 font=(FONT, 18, "bold")).pack(pady=(28, 24))

        self.content = tk.Frame(self, bg=BG)
        self.content.pack(side="right", fill="both", expand=True)

        self.pages = {
            "Create Account": self.page_create,
            "Deposit Money": self.page_deposit,
            "Withdraw Money": self.page_withdraw,
            "Show Details": self.page_details,
            "Update Details": self.page_update,
            "Delete Account": self.page_delete,
        }
        self.nav = {}
        for name in self.pages:
            # Labels are used as buttons so colours also work on macOS
            item = self.make_button(sidebar, name, lambda n=name: self.show(n), NAVY)
            item.configure(anchor="w", padx=22)
            item.pack(fill="x", pady=2)
            self.nav[name] = item
        self.make_button(sidebar, "Exit", self.destroy, NAVY).pack(
            side="bottom", fill="x", pady=16)

        self.bind("<Return>", lambda e: self.action())
        self.show("Create Account")

    # ----- reusable widgets
    def make_button(self, parent, text, command, color):
        button = tk.Label(parent, text=text, bg=color, fg="white", cursor="hand2",
                          font=(FONT, 11, "bold"), pady=10, takefocus=True)
        button.bind("<Button-1>", lambda e: command())
        button.bind("<space>", lambda e: command())
        return button

    def show(self, name):
        for key, item in self.nav.items():
            item.configure(bg=BLUE if key == name else NAVY)
        for widget in self.content.winfo_children():
            widget.destroy()
        self.pages[name]()

    def form(self, title, subtitle, fields, button_text, handler, color=BLUE):
        card = tk.Frame(self.content, bg=CARD, padx=36, pady=24)
        card.place(relx=0.5, rely=0.5, anchor="center", width=520)
        tk.Label(card, text=title, bg=CARD, fg=TEXT,
                 font=(FONT, 18, "bold")).pack(anchor="w")
        tk.Label(card, text=subtitle, bg=CARD, fg=MUTED, font=(FONT, 10),
                 wraplength=440, justify="left").pack(anchor="w", pady=(2, 10))

        entries = {}
        for key, label in fields:
            tk.Label(card, text=label, bg=CARD, fg=TEXT,
                     font=(FONT, 10)).pack(anchor="w")
            entry = tk.Entry(card, font=(FONT, 12), relief="solid", bd=1,
                             bg="white", fg=TEXT, insertbackground=TEXT,
                             show="●" if "pin" in key else "")
            entry.pack(fill="x", ipady=4, pady=(2, 8))
            entries[key] = entry

        def submit():
            values = {k: e.get() for k, e in entries.items()}
            try:
                done = handler(values)
            except BankError as err:
                messagebox.showerror("Error", str(err), parent=self)
            except OSError as err:
                messagebox.showerror("File error", f"Could not save: {err}", parent=self)
                self.destroy()
            else:
                # Clear the form after a successful action, if it still exists
                if done and card.winfo_exists():
                    for e in entries.values():
                        e.delete(0, "end")

        self.action = submit
        self.make_button(card, button_text, submit, color).pack(fill="x", pady=(8, 0))
        next(iter(entries.values())).focus_set()

    def info(self, message):
        messagebox.showinfo("Success", message, parent=self)

    # ----- pages
    def page_create(self):
        def handle(v):
            user = self.bank.create(**v)
            self.show_account(user, "Account Created 🎉",
                              "Note down your account number. You need it to log in.")
            return True
        self.form("Create Account", "You must be 18 or older.",
                  PROFILE, "Create Account", handle)

    def money_page(self, title, subtitle, operation, past):
        def handle(v):
            user = operation(v["account"], v["pin"], v["amount"])
            self.info(f"Money {past} successfully.\nNew balance: ₹{user['balance']:,}")
            return True
        self.form(title, subtitle, LOGIN + [("amount", "Amount (₹)")], title, handle)

    def page_deposit(self):
        self.money_page("Deposit Money", "Up to ₹10,000 per deposit.",
                        self.bank.deposit, "deposited")

    def page_withdraw(self):
        self.money_page("Withdraw Money", "You can withdraw up to your balance.",
                        self.bank.withdraw, "withdrawn")

    def page_details(self):
        def handle(v):
            self.show_account(self.bank.find(v["account"], v["pin"]), "Account Details")
            return True
        self.form("Show Details", "Log in to view your account.",
                  LOGIN, "Show Details", handle)

    def page_update(self):
        def handle(v):
            changes = {k: v["new_" + k] for k, _ in PROFILE}
            if not any(x.strip() for x in changes.values()):
                raise BankError("Fill in at least one field to update.")
            self.bank.update(v["account"], v["pin"], changes)
            self.info("Details updated successfully.")
            return True

        # Two columns would need extra layout code, so keep labels short
        fields = LOGIN + [("new_" + k, "New " + label.lower().replace("id", "ID"))
                          for k, label in PROFILE]
        self.form("Update Details",
                  "Leave a field blank to keep it. Account number and balance cannot change.",
                  fields, "Save Changes", handle)
        card = self.content.winfo_children()[-1]
        self.two_columns(card)

    def two_columns(self, card):
        """Rearrange a long form into two columns so it fits the window."""
        widgets = card.pack_slaves()
        header, body, button = widgets[:2], widgets[2:-1], widgets[-1]
        for w in widgets:
            w.pack_forget()
        card.columnconfigure((0, 1), weight=1, uniform="col")
        for row, w in enumerate(header):
            w.grid(row=row, column=0, columnspan=2, sticky="w", pady=(0, 8))
        for i in range(0, len(body), 2):
            index = i // 2
            row, col = 2 + (index // 2) * 2, index % 2
            body[i].grid(row=row, column=col, sticky="w", padx=6)
            body[i + 1].grid(row=row + 1, column=col, sticky="ew",
                             padx=6, pady=(2, 10), ipady=4)
        button.grid(row=20, column=0, columnspan=2, sticky="ew", padx=6, pady=(8, 0))

    def page_delete(self):
        def handle(v):
            self.bank.find(v["account"], v["pin"])
            if not messagebox.askyesno(
                    "Confirm", "Delete this account permanently?",
                    icon="warning", default="no", parent=self):
                return False
            self.bank.delete(v["account"], v["pin"])
            self.info("Account deleted successfully.")
            return True
        self.form("Delete Account", "This cannot be undone.",
                  LOGIN, "Delete Account", handle, RED)

    def show_account(self, user, title, note=""):
        window = tk.Toplevel(self, bg=CARD, padx=30, pady=24)
        window.title(title)
        window.resizable(False, False)
        window.transient(self)
        tk.Label(window, text=title, bg=CARD, fg=TEXT, font=(FONT, 16, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        rows = [("Account number", user["accountNo."]), ("Name", user["name"]),
                ("Age", user["age"]), ("Contact", user["contact"]),
                ("Email", user["email"]), ("Balance", f"₹{user['balance']:,}")]
        for i, (label, value) in enumerate(rows, start=1):
            tk.Label(window, text=label, bg=CARD, fg=MUTED, font=(FONT, 10)).grid(
                row=i, column=0, sticky="w", padx=(0, 20), pady=4)
            # Read-only entry so the value can be selected and copied
            field = tk.Entry(window, font=(FONT, 11, "bold"), width=28, relief="flat",
                             fg=TEXT, readonlybackground=CARD)
            field.insert(0, str(value))
            field.configure(state="readonly")
            field.grid(row=i, column=1, sticky="w")

        if note:
            tk.Label(window, text=note, bg=CARD, fg=RED, font=(FONT, 9)).grid(
                row=8, column=0, columnspan=2, pady=(10, 0))

        def copy():
            self.clipboard_clear()
            self.clipboard_append(user["accountNo."])

        self.make_button(window, "Copy Account Number", copy, BLUE).grid(
            row=9, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        window.bind("<Escape>", lambda e: window.destroy())
        window.focus_set()


if __name__ == "__main__":
    try:
        bank = Bank()
    except (OSError, ValueError) as err:
        # Stop here so a damaged data file is never overwritten
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Cannot load data", f"Could not read data.json:\n{err}")
        root.destroy()
    else:
        BankApp(bank).mainloop()