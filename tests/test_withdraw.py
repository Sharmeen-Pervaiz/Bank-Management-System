
from withdraw import withdraw


# TC-01: Successful withdrawal
def test_successful_withdrawal():
    message, new_balance = withdraw(1000, 500)

    assert message == "Withdrawal successful"
    assert new_balance == 500


# TC-02: Insufficient funds
def test_insufficient_funds():
    message, new_balance = withdraw(1000, 1200)

    assert message == "Insufficient funds"
    assert new_balance == 1000


# TC-03: Zero withdrawal
def test_zero_withdrawal():
    message, new_balance = withdraw(1000, 0)

    assert message == "Invalid amount"
    assert new_balance == 1000


# TC-04: Negative withdrawal
def test_negative_withdrawal():
    message, new_balance = withdraw(1000, -200)

    assert message == "Invalid amount"
    assert new_balance == 1000


# TC-05: Full balance withdrawal
def test_full_balance_withdrawal():
    message, new_balance = withdraw(1000, 1000)

    assert message == "Withdrawal successful"
    assert new_balance == 0
