
class BankAccount:
    def __init__(self, name, account_number, balance):
        self.name = name
        self.account_number = account_number
        self.balance = balance


def transfer(sender, receiver, amount):
    if amount <= 0:
        return "Invalid transfer amount.", False

    if sender.balance < amount:
        return "Insufficient balance.", False

    sender.balance -= amount
    receiver.balance += amount

    return "Fund transfer successful!", True
