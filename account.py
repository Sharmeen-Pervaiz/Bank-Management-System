class Account:
    def __init__(self, account_number, name, balance=0):
        self.account_number = account_number
        self.name = name
        self.balance = balance

    def display_account(self):
        print("\n--- Account Details ---")
        print("Account Number:", self.account_number)
        print("Account Holder:", self.name)
        print("Balance:", self.balance)


# Account Module
print("=== Bank Account Module ===")

account_number = input("Enter Account Number: ")
name = input("Enter Account Holder Name: ")

account = Account(account_number, name)

print("\nAccount created successfully!")
account.display_account()