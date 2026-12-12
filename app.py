
from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
import os
import re
from functools import wraps

from account import Account
from deposit import deposit as make_deposit
from withdraw import withdraw as make_withdraw
from fund_transfer import transfer as make_transfer

from database import (
    initialize_database,
    get_all_accounts,
    save_account,
    update_balance,
    save_transaction,
    get_dashboard_stats,
    delete_account,
    register_user,
    verify_user,
    user_exists
)

app = Flask(__name__)

# Session security
app.secret_key = os.environ.get(
    "SECRET_KEY", "local-development-secret-key-change-before-deployment"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = bool(os.environ.get("VERCEL"))

# Create database tables
initialize_database()


# LOGIN REQUIRED DECORATOR
def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# PASSWORD VALIDATION
def valid_password(password):
    if not 8 <= len(password) <= 20:
        return False

    if not re.search(r"[A-Z]", password):
        return False

    if not re.search(r"[a-z]", password):
        return False

    if not re.search(r"[0-9]", password):
        return False

    return True


# REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():
    message = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not password or not confirm_password:
            message = "Please fill all fields."

        elif len(username) < 3 or len(username) > 20:
            message = "Username must be 3 to 20 characters."

        elif not re.fullmatch(r"[A-Za-z0-9_]+", username):
            message = "Username can contain letters, numbers and underscore only."

        elif password != confirm_password:
            message = "Passwords do not match."

        elif not valid_password(password):
            message = (
                "Password must be 8-20 characters and contain "
                "uppercase, lowercase and a number."
            )

        else:
            if register_user(username, password):
                message = "Registration successful! Please login."
            else:
                message = "Username already exists."

    return render_template("register.html", message=message)


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    message = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            message = "Please enter username and password."

        elif not user_exists(username):
            message = "Please register first!"

        elif verify_user(username, password):
            session.clear()
            session["username"] = username

            return redirect(url_for("dashboard"))

        else:
            message = "Invalid username or password!"

    return render_template("login.html", message=message)


# LOGOUT
@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


# Load accounts from database
def load_accounts():
    rows = get_all_accounts()

    return [
        Account(
            row["account_number"],
            row["name"],
            row["balance"]
        )
        for row in rows
    ]


# DASHBOARD
@app.route("/")
@login_required
def dashboard():
    stats = get_dashboard_stats()

    return render_template(
        "index.html",
        **stats,
        username=session["username"]
    )


# ACCOUNT MANAGEMENT
@app.route("/account", methods=["GET", "POST"])
@login_required
def account():
    message = ""

    if request.method == "POST":
        account_number = request.form.get("account_number", "").strip()
        name = request.form.get("name", "").strip()

        if not account_number or not name:
            message = "Please fill all fields."

        elif not re.fullmatch(r"[0-9]{12}", account_number):
            message = "Account number must contain exactly 12 digits."

        else:
            try:
                save_account(account_number, name, 0)
                message = "Account created successfully!"

            except sqlite3.IntegrityError:
                message = "Account number already exists!"

    return render_template(
        "account.html",
        accounts=load_accounts(),
        message=message
    )


@app.route("/delete_account/<account_number>", methods=["POST"])
@login_required
def delete_account_page(account_number):
    accounts = load_accounts()

    selected_account = next(
        (a for a in accounts if a.account_number == account_number),
        None
    )

    if selected_account is None:
        message = "Account not found."
    elif selected_account.balance != 0:
        message = "Cannot delete account. Please make its balance zero first."
    else:
        delete_account(account_number)
        message = "Account deleted successfully!"

    return render_template(
        "account.html",
        accounts=load_accounts(),
        message=message
    )


# DEPOSIT
@app.route("/deposit", methods=["GET", "POST"])
@login_required
def deposit_page():
    message = ""
    success = False

    if request.method == "POST":
        account_number = request.form.get("account_number")
        amount_text = request.form.get("amount")

        accounts = load_accounts()

        selected_account = next(
            (a for a in accounts if a.account_number == account_number),
            None
        )

        if selected_account is None:
            message = "Account not found. Please create an account first."

        else:
            try:
                amount = float(amount_text)

                new_balance = make_deposit(
                    selected_account.balance, amount
                )

                update_balance(account_number, new_balance)

                save_transaction(
                    "Deposit", amount,
                    receiver_account=account_number
                )

                message = "Deposit successful! Balance updated."
                success = True

            except (ValueError, TypeError):
                message = "Please enter a valid positive amount."

    return render_template(
        "deposit.html",
        accounts=load_accounts(),
        message=message,
        success=success
    )


# WITHDRAW
@app.route("/withdraw", methods=["GET", "POST"])
@login_required
def withdraw_page():
    message = ""
    success = False

    if request.method == "POST":
        account_number = request.form.get("account_number")
        amount_text = request.form.get("amount")

        accounts = load_accounts()

        selected_account = next(
            (a for a in accounts if a.account_number == account_number),
            None
        )

        if selected_account is None:
            message = "Account not found."

        else:
            try:
                amount = float(amount_text)

                message, new_balance = make_withdraw(
                    selected_account.balance, amount
                )

                if message == "Withdrawal successful":
                    update_balance(account_number, new_balance)

                    save_transaction(
                        "Withdraw", amount,
                        sender_account=account_number
                    )

                    success = True

            except (ValueError, TypeError):
                message = "Please enter a valid amount."

    return render_template(
        "withdraw.html",
        accounts=load_accounts(),
        message=message,
        success=success
    )


# FUND TRANSFER
@app.route("/transfer", methods=["GET", "POST"])
@login_required
def transfer_page():
    message = ""
    success = False

    if request.method == "POST":
        sender_number = request.form.get("sender_number")
        receiver_number = request.form.get("receiver_number")
        amount_text = request.form.get("amount")

        accounts = load_accounts()

        sender = next(
            (a for a in accounts if a.account_number == sender_number),
            None
        )

        receiver = next(
            (a for a in accounts if a.account_number == receiver_number),
            None
        )

        if sender is None or receiver is None:
            message = "Sender or receiver account not found."

        elif sender is receiver:
            message = "Sender and receiver must be different accounts."

        else:
            try:
                amount = float(amount_text)

                message, success = make_transfer(
                    sender, receiver, amount
                )

                if success:
                    update_balance(sender_number, sender.balance)
                    update_balance(receiver_number, receiver.balance)

                    save_transaction(
                        "Transfer",
                        amount,
                        sender_account=sender_number,
                        receiver_account=receiver_number
                    )

            except (ValueError, TypeError):
                message = "Please enter a valid amount."

    return render_template(
        "transfer.html",
        accounts=load_accounts(),
        message=message,
        success=success
    )


if __name__ == "__main__":
    app.run(debug=True)
