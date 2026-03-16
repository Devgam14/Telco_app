# services/user_services.py  |  Developer: Nonso

from prettytable import PrettyTable             # third-party module that prints neat tables in the terminal
from database.db import get_db                  # database connection
from auth.auth_service import hash_password, verify_password  # password hashing and verification
from core.session import get_current_user       # session management - tells us who is logged in
from utils.display import print_success, print_error          # terminal message display
from utils.helpers import get_timestamp, generate_transaction_id, format_currency  # timestamps, transaction IDs, currency formatting


# ── Fetch and display the logged-in user's balance ──
def get_account_balance():
    user = get_current_user()   # get who is currently logged in
    if not user:
        print_error("Not logged in.")
        return None             # stop the function if no one is logged in

    db = get_db()
    record = db(db.users.id == user["id"]).select().first()  # find this user in the database
    print(f"\n  Balance: {format_currency(record.balance)}\n")  # display balance e.g ₦250.00
    return record.balance


# Show the user's phone number, status, balance, and join date
def view_profile():
    user = get_current_user()
    if not user:
        print_error("Not logged in.")
        return None

    db = get_db()
    record = db(db.users.id == user["id"]).select().first()

    # print each profile field on its own line
    print(f"\n  Phone   : {record.phone_number}")
    print(f"  Status  : {record.status.upper()}")   # .upper() makes it all caps e.g ACTIVE
    print(f"  Balance : {format_currency(record.balance)}")
    print(f"  Joined  : {str(record.created_at)[:10]}\n")  # [:10] trims to just the date e.g 2024-01-15

    return {                             # return the data as a dictionary in case other functions need it
        "phone_number": record.phone_number,
        "status": record.status,
        "balance": record.balance,
        "created_at": record.created_at,
    }


# Verify old password, then hash and save the new one
def change_password():
    user = get_current_user()
    if not user:
        print_error("Not logged in.")
        return

    db = get_db()
    record = db(db.users.id == user["id"]).select().first()

    old_pw = input("  Current password: ").strip()  # .strip() removes any accidental spaces
    if not verify_password(old_pw, record.password_hash, record.salt):  # check old password is correct
        print_error("Wrong password.")
        return  # stop here if wrong - don't let them change anything

    new_pw = input("  New password: ").strip()
    confirm = input("  Confirm password: ").strip()

    if new_pw != confirm:               # both entries must match
        print_error("Passwords don't match.")
        return
    if len(new_pw) < 6:                 # enforce minimum length
        print_error("Password must be at least 6 characters.")
        return

    new_hash, new_salt = hash_password(new_pw)  # scramble the password before saving - never store plain text
    db(db.users.id == record.id).update(password_hash=new_hash, salt=new_salt)  # update the database record
    db.commit()                         # commit saves the changes permanently
    print_success("Password updated.")


# ── Show a combined table of all calls, SMS, and data used ──
def view_usage_history():
    user = get_current_user()
    if not user:
        print_error("Not logged in.")
        return []

    db = get_db()
    rows = []   # empty list - we will fill this with records from all three tables

    # loop through call records and add each one to rows
    for c in db(db.call_logs.caller == user["id"]).select():
        rows.append(["Call", f"To: {c.receiver}", format_currency(c.cost), f"{c.duration}s", str(c.timestamp)[:19]])

    # loop through SMS records
    for s in db(db.sms_logs.sender == user["id"]).select():
        rows.append(["SMS", f"To: {s.receiver}", format_currency(s.cost), "-", str(s.timestamp)[:19]])

    # loop through data bundle records
    for b in db(db.data_purchases.user_id == user["id"]).select():
        rows.append(["Data", f"{b.data_mb} MB", format_currency(b.cost), "-", str(b.purchased_at)[:19]])

    if not rows:
        print("  No usage history yet.\n")
        return []

    rows.sort(key=lambda r: r[4], reverse=True)  # sort by timestamp - newest first

    table = PrettyTable(["Type", "Details", "Cost", "Duration", "Timestamp"])
    table.align = "l"   # align all columns to the left
    for r in rows:
        table.add_row(r)

    print("\n  Usage History\n")
    print(table)
    return rows


# ── Show all money credits and debits for the user ──
def view_transaction_history():
    user = get_current_user()
    if not user:
        print_error("Not logged in.")
        return []

    db = get_db()
    # orderby=~db.transactions.timestamp means newest first (~ reverses the order)
    records = db(db.transactions.user_id == user["id"]).select(orderby=~db.transactions.timestamp)

    if not records:
        print("  No transactions yet.\n")
        return []

    table = PrettyTable(["TXN ID", "Type", "Amount", "Timestamp"])
    table.align = "l"
    results = []

    for txn in records:
        table.add_row([txn.transaction_id, txn.txn_type, format_currency(txn.amount), str(txn.timestamp)[:19]])
        results.append({"transaction_id": txn.transaction_id, "txn_type": txn.txn_type, "amount": txn.amount})

    print("\n  Transaction History\n")
    print(table)
    return results


# ── Subtract cost from user's balance — raises an error if funds are insufficient ──
def deduct_balance(user_id, amount):
    if amount <= 0:
        raise ValueError("Amount must be greater than 0.")  # raise stops the function and reports the problem

    db = get_db()
    record = db(db.users.id == user_id).select().first()

    if not record:
        raise LookupError(f"User {user_id} not found.")
    if record.balance < amount:
        raise ValueError(f"Insufficient balance. Have {format_currency(record.balance)}, need {format_currency(amount)}.")

    # subtract the amount and save
    db(db.users.id == user_id).update(balance=record.balance - amount)
    db.commit()
    return True  # return True so the calling function knows it succeeded


# ── Write a transaction record to the database with type and timestamp ──
def log_transaction(user_id, txn_type, amount):
    db = get_db()
    txn_id = generate_transaction_id()  # creates a unique ID like "A3F9B2" for this transaction

    db.transactions.insert(
        user_id=user_id,
        transaction_id=txn_id,
        txn_type=txn_type,      # what kind of transaction: "CALL", "SMS", "DATA", or "RECHARGE"
        amount=amount,
        timestamp=get_timestamp(),  # records the exact time it happened
    )
    db.commit()
    return txn_id   # return the ID so the caller can reference it if needed

pass

pass
