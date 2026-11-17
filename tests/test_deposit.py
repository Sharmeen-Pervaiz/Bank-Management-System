
import pytest
from deposit import deposit


# TC-01: Successful deposit
def test_successful_deposit():
    result = deposit(5000, 2000)

    assert result == 7000


# TC-02: Small deposit
def test_small_deposit():
    result = deposit(5000, 500)

    assert result == 5500


# TC-03: Zero deposit
def test_zero_deposit():
    with pytest.raises(ValueError):
        deposit(5000, 0)


# TC-04: Negative deposit
def test_negative_deposit():
    with pytest.raises(ValueError):
        deposit(5000, -1000)


# TC-05: Large deposit
def test_large_deposit():
    result = deposit(5000, 100000)

    assert result == 105000
