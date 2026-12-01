
class Account:
    def __init__(self, account_number, name, balance=0):
        self.account_number = account_number
        self.name = name
        self.balance = balance

    def display_account(self):
        return {
            "account_number": self.account_number,
            "name": self.name,
            "balance": self.balance
        }
