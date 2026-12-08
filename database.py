
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if os.environ.get("VERCEL"):
    DATABASE_NAME = "/tmp/bank.db"
else:
    DATABASE_NAME = os.path.join(BASE_DIR, "bank.db")

def get_connection():
    connection = sqlite3.connect(DATABASE_NAME)
    connection.row_factory = sqlite3.Row
    return connection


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

    connection.commit()
    connection.close()


def get_all_accounts():
    connection = get_connection()

    rows = connection.execute(
        "SELECT * FROM accounts"
    ).fetchall()

    connection.close()
    return rows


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


def save_transaction(transaction_type, amount,
                     sender_account=None, receiver_account=None):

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


def delete_account(account_number):
    connection = get_connection()

    try:
        # Check whether account exists
        account = connection.execute(
            """
            SELECT balance FROM accounts
            WHERE account_number = ?
            """,
            (account_number,)
        ).fetchone()

        if account is None:
            raise ValueError("Account not found.")

        # Account balance must be zero
        if abs(account["balance"]) > 0.000001:
            raise ValueError(
                "Account balance must be zero before deletion."
            )

        # Delete related transaction history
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
