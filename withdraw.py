def withdraw(balance, amount):
    if amount <= 0:
        return "Invalid amount", balance
    if amount > balance:
        return "Insufficient funds", balance
    new_balance = balance - amount
    return "Withdrawal successful", new_balance

current_balance = 1000
amount_to_withdraw = 1200
result_message, new_balance = withdraw(current_balance, amount_to_withdraw)
print(result_message)
print("New Balance:", new_balance)