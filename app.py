
from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
import os
import re
import math
from functools import wraps
import secrets
from datetime import datetime, timedelta, timezone
from flask_mail import Mail, Message

from account import Account
from deposit import deposit as make_deposit
from withdraw import withdraw as make_withdraw
from fund_transfer import transfer as make_transfer
from database import (
    initialize_database,
    get_connection,
    create_password_reset,
    get_password_reset,
    reset_user_password,
    get_all_accounts,
    get_user_accounts,
    get_account_by_number,
    get_user_by_email,
    save_account,
    assign_account_to_user,
    update_balance,
    save_transaction,
    get_transaction_history,
    get_user_transaction_history,
    process_transfer,
    process_deposit,
    process_withdraw,
    get_dashboard_stats,
    get_user_dashboard_stats,
    delete_account,
    register_user,
    verify_user,
    user_exists,
    create_account_request,
    get_all_account_requests,
    update_account_request_status
)



app = Flask(__name__)

# SESSION SECURITY
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "local-development-secret-key-change-before-deployment"
)

# GMAIL CONFIGURATION
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True

app.config["MAIL_USERNAME"] = os.environ.get("MAIL_USERNAME")
app.config["MAIL_PASSWORD"] = os.environ.get("MAIL_PASSWORD")

app.config["MAIL_DEFAULT_SENDER"] = os.environ.get("MAIL_USERNAME")

mail = Mail(app)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = bool(os.environ.get("VERCEL"))

initialize_database()


# LOGIN REQUIRED
def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# ROLE REQUIRED
def role_required(required_role):
    def decorator(function):
        @wraps(function)
        @login_required
        def wrapper(*args, **kwargs):

            if session.get("role") != required_role:
                return redirect(url_for("dashboard"))

            return function(*args, **kwargs)

        return wrapper

    return decorator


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


# GET ACCOUNTS ACCORDING TO LOGGED-IN USER
def load_accounts():
    if session.get("role") == "admin":
        rows = get_all_accounts()
    else:
        rows = get_user_accounts(session["user_id"])

    return [
        Account(
            row["account_number"],
            row["name"],
            row["balance"]
        )
        for row in rows
    ]



# CHECK ACCOUNT ACCESS
def has_account_access(account_number):
    account = get_account_by_number(account_number)

    if account is None:
        return False

    if session.get("role") == "admin":
        return True

    if session.get("role") != "user":
        return False

    return (
        account["user_id"] is not None
        and account["user_id"] == session.get("user_id")
    )



# HOME / DASHBOARD REDIRECTION
@app.route("/")
@login_required
def dashboard():

    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))

    return redirect(url_for("user_dashboard"))


# USER REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():
    message = ""

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password or not confirm_password:
            message = "Please fill all fields."

        elif len(full_name) < 2:
            message = "Please enter your full name."

        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            message = "Please enter a valid email address."

        elif password != confirm_password:
            message = "Passwords do not match."

        elif not valid_password(password):
            message = (
                "Password must be 8-20 characters and contain "
                "uppercase, lowercase and a number."
            )

        else:
            if register_user(full_name, email, password):
                message = "Registration successful! Please login."
            else:
                message = "This email is already registered."

    return render_template("register.html", message=message)



# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    message = ""

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            message = "Please enter email and password."

        else:
            connection = get_connection()

            try:
                user = connection.execute(
                    "SELECT * FROM users WHERE email = ?",
                    (email,)
                ).fetchone()

                print(
                    "LIVE LOGIN USER:",
                    {
                        "id": user["id"],
                        "email": user["email"],
                        "role": user["role"]
                    } if user else None,
                    flush=True
                )

                if user is None:
                    message = "Please register first!"

                elif not verify_user(email, password):
                    message = "Invalid email or password!"

                else:
                    session.clear()
                    session["user_id"] = user["id"]
                    session["email"] = user["email"]
                    session["full_name"] = user["full_name"]
                    session["role"] = user["role"]

                    if user["role"] == "admin":
                        return redirect(url_for("admin_dashboard"))

                    return redirect(url_for("user_dashboard"))

            finally:
                connection.close()

    return render_template("login.html", message=message)
# FORGOT PASSWORD
@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():

    message = ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        user = get_user_by_email(email)
        

        # Generic response to avoid revealing registered emails
        message = (
            "If this email is registered, a password reset link "
            "will be sent shortly."
        )

        if user and app.config.get("MAIL_USERNAME") and app.config.get("MAIL_PASSWORD"):

            token = secrets.token_urlsafe(32)
            token_hash = __import__("hashlib").sha256(
                token.encode()
            ).hexdigest()

            expires_at = (
                datetime.now(timezone.utc) + timedelta(minutes=30)
            ).isoformat()

            create_password_reset(
                user["id"],
                token_hash,
                expires_at
            )

            reset_link = url_for(
                "reset_password",
                token=token,
                _external=True
            )

            try:
                email_message = Message(
                    subject="MyBank Password Reset",
                    recipients=[email]
                )

                email_message.body = (
                    "Hello,\n\n"
                    "We received a request to reset your MyBank password.\n\n"
                    f"Click this link to reset your password:\n{reset_link}\n\n"
                    "This link expires in 30 minutes and can only be used once.\n\n"
                    "If you did not request this, ignore this email."
                )

                mail.send(email_message)

            except Exception:
                app.logger.exception("Password reset email could not be sent.")

    return render_template(
        "forgot_password.html",
        message=message
    )


# RESET PASSWORD
@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):

    token_hash = __import__("hashlib").sha256(
        token.encode()
    ).hexdigest()

    reset_record = get_password_reset(token_hash)

    if not reset_record:
        return render_template(
            "reset_password.html",
            message="This reset link is invalid or has already been used."
        )

    message = ""

    if request.method == "POST":

        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if password != confirm_password:
            message = "Passwords do not match."

        elif not valid_password(password):
            message = (
                "Password must be 8-20 characters and contain "
                "uppercase, lowercase and a number."
            )

        else:
            current_time = datetime.now(timezone.utc).isoformat()

            success = reset_user_password(
                token_hash,
                password,
                current_time
            )

            if success:
                return redirect(url_for("login"))

            message = "This reset link has expired or is invalid."

    return render_template(
        "reset_password.html",
        message=message
    )


# LOGOUT
@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


# ADMIN DASHBOARD
@app.route("/admin")
@role_required("admin")
def admin_dashboard():

    stats = get_dashboard_stats()

    return render_template(
        "admin_dashboard.html",
        **stats,
        full_name=session.get("full_name")
    )

# ADMIN VIEW ACCOUNT REQUESTS
@app.route("/admin/account_requests")
@role_required("admin")
def admin_account_requests():

    requests = get_all_account_requests()

    return render_template(
        "account_requests.html",
        requests=requests
    )

# ADMIN APPROVE OR REJECT ACCOUNT REQUEST
@app.route(
    "/admin/account_requests/<int:request_id>/<action>",
    methods=["POST"]
)
@role_required("admin")
def handle_account_request(request_id, action):

    if action == "approve":
        status = "Approved"

    elif action == "reject":
        status = "Rejected"

    else:
        return "Invalid action", 400

    try:
        update_account_request_status(request_id, status)

    except ValueError as error:
        return str(error), 400

    except sqlite3.IntegrityError:
        return "This account number already exists.", 400

    return redirect(url_for("admin_account_requests"))

# USER DASHBOARD
@app.route("/dashboard")
@role_required("user")
def user_dashboard():

    stats = get_user_dashboard_stats(session["user_id"])
    accounts = load_accounts()

    return render_template(
        "user_dashboard.html",
        **stats,
        accounts=accounts,
        full_name=session.get("full_name")
    )

# USER REQUEST BANK ACCOUNT
@app.route("/request_account", methods=["POST"])
@role_required("user")
def request_account():

    account_number = request.form.get(
        "account_number", ""
    ).strip()

    if not re.fullmatch(r"[0-9]{12}", account_number):
        message = "Account number must contain exactly 12 digits."

    else:
        try:
            create_account_request(
                session["user_id"],
                account_number
            )

            message = "Your account request has been submitted to Admin!"

        except sqlite3.IntegrityError:
            message = "This account number already exists."

        except Exception:
            message = "Request could not be submitted. Please try again."

    stats = get_user_dashboard_stats(session["user_id"])

    return render_template(
        "user_dashboard.html",
        **stats,
        accounts=load_accounts(),
        full_name=session.get("full_name"),
        message=message
    )

