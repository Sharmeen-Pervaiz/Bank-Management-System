
from flask import Flask, render_template, request
import sqlite3

from account import Account
from deposit import deposit as make_deposit
from withdraw import withdraw as make_withdraw
from fund_transfer import transfer as make_transfer

from database import (
    initialize_database, get_all_accounts, save_account, update_balance,
    save_transaction, get_dashboard_stats, delete_account
)

app = Flask(__name__)

# Create database tables
initialize_database()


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
def dashboard():
    stats = get_dashboard_stats()

    return render_template("index.html", **stats)


# ACCOUNT MANAGEMENT
@app.route("/account", methods=["GET", "POST"])
def account():
    message = ""

    if request.method == "POST":
        account_number = request.form.get("account_number")
        name = request.form.get("name")

        if not account_number or not name:
            message = "Please fill all fields."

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

                save_transaction("Deposit", amount,
                                 receiver_account=account_number)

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
