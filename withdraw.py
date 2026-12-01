
def withdraw(balance, amount):
    if amount <= 0:
        return "Invalid amount", balance

    if amount > balance:
        return "Insufficient funds", balance

    new_balance = balance - amount
    return "Withdrawal successful", new_balance
