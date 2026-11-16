class BankAccount:
    def __init__(self, name, account_number, balance):
        self.name = name
        self.account_number = account_number
        self.balance = balance


def transfer(sender, receiver, amount):
    if amount <= 0:
        print("Invalid transfer amount.")
        return

    if sender.balance < amount:
        print("Insufficient balance.")
        return

    sender.balance -= amount
    receiver.balance += amount

    print("\nFund transfer successful!")
    print(f"Transferred: {amount}")
    print(f"{sender.name} new balance: {sender.balance}")
    print(f"{receiver.name} new balance: {receiver.balance}")


# Create two bank accounts
sender = BankAccount("Sadia", "1001", 5000)
receiver = BankAccount("Ali", "1002", 3000)

print("===== FUND TRANSFER =====")

print(f"Sender: {sender.name}")
print(f"Sender Balance: {sender.balance}")

print(f"\nReceiver: {receiver.name}")
print(f"Receiver Balance: {receiver.balance}")

amount = float(input("\nEnter amount to transfer: "))

transfer(sender, receiver, amount)