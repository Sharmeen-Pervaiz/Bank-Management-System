import sqlite3
import turso_serverless
import os
import math

from werkzeug.security import generate_password_hash, check_password_hash


# DATABASE PATH
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if os.environ.get("VERCEL"):
    DATABASE_NAME = "/tmp/bank.db"
else:
    DATABASE_NAME = os.path.join(BASE_DIR, "bank.db")

class DatabaseRow:
    def __init__(self, cursor, row):
        self.values = tuple(row)
        self.columns = [col[0] for col in cursor.description]
        self.data = dict(zip(self.columns, self.values))

    def __getitem__(self, key):
        if isinstance(key, int):
            return self.values[key]
        return self.data[key]

    def keys(self):
        return self.data.keys()
# DATABASE CONNECTION
def get_connection():
    turso_url = os.environ.get("TURSO_DATABASE_URL")
    turso_token = os.environ.get("TURSO_AUTH_TOKEN")

    if turso_url and turso_token:
        connection = turso_serverless.connect(
            turso_url,
            auth_token=turso_token
        )
        connection.row_factory = DatabaseRow
        return connection

    connection = sqlite3.connect(DATABASE_NAME)
    connection.row_factory = sqlite3.Row
    return connection
# INITIALIZE DATABASE AND SAFE MIGRATION
def initialize_database():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                account_number TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                balance REAL NOT NULL DEFAULT 0,
                user_id INTEGER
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
                password_hash TEXT NOT NULL,
                full_name TEXT,
                email TEXT,
                role TEXT NOT NULL DEFAULT 'user'
            )
        """)

        # Add missing columns to existing databases
        account_columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(accounts)"
            ).fetchall()
        ]

        if "user_id" not in account_columns:
            connection.execute(
                "ALTER TABLE accounts ADD COLUMN user_id INTEGER"
            )

        user_columns = [
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        ]

        if "full_name" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN full_name TEXT"
            )

        if "email" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN email TEXT"
            )

        if "role" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'"
            )

        connection.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_users_email ON users(email)
            WHERE email IS NOT NULL
        """)
                # PASSWORD RESET TOKENS TABLE
        connection.execute("""
            CREATE TABLE IF NOT EXISTS password_resets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        connection.commit()
                # ACCOUNT REQUESTS TABLE
        connection.execute("""
            CREATE TABLE IF NOT EXISTS account_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                account_number TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# GET ALL ACCOUNTS (ADMIN)
def get_all_accounts():
    connection = get_connection()

    try:
        return connection.execute(
            "SELECT * FROM accounts ORDER BY account_number"
        ).fetchall()
    finally:
        connection.close()


# GET ACCOUNTS OF ONE USER
def get_user_accounts(user_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT * FROM accounts
            WHERE user_id = ?
            ORDER BY account_number
            """,
            (user_id,)
        ).fetchall()
    finally:
        connection.close()

# CREATE ACCOUNT REQUEST WITH VALIDATION
def create_account_request(user_id, account_number):
    connection = get_connection()

    try:
        existing_account = connection.execute(
            """
            SELECT account_number
            FROM accounts
            WHERE account_number = ?
            """,
            (account_number,)
        ).fetchone()

        if existing_account:
            raise ValueError("This account number already exists.")

        existing_request = connection.execute(
            """
            SELECT id
            FROM account_requests
            WHERE account_number = ?
            AND status = 'Pending'
            """,
            (account_number,)
        ).fetchone()

        if existing_request:
            raise ValueError("This account number already has a pending request.")

        connection.execute(
            """
            INSERT INTO account_requests
            (user_id, account_number)
            VALUES (?, ?)
            """,
            (user_id, account_number)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

# GET ALL ACCOUNT REQUESTS (ADMIN)
def get_all_account_requests():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT
                ar.id,
                ar.user_id,
                ar.account_number,
                ar.status,
                ar.created_at,
                u.full_name,
                u.email
            FROM account_requests ar
            JOIN users u ON ar.user_id = u.id
            ORDER BY ar.created_at DESC
            """
        ).fetchall()

    finally:
        connection.close()

# APPROVE OR REJECT ACCOUNT REQUEST
def update_account_request_status(request_id, status):

    if status not in ("Approved", "Rejected"):
        raise ValueError("Invalid request status.")

    connection = get_connection()

    try:
        connection.execute("BEGIN")

        request = connection.execute(
            """
            SELECT ar.user_id, ar.account_number, ar.status,
                   u.full_name
            FROM account_requests ar
            JOIN users u ON ar.user_id = u.id
            WHERE ar.id = ?
            """,
            (request_id,)
        ).fetchone()

        if request is None:
            raise ValueError("Request not found.")

        if request["status"] != "Pending":
            raise ValueError("This request has already been processed.")

        if status == "Approved":
            connection.execute(
                """
                INSERT INTO accounts
                (account_number, name, balance, user_id)
                VALUES (?, ?, 0, ?)
                """,
                (
                    request["account_number"],
                    request["full_name"],
                    request["user_id"]
                )
            )

        connection.execute(
            """
            UPDATE account_requests
            SET status = ?
            WHERE id = ?
            """,
            (status, request_id)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

# GET ONE ACCOUNT
def get_account_by_number(account_number):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT * FROM accounts
            WHERE account_number = ?
            """,
            (account_number,)
        ).fetchone()
    finally:
        connection.close()


# SAVE ACCOUNT
def save_account(account_number, name, balance=0, user_id=None):
    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO accounts
            (account_number, name, balance, user_id)
            VALUES (?, ?, ?, ?)
            """,
            (account_number, name, balance, user_id)
        )
        connection.commit()
    finally:
        connection.close()


# LINK ACCOUNT TO USER
def assign_account_to_user(account_number, user_id):
    connection = get_connection()

    try:
        user = connection.execute(
            "SELECT id FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

        if user is None:
            raise ValueError("User not found.")

        cursor = connection.execute(
            """
            UPDATE accounts
            SET user_id = ?
            WHERE account_number = ?
            """,
            (user_id, account_number)
        )

        if cursor.rowcount == 0:
            raise ValueError("Account not found.")

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# UPDATE ACCOUNT BALANCE
def update_balance(account_number, balance):
    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE accounts
            SET balance = ?
            WHERE account_number = ?
            """,
            (balance, account_number)
        )
        connection.commit()
    finally:
        connection.close()


# SAVE TRANSACTION
def save_transaction(
    transaction_type,
    amount,
    sender_account=None,
    receiver_account=None
):
    connection = get_connection()

    try:
        connection.execute(
            """
            INSERT INTO transactions
            (transaction_type, amount, sender_account, receiver_account)
            VALUES (?, ?, ?, ?)
            """,
            (transaction_type, amount, sender_account, receiver_account)
        )
        connection.commit()
    finally:
        connection.close()


# GET TRANSACTION HISTORY
def get_transaction_history():
    connection = get_connection()

    try:
        transactions = connection.execute(
            """
            SELECT *
            FROM transactions
            ORDER BY created_at DESC
            """
        ).fetchall()

        return transactions

    finally:
        connection.close()

# GET TRANSACTIONS FOR A SPECIFIC USER
def get_user_transaction_history(user_id):
    connection = get_connection()

    try:
        transactions = connection.execute(
            """
            SELECT DISTINCT t.*
            FROM transactions t
            JOIN accounts a
            ON (
                a.account_number = t.sender_account
                OR a.account_number = t.receiver_account
            )
            WHERE a.user_id = ?
            ORDER BY t.created_at DESC
            """,
            (user_id,)
        ).fetchall()

        return transactions

    finally:
        connection.close()

# SAFE ATOMIC DEPOSIT
def process_deposit(account_number, amount):
    connection = get_connection()

    try:
        connection.execute("BEGIN")

        account = connection.execute(
            "SELECT balance FROM accounts WHERE account_number = ?",
            (account_number,)
        ).fetchone()

        if account is None:
            raise ValueError("Account not found.")

        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("Amount must be a valid positive number.")
        connection.execute(
            """
            UPDATE accounts
            SET balance = balance + ?
            WHERE account_number = ?
            """,
            (amount, account_number)
        )

        connection.execute(
            """
            INSERT INTO transactions
            (transaction_type, amount, receiver_account)
            VALUES ('Deposit', ?, ?)
            """,
            (amount, account_number)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

# SAFE ATOMIC WITHDRAWAL
def process_withdraw(account_number, amount):
    connection = get_connection()

    try:
        connection.execute("BEGIN")

        account = connection.execute(
            "SELECT balance FROM accounts WHERE account_number = ?",
            (account_number,)
        ).fetchone()

        if account is None:
            raise ValueError("Account not found.")

        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("Amount must be a valid positive number.")

        if account["balance"] < amount:
            raise ValueError("Insufficient balance.")

        connection.execute(
            """
            UPDATE accounts
            SET balance = balance - ?
            WHERE account_number = ?
            """,
            (amount, account_number)
        )

        connection.execute(
            """
            INSERT INTO transactions
            (transaction_type, amount, sender_account)
            VALUES ('Withdraw', ?, ?)
            """,
            (amount, account_number)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

# SAFE ATOMIC FUND TRANSFER
def process_transfer(sender_number, receiver_number, amount):
    connection = get_connection()

    try:
        connection.execute("BEGIN")

        sender = connection.execute(
            "SELECT balance FROM accounts WHERE account_number = ?",
            (sender_number,)
        ).fetchone()

        receiver = connection.execute(
            "SELECT balance FROM accounts WHERE account_number = ?",
            (receiver_number,)
        ).fetchone()

        if sender is None or receiver is None:
            raise ValueError("Sender or receiver account not found.")

        if sender_number == receiver_number:
            raise ValueError("Sender and receiver must be different.")

        if not math.isfinite(amount) or amount <= 0:
            raise ValueError("Amount must be a valid positive number.")

        if sender["balance"] < amount:
            raise ValueError("Insufficient balance.")

        connection.execute(
            "UPDATE accounts SET balance = balance - ? WHERE account_number = ?",
            (amount, sender_number)
        )

        connection.execute(
            "UPDATE accounts SET balance = balance + ? WHERE account_number = ?",
            (amount, receiver_number)
        )

        connection.execute(
            """
            INSERT INTO transactions
            (transaction_type, amount, sender_account, receiver_account)
            VALUES ('Transfer', ?, ?, ?)
            """,
            (amount, sender_number, receiver_number)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

# GET ALL TRANSACTIONS (ADMIN)
def get_all_transactions():
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT * FROM transactions
            ORDER BY created_at DESC, id DESC
            """
        ).fetchall()
    finally:
        connection.close()


# GET TRANSACTIONS INVOLVING A USER'S ACCOUNTS
def get_user_transactions(user_id):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT DISTINCT t.*
            FROM transactions t
            JOIN accounts a
            ON (
                a.account_number = t.sender_account
                OR a.account_number = t.receiver_account
            )
            WHERE a.user_id = ?
            ORDER BY t.created_at DESC, t.id DESC
            """,
            (user_id,)
        ).fetchall()
    finally:
        connection.close()



# DASHBOARD STATISTICS
def get_dashboard_stats():
    connection = get_connection()

    try:
        total_accounts = connection.execute(
            "SELECT COUNT(*) FROM accounts"
        ).fetchone()[0]

        total_balance = connection.execute(
            "SELECT COALESCE(SUM(balance), 0) FROM accounts"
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

        return {
            "total_accounts": total_accounts,
            "total_balance": total_balance,
            "total_deposits": total_deposits,
            "total_withdrawals": total_withdrawals,
            "total_transfers": total_transfers
        }

    finally:
        connection.close()



# USER-SPECIFIC DASHBOARD STATISTICS
def get_user_dashboard_stats(user_id):
    connection = get_connection()

    try:
        total_accounts = connection.execute(
            """
            SELECT COUNT(*) FROM accounts
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()[0]

        total_balance = connection.execute(
            """
            SELECT COALESCE(SUM(balance), 0)
            FROM accounts
            WHERE user_id = ?
            """,
            (user_id,)
        ).fetchone()[0]

        total_deposits = connection.execute(
            """
            SELECT COALESCE(SUM(t.amount), 0)
            FROM transactions t
            JOIN accounts a
            ON a.account_number = t.receiver_account
            WHERE a.user_id = ?
            AND t.transaction_type = 'Deposit'
            """,
            (user_id,)
        ).fetchone()[0]

        total_withdrawals = connection.execute(
            """
            SELECT COALESCE(SUM(t.amount), 0)
            FROM transactions t
            JOIN accounts a
            ON a.account_number = t.sender_account
            WHERE a.user_id = ?
            AND t.transaction_type = 'Withdraw'
            """,
            (user_id,)
        ).fetchone()[0]

        return {
            "total_accounts": total_accounts,
            "total_balance": total_balance,
            "total_deposits": total_deposits,
            "total_withdrawals": total_withdrawals
        }

    finally:
        connection.close()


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

        connection.execute(
            """
            DELETE FROM transactions
            WHERE sender_account = ?
            OR receiver_account = ?
            """,
            (account_number, account_number)
        )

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


# REGISTER NORMAL USER
def register_user(full_name, email, password):
    connection = get_connection()

    try:
        password_hash = generate_password_hash(password)

        connection.execute(
            """
            INSERT INTO users
            (username, full_name, email, password_hash, role)
            VALUES (?, ?, ?, ?, 'user')
            """,
            (email, full_name, email, password_hash)
        )

        connection.commit()
        return True

    except (sqlite3.IntegrityError, turso_serverless.IntegrityError):
        return False

    finally:
        connection.close()


# CREATE ADMIN USER
# Admin must be created separately, never through public registration.
def create_admin_user(full_name, email, password):
    connection = get_connection()

    try:
        password_hash = generate_password_hash(password)

        connection.execute(
            """
            INSERT INTO users
            (username, full_name, email, password_hash, role)
            VALUES (?, ?, ?, ?, 'admin')
            """,
            (email, full_name, email, password_hash)
        )

        connection.commit()
        return True

    except (sqlite3.IntegrityError, turso_serverless.IntegrityError):
        return False

    finally:
        connection.close()


# GET USER BY EMAIL
def get_user_by_email(email):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT * FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()
    finally:
        connection.close()


# CHECK WHETHER EMAIL EXISTS
def user_exists(email):
    connection = get_connection()

    try:
        user = connection.execute(
            """
            SELECT id FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

        return user is not None

    finally:
        connection.close()


# VERIFY USER LOGIN
def verify_user(email, password):
    connection = get_connection()

    try:
        user = connection.execute(
            """
            SELECT password_hash FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

        if user and check_password_hash(
            user["password_hash"], password
        ):
            return True

        return False

    finally:
        connection.close()
        # CREATE PASSWORD RESET TOKEN
def create_password_reset(user_id, token_hash, expires_at):
    connection = get_connection()

    try:
        connection.execute(
            """
            UPDATE password_resets
            SET used = 1
            WHERE user_id = ? AND used = 0
            """,
            (user_id,)
        )

        connection.execute(
            """
            INSERT INTO password_resets
            (user_id, token_hash, expires_at)
            VALUES (?, ?, ?)
            """,
            (user_id, token_hash, expires_at)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# GET PASSWORD RESET TOKEN
def get_password_reset(token_hash):
    connection = get_connection()

    try:
        return connection.execute(
            """
            SELECT *
            FROM password_resets
            WHERE token_hash = ? AND used = 0
            """,
            (token_hash,)
        ).fetchone()

    finally:
        connection.close()


# RESET USER PASSWORD
def reset_user_password(token_hash, new_password, current_time):
    connection = get_connection()

    try:
        connection.execute("BEGIN")

        reset_record = connection.execute(
            """
            SELECT user_id
            FROM password_resets
            WHERE token_hash = ?
            AND used = 0
            AND expires_at > ?
            """,
            (token_hash, current_time)
        ).fetchone()

        if reset_record is None:
            return False

        password_hash = generate_password_hash(new_password)

        connection.execute(
            """
            UPDATE users
            SET password_hash = ?
            WHERE id = ?
            """,
            (password_hash, reset_record["user_id"])
        )

        connection.execute(
            """
            UPDATE password_resets
            SET used = 1
            WHERE token_hash = ?
            """,
            (token_hash,)
        )

        connection.commit()
        return True

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()
