
import importlib.util
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import io

# Load original account.py
file_path = Path(__file__).resolve().parents[1] / "account.py"

spec = importlib.util.spec_from_file_location("account_module", file_path)
account_module = importlib.util.module_from_spec(spec)

with patch("builtins.input", side_effect=["1001", "Sadia"]):
    with redirect_stdout(io.StringIO()):
        spec.loader.exec_module(account_module)


# TC-01: Account creation
def test_account_creation():
    account = account_module.Account("1001", "Sadia")

    assert isinstance(account, account_module.Account)


# TC-02: Account number verification
def test_account_number():
    account = account_module.Account("1001", "Sadia")

    assert account.account_number == "1001"


# TC-03: Account holder name verification
def test_account_holder_name():
    account = account_module.Account("1001", "Sadia")

    assert account.name == "Sadia"


# TC-04: Initial balance verification
def test_initial_balance():
    account = account_module.Account("1001", "Sadia")

    assert account.balance == 0


# TC-05: Display account details
def test_display_account():
    account = account_module.Account("1001", "Sadia", 5000)

    output = io.StringIO()

    with redirect_stdout(output):
        account.display_account()

    assert "1001" in output.getvalue()
    assert "Sadia" in output.getvalue()
    assert "5000" in output.getvalue()
