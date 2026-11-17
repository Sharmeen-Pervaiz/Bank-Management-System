def deposit(current_balance, amount):
    """
    Deposits a specified amount into the account.
    Validates that the deposit amount is greater than zero.
    """
    if amount <= 0:
        raise ValueError("Deposit amount must be greater than zero.")
    
    return current_balance + amount