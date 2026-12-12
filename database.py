
import sqlite3
import os

from werkzeug.security import generate_password_hash, check_password_hash


# DATABASE PATH
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if os.environ.get("VERCEL"):
    DATABASE_NAME = "/tmp/bank.db"
else:
    DATABASE_NAME = os.path.join(BASE_DIR, "bank.db")


# DATABASE CONNECTION
def get_connection():
    connection = sqlite3.connect(DATABASE_NAME)
    connection.row_factory = sqlite3.Row
    return connection


# INITIALIZE DATABASE
def initialize_database():
    connection = get_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            account_number TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 0
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_type TEXT NOT NULL,
            amount REAL NOT NULL,
            sender_account TEXT,
            receiver_account TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()


# GET ALL ACCOUNTS
def get_all_accounts():
    connection = get_connection()

    rows = connection.execute(
        "SELECT * FROM accounts"
    ).fetchall()

    connection.close()
    return rows


# SAVE ACCOUNT
def save_account(account_number, name, balance=0):
    connection = get_connection()

    connection.execute(
        """
        INSERT INTO accounts (account_number, name, balance)
        VALUES (?, ?, ?)
        """,
        (account_number, name, balance)
    )

    connection.commit()
    connection.close()


# UPDATE ACCOUNT BALANCE
def update_balance(account_number, balance):
    connection = get_connection()

    connection.execute(
        """
        UPDATE accounts
        SET balance = ?
        WHERE account_number = ?
        """,
        (balance, account_number)
    )

    connection.commit()
    connection.close()


# SAVE TRANSACTION
def save_transaction(
    transaction_type,
    amount,
    sender_account=None,
    receiver_account=None
):
    connection = get_connection()

    connection.execute(
        """
        INSERT INTO transactions
        (transaction_type, amount, sender_account, receiver_account)
        VALUES (?, ?, ?, ?)
        """,
        (transaction_type, amount, sender_account, receiver_account)
    )

    connection.commit()
    connection.close()


# DASHBOARD STATISTICS
def get_dashboard_stats():
    connection = get_connection()

    total_accounts = connection.execute(
        "SELECT COUNT(*) FROM accounts"
    ).fetchone()[0]

    total_deposits = connection.execute(
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE transaction_type = 'Deposit'
        """
    ).fetchone()[0]

    total_withdrawals = connection.execute(
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM transactions
        WHERE transaction_type = 'Withdraw'
        """
    ).fetchone()[0]

    total_transfers = connection.execute(
        """
        SELECT COUNT(*)
        FROM transactions
        WHERE transaction_type = 'Transfer'
        """
    ).fetchone()[0]

    connection.close()

    return {
        "total_accounts": total_accounts,
        "total_deposits": total_deposits,
        "total_withdrawals": total_withdrawals,
        "total_transfers": total_transfers
    }


# DELETE ACCOUNT
def delete_account(account_number):
    connection = get_connection()

    try:
        account = connection.execute(
            """
            SELECT balance FROM accounts
            WHERE account_number = ?
            """,
            (account_number,)
        ).fetchone()

        if account is None:
            raise ValueError("Account not found.")

        if abs(account["balance"]) > 0.000001:
            raise ValueError(
                "Account balance must be zero before deletion."
            )

        # Delete related transactions
        connection.execute(
            """
            DELETE FROM transactions
            WHERE sender_account = ?
            OR receiver_account = ?
            """,
            (account_number, account_number)
        )

        # Delete account
        connection.execute(
            """
            DELETE FROM accounts
            WHERE account_number = ?
            """,
            (account_number,)
        )

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# REGISTER USER
def register_user(username, password):
    connection = get_connection()

    try:
        password_hash = generate_password_hash(password)

        connection.execute(
            """
            INSERT INTO users (username, password_hash)
            VALUES (?, ?)
            """,
            (username, password_hash)
        )

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


# CHECK WHETHER USER EXISTS
def user_exists(username):
    connection = get_connection()

    try:
        user = connection.execute(
            """
            SELECT id FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        return user is not None

    finally:
        connection.close()


# VERIFY USER LOGIN
def verify_user(username, password):
    connection = get_connection()

    try:
        user = connection.execute(
            """
            SELECT password_hash FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        if user and check_password_hash(
            user["password_hash"], password
        ):
            return True

        return False

    finally:
        connection.close()
