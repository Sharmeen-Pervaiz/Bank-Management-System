
import getpass
from database import create_admin_user, get_user_by_email, initialize_database


def main():
    initialize_database()

    print("===== MyBank Admin Setup =====")

    full_name = input("Enter Admin Full Name: ").strip()
    email = input("Enter Admin Email: ").strip().lower()
    password = getpass.getpass("Enter Admin Password: ")
    confirm_password = getpass.getpass("Confirm Admin Password: ")

    if not full_name or not email or not password:
        print("All fields are required.")
        return

    if password != confirm_password:
        print("Passwords do not match.")
        return

    if len(password) < 8:
        print("Password must be at least 8 characters.")
        return

    if get_user_by_email(email):
        print("This email is already registered.")
        return

    if create_admin_user(full_name, email, password):
        print("\nAdmin account created successfully!")
    else:
        print("\nAdmin account could not be created.")


if __name__ == "__main__":
    main()
