# bank.py
import mysql.connector
from mysql.connector import Error
import getpass
import sys
from decimal import Decimal, ROUND_DOWN

# === CONFIG: change these to match your MySQL setup ===
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  # or use getpass to prompt
    'database': 'bank_system'
}
# ======================================================

def connect():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        return conn
    except Error as e:
        print("Error connecting to MySQL:", e)
        sys.exit(1)

def create_account(name, email, initial_deposit=0.0):
    conn = connect()
    try:
        cur = conn.cursor()
        # create account
        cur.execute("INSERT INTO accounts (name, email, balance) VALUES (%s, %s, %s)",
                    (name, email, Decimal(initial_deposit).quantize(Decimal('0.01'))))
        account_id = cur.lastrowid
        # log initial deposit if > 0
        if Decimal(initial_deposit) > 0:
            cur.execute(
                "INSERT INTO transactions (account_id, type, amount, balance_after, note) VALUES (%s,%s,%s,%s,%s)",
                (account_id, 'DEPOSIT', Decimal(initial_deposit).quantize(Decimal('0.01')),
                 Decimal(initial_deposit).quantize(Decimal('0.01')), 'Initial deposit')
            )
        conn.commit()
        print(f"Account created. Account ID: {account_id}")
    except Error as e:
        conn.rollback()
        print("Error creating account:", e)
    finally:
        cur.close()
        conn.close()

def get_account(account_id):
    conn = connect()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM accounts WHERE account_id=%s", (account_id,))
        row = cur.fetchone()
        return row
    finally:
        cur.close()
        conn.close()

def deposit(account_id, amount, note=None):
    if amount <= 0:
        print("Deposit amount must be positive.")
        return
    conn = connect()
    try:
        cur = conn.cursor()
        # fetch balance FOR UPDATE to avoid race conditions (requires InnoDB)
        cur.execute("SELECT balance FROM accounts WHERE account_id=%s FOR UPDATE", (account_id,))
        row = cur.fetchone()
        if not row:
            print("Account not found.")
            return
        old_balance = Decimal(row[0])
        new_balance = (old_balance + Decimal(amount)).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
        cur.execute("UPDATE accounts SET balance=%s WHERE account_id=%s", (new_balance, account_id))
        cur.execute("INSERT INTO transactions (account_id, type, amount, balance_after, note) VALUES (%s,%s,%s,%s,%s)",
                    (account_id, 'DEPOSIT', Decimal(amount).quantize(Decimal('0.01')), new_balance, note))
        conn.commit()
        print(f"Deposited {amount:.2f}. New balance: {new_balance:.2f}")
    except Error as e:
        conn.rollback()
        print("Error during deposit:", e)
    finally:
        cur.close()
        conn.close()

def withdraw(account_id, amount, note=None):
    if amount <= 0:
        print("Withdrawal amount must be positive.")
        return
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT balance FROM accounts WHERE account_id=%s FOR UPDATE", (account_id,))
        row = cur.fetchone()
        if not row:
            print("Account not found.")
            return
        old_balance = Decimal(row[0])
        if old_balance < Decimal(amount):
            print("Insufficient funds.")
            return
        new_balance = (old_balance - Decimal(amount)).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
        cur.execute("UPDATE accounts SET balance=%s WHERE account_id=%s", (new_balance, account_id))
        cur.execute("INSERT INTO transactions (account_id, type, amount, balance_after, note) VALUES (%s,%s,%s,%s,%s)",
                    (account_id, 'WITHDRAW', Decimal(amount).quantize(Decimal('0.01')), new_balance, note))
        conn.commit()
        print(f"Withdrew {amount:.2f}. New balance: {new_balance:.2f}")
    except Error as e:
        conn.rollback()
        print("Error during withdrawal:", e)
    finally:
        cur.close()
        conn.close()

def view_balance(account_id):
    acc = get_account(account_id)
    if acc:
        print(f"Account ID: {acc['account_id']}")
        print(f"Name: {acc['name']}")
        print(f"Balance: {Decimal(acc['balance']).quantize(Decimal('0.01')):.2f}")
    else:
        print("Account not found.")

def transaction_history(account_id, limit=50):
    conn = connect()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT txn_id, type, amount, balance_after, note, txn_time
            FROM transactions
            WHERE account_id=%s
            ORDER BY txn_time DESC
            LIMIT %s
        """, (account_id, limit))
        rows = cur.fetchall()
        if not rows:
            print("No transactions found.")
            return
        print(f"Last {len(rows)} transactions for account {account_id}:")
        for r in rows:
            print(f"{r['txn_time']} | {r['type']:8} | {Decimal(r['amount']).quantize(Decimal('0.01')):10} | "
                  f"Balance after: {Decimal(r['balance_after']).quantize(Decimal('0.01')):10} | {r['note']}")
    finally:
        cur.close()
        conn.close()

def list_accounts():
    conn = connect()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT account_id, name, email, balance, created_at FROM accounts ORDER BY account_id")
        rows = cur.fetchall()
        if not rows:
            print("No accounts.")
            return
        for r in rows:
            print(f"ID:{r['account_id']} | {r['name']} | {r['email']} | Balance:{Decimal(r['balance']).quantize(Decimal('0.01'))} | Created:{r['created_at']}")
    finally:
        cur.close()
        conn.close()

def prompt_float(prompt_text):
    while True:
        try:
            v = Decimal(input(prompt_text).strip())
            return float(v)
        except Exception:
            print("Please enter a valid number (e.g. 1000.50)")

def main_menu():
    menu = """
==== SIMPLE BANKING SYSTEM ====
1. Create account
2. Deposit
3. Withdraw
4. View balance
5. Transaction history
6. List accounts
7. Exit
Choose an option: """
    while True:
        choice = input(menu).strip()
        if choice == '1':
            name = input("Full name: ").strip()
            email = input("Email (optional): ").strip() or None
            initial = prompt_float("Initial deposit amount (0 for none): ")
            create_account(name, email, initial)
        elif choice == '2':
            aid = int(input("Account ID: ").strip())
            amt = prompt_float("Amount to deposit: ")
            note = input("Note (optional): ").strip() or None
            deposit(aid, amt, note)
        elif choice == '3':
            aid = int(input("Account ID: ").strip())
            amt = prompt_float("Amount to withdraw: ")
            note = input("Note (optional): ").strip() or None
            withdraw(aid, amt, note)
        elif choice == '4':
            aid = int(input("Account ID: ").strip())
            view_balance(aid)
        elif choice == '5':
            aid = int(input("Account ID: ").strip())
            n = input("How many recent transactions to show (default 50): ").strip()
            n = int(n) if n else 50
            transaction_history(aid, n)
        elif choice == '6':
            list_accounts()
        elif choice == '7':
            print("Goodbye.")
            break
        else:
            print("Invalid choice. Try again.")

if __name__ == "__main__":
    # Optionally prompt for DB password at runtime instead of hardcoding:
    if DB_CONFIG.get('password') == 'your_mysql_password':
        # prompt user to set actual password if placeholder left
        DB_CONFIG['password'] = getpass.getpass("MySQL password for user %s: " % DB_CONFIG['user'])
    main_menu()
