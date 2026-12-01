
import importlib.util

import importlib.util
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import io

# Load fund_transfer.py from project root
file_path = Path(__file__).resolve().parents[1] / "fund_transfer.py"

spec = importlib.util.spec_from_file_location("fund_transfer", file_path)
fund_transfer = importlib.util.module_from_spec(spec)

with patch("builtins.input", return_value="1000"):
    with redirect_stdout(io.StringIO()):
        spec.loader.exec_module(fund_transfer)


# Test Case 1: Fund transfer creation
def test_transfer_creation():
    sender = fund_transfer.BankAccount("Sadia", "1001", 5000)
    receiver = fund_transfer.BankAccount("Ali", "1002", 3000)

    assert sender.balance == 5000
    assert receiver.balance == 3000


# Test Case 2: Successful fund transfer
def test_successful_transfer():
    sender = fund_transfer.BankAccount("Sadia", "1001", 5000)
    receiver = fund_transfer.BankAccount("Ali", "1002", 3000)

    fund_transfer.transfer(sender, receiver, 1000)

    assert sender.balance == 4000
    assert receiver.balance == 4000


# Test Case 3: Insufficient balance
def test_insufficient_balance():
    sender = fund_transfer.BankAccount("Sadia", "1001", 5000)
    receiver = fund_transfer.BankAccount("Ali", "1002", 3000)

    fund_transfer.transfer(sender, receiver, 6000)

    assert sender.balance == 5000
    assert receiver.balance == 3000


# Test Case 4: Zero amount
def test_zero_amount():
    sender = fund_transfer.BankAccount("Sadia", "1001", 5000)
    receiver = fund_transfer.BankAccount("Ali", "1002", 3000)

    fund_transfer.transfer(sender, receiver, 0)

    assert sender.balance == 5000
    assert receiver.balance == 3000


# Test Case 5: Negative amount
def test_negative_amount():
    sender = fund_transfer.BankAccount("Sadia", "1001", 5000)
    receiver = fund_transfer.BankAccount("Ali", "1002", 3000)

    fund_transfer.transfer(sender, receiver, -500)

    assert sender.balance == 5000
    assert receiver.balance == 3000


# Test Case 6: Full balance transfer
def test_full_balance_transfer():
    sender = fund_transfer.BankAccount("Sadia", "1001", 5000)
    receiver = fund_transfer.BankAccount("Ali", "1002", 3000)

    fund_transfer.transfer(sender, receiver, 5000)

    assert sender.balance == 0
    assert receiver.balance == 8000