# ACCOUNT MANAGEMENT - ADMIN ONLY
@app.route("/account", methods=["GET", "POST"])
@role_required("admin")
def account():

    message = ""

    if request.method == "POST":

        account_number = request.form.get(
            "account_number", ""
        ).strip()

        name = request.form.get("name", "").strip()

        email = request.form.get("email", "").strip().lower()

        if not account_number or not name or not email:
            message = "Please fill all fields."

        elif not re.fullmatch(r"[0-9]{12}", account_number):
            message = "Account number must contain exactly 12 digits."

        else:
            user = get_user_by_email(email)

            if user is None:
                message = "No registered user found with this email."

            else:
                try:
                    save_account(
                        account_number,
                        name,
                        0,
                        user["id"]
                    )

                    message = "Account created and linked successfully!"

                except sqlite3.IntegrityError:
                    message = "Account number already exists!"

    return render_template(
        "account.html",
        accounts=load_accounts(),
        message=message
    )


# DELETE ACCOUNT - ADMIN ONLY
@app.route("/delete_account/<account_number>", methods=["POST"])
@role_required("admin")
def delete_account_page(account_number):

    account_data = get_account_by_number(account_number)

    if account_data is None:
        message = "Account not found."

    elif abs(account_data["balance"]) > 0.000001:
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
        account_number = request.form.get("account_number", "").strip()
        amount_text = request.form.get("amount", "").strip()

        if not has_account_access(account_number):
            message = "Account not found or access denied."

        else:
            try:
                amount = float(amount_text)

                if not math.isfinite(amount) or amount <= 0:
                    raise ValueError

                process_deposit(account_number, amount)

                message = "Deposit successful! Balance updated."
                success = True

            except (ValueError, TypeError):
                message = "Please enter a valid positive amount."

            except Exception:
                message = "Deposit could not be completed. Please try again."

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

        account_number = request.form.get("account_number", "").strip()
        amount_text = request.form.get("amount", "").strip()

        if not has_account_access(account_number):
            message = "Account not found or access denied."

        else:
            try:
                amount = float(amount_text)

                if not math.isfinite(amount) or amount <= 0:
                    raise ValueError("Please enter a valid positive amount.")
                process_withdraw(account_number, amount)

                message = "Withdrawal successful!"
                success = True

            except ValueError as error:
                message = str(error)

            except Exception:
                message = "Withdrawal could not be completed. Please try again."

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

        sender_number = request.form.get(
            "sender_number", ""
        ).strip()

        receiver_number = request.form.get(
            "receiver_number", ""
        ).strip()

        amount_text = request.form.get(
            "amount", ""
        ).strip()

        
        if not has_account_access(sender_number):
            message = "Sender account not found or access denied."

        elif not get_account_by_number(receiver_number):
            message = "Receiver account not found."

        elif sender_number == receiver_number:
            message = "Sender and receiver must be different accounts."

        else:
            try:
                amount = float(amount_text)

                if not math.isfinite(amount) or amount <= 0:
                    raise ValueError("Please enter a valid positive transfer amount.")

                success = process_transfer(
                    sender_number,
                    receiver_number,
                    amount
                )

                if success:
                    message = "Fund transfer successful!"

            except ValueError as error:
                message = str(error)

            except Exception:
                message = "Transfer could not be completed. Please try again."

    return render_template(
        "transfer.html",
        accounts=load_accounts(),
        message=message,
        success=success
    )


# TRANSACTION HISTORY
@app.route("/transactions")
@login_required
def transactions_page():

    if session.get("role") == "admin":
        transactions = get_transaction_history()

    else:
        transactions = get_user_transaction_history(
            session["user_id"]
        )

    return render_template(
        "transactions.html",
        transactions=transactions
    )

if __name__ == "__main__":
    app.run(debug=True)
