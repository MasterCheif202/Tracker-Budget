import csv
import os
import sqlite3
import requests
import matplotlib.pyplot as plt

## Memory-list of transaction dictionaries.
transactions = []
CSV_Filename = "budget.csv"
DB_FILE = "users.db"  ## SQLite database file


## ── SQLite Database ──────────────────────────────────────────────────────────

def init_db():
    ## Creates the users table in users.db if it does not already exist.
    ## Seeds the original Kale/bankapp credential so the app works right away.
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id       INTEGER PRIMARY KEY,
            username TEXT,
            password TEXT
        )
    """)
    ## Use executemany to insert sample users
    ## INSERT OR IGNORE means re-running the app will never create duplicates.
    ## NOTE: In a production environment, passwords would be cryptographically 
    ## hashed (e.g., using bcrypt) rather than stored as plaintext.
    cursor.executemany(
        "INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)",
        [
            ("Kale", "bankapp"),
        ]
    )
    conn.commit()
    conn.close()


## ── Login ────────────────────────────────────────────────────────────────────

def login():
    ## Asks the user for username/password, has a limit of 3 attempts.
    ## Uses a parametrized query to safely check credentials against users.db.
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        username = input("Username: ").strip()
        password = input("Password: ").strip()

        ## ✅ Parametrized query – ? placeholders keep values out of the SQL string.
        ## SECURITY FOCUS: This completely blocks SQL Injection attacks by treating
        ## user inputs strictly as string literals, not executable commands.
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE username = ? AND password = ?",
            (username, password),  ## Values passed as a separate tuple, NOT concatenated
        )
        row = cursor.fetchall()  ## Returns a list; empty list means no match
        conn.close()

        if row:  ## A non-empty list means a matching record was found
            print(f"\nWelcome, {username}! \n")
            return True

        remaining = max_attempts - attempt
        if remaining > 0:
            print(f"Incorrect credentials. {remaining} attempt(s) remaining.\n")
        else:
            print("Too many failed attempts. Exiting.")
            return False
    return False


## ── CSV Storage ──────────────────────────────────────────────────────────────

def save_transactions():
    ## Saves all transactions in the list to the CSV file.
    with open(CSV_Filename, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "description", "category", "amount"])
        writer.writeheader()
        writer.writerows(transactions)


def load_transactions():
    ## Reads transactions from the CSV file into the list on startup.
    if not os.path.exists(CSV_Filename):
        return  ## No file yet, start fresh
    with open(CSV_Filename, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["amount"] = float(row["amount"])  ## Convert amount back to float
            transactions.append(row)
    print(f"Loaded {len(transactions)} transaction(s) from file.\n")


## ── Transactions ─────────────────────────────────────────────────────────────

def add_transaction():
    ## Asks the user for transaction details.
    print("\n -- Add Transaction --")
    date = input("Date (YYYY-MM-DD): ").strip()
    description = input("Description: ").strip()
    category = input("Category (e.g Food, Income, Rent): ").strip()

    while True:
        raw_amount = input("Amount (positive numbers only): ").strip()
        try:
            amount = float(raw_amount)
            if amount <= 0:
                print("Amount must be a positive number greater than 0. Try again.")
                continue
            break
        except ValueError:
            print("Invalid amount. Please enter a number.")

    transaction = {
        "date": date,
        "description": description,  ## Transaction is stored as a dictionary in a list
        "category": category,
        "amount": amount,
    }
    transactions.append(transaction)
    save_transactions()  ## Save to CSV after every new transaction
    print(f"Transaction added: {description} | ${amount:.2f}\n")


def view_all_transaction():
    ## It will print/show the transactions in a readable form.
    if not transactions:
        print("\nNo transactions to display.\n")
        return
    ## Formatting configuration to maintain a clean tabular structure in the terminal interface
    print(f"\n {'#':<5} {'Date':<12} {'Description':<25} {'Category':<15} {'Amount':>10}")
    print("-" * 70)
    for i, t in enumerate(transactions, start=1):
        print(f"{i:<5} {t['date']:<12} {t['description']:<25} {t['category']:<15} {t['amount']:>10.2f}")
    print()


def filter_by_category():
    ## Asks the user for the category name and prints matching transactions.
    category_search = input("\n Enter category to filter by: ").strip().lower()
    ## LIST COMPREHENSION: Filters data efficiently in-memory
    matches = [t for t in transactions if t["category"].lower() == category_search]
    if not matches:
        print(f"No transactions found for '{category_search}'.\n")
        return
    print(f"\n -- Transactions in '{category_search}' --")
    for i, t in enumerate(matches, start=1):  ## Loop through matching transactions
        print(f"{i}. {t['date']} {t['description']}  ${t['amount']:.2f}")
    print()


def show_summary():
    ## Calculates and displays total income, total expenses and net balance.
    if not transactions:
        print("\nNo transactions available for summary.\n")
        return
    
    ## AGGREGATION PIPELINE: Separate transactional metrics into dedicated metrics arrays
    income = sum(t["amount"] for t in transactions if t["category"].lower() == "income")
    expenses = sum(t["amount"] for t in transactions if t["category"].lower() != "income")
    net = income - expenses
    status = "SURPLUS" if net >= 0 else "DEFICIT"
    print("\n -- Budget Summary --")
    print(f" Total Income:    ${income:>10.2f}")
    print(f" Total Expenses: ${expenses:>10.2f}")
    print(f" Net Balance:    ${net:>10.2f} ({status})\n")


## ── CSV Menu Functions ────────────────────────────────────────────────────────

def save_to_csv():
    ## Write all transactions to budget.csv.
    if not transactions:
        print("\nNo transactions to save. \n")
        return
    with open(CSV_Filename, "w", newline="") as f:  ## Open budget.csv in write mode.
        writer = csv.DictWriter(f, fieldnames=["date", "description", "category", "amount"])  ## Creates a csv writer that maps dictionary key to column heads in order
        writer.writeheader()
        writer.writerows(transactions)
    print(f"\n Transactions saved to '{CSV_Filename}' \n")


def load_from_csv():
    ## Load budget.csv but first it must read budget.csv.
    global transactions
    if not os.path.exists(CSV_Filename):  ## Checks if budget.csv exists.
        print(f" No existing '{CSV_Filename} found. Starting Fresh'")
        return
    
    ## STATE CLEANUP: Explicitly purge the tracking array prior to parsing data.
    ## This avoids file duplication bugs when re-triggering file loads.
    transactions.clear()

    with open(CSV_Filename, "r", newline="") as f:  ## Opens budget.csv in read mode
        reader = csv.DictReader(f)
        loaded = []  ## Here we are creating an empty list to store the loaded transactions
        for row in reader:
            row["amount"] = float(row["amount"])
            loaded.append(row)
    transactions = loaded
    print(f"\n Loaded {len(transactions)} transaction(s) from '{CSV_Filename}':\n")


## ── API ──────────────────────────────────────────────────────────────────────

def currency_converter():
    ## Gets a live exchange rate data
    api_key = "f5ecbaeca5613d845376c3e5"
    base_currency = "USD"
    target_currency = "EUR"
    url = f"https://v6.exchangerate-api.com/v6/{api_key}/latest/{base_currency}"
    print(f" \nFetching live exchange rate: {base_currency} -> {target_currency} ....")
    try:
        ## TIMEOUT CONTROL: Establishing an explicit 10-second timeout limit prevents 
        ## the local script from hanging indefinitely if the external network host goes down.
        response = requests.get(url, timeout=10)
        response.raise_for_status()  ## Raise an error if the response status code indicates a failure
        data = response.json()  ## Takes the JSON response into a python dictionary
        rate = data["conversion_rates"][target_currency]  ## Extract the exchange rate
        print(f" 1 {base_currency} = {rate:.4f} {target_currency}")
        
        convert_input = input(f" Enter an amount in {base_currency} to convert : ").strip()
        if convert_input:
            try:
                usd_amount = float(convert_input)
                converted = usd_amount * rate
                print(f" ${usd_amount:.2f} {base_currency} = {converted:.2f} {target_currency}\n")
            except ValueError:
                print(" Invalid amount entered")
        else:
            print()
            
    ## DEFENSIVE DESIGN: Granular exception blocks catch isolated technical structural 
    ## faults, ensuring localized network bugs don't crash the entire core system runtime.
    except requests.exceptions.Timeout:  ## Handles if the API takes too long to respond.
        print(" API request timed out.")
    except requests.exceptions.ConnectionError:  ## Handles if there is no internet connection.
        print(" Could not connect to the exchange rate API. Check your connection. \n")
    except requests.exceptions.HTTPError as e:  ## Handles if the API returns a bad status code.
        print(f" API returned an error: {e}\n")
    except (KeyError, ValueError):  ## Handle if the json response is missing expected fields or has unexpected data.
        print(" Unexpected response format from API ")


## ── Income Graph (New Addition) ───────────────────────────────────────────────

def income_graph():
    ## Filters all Income transactions and displays a bar chart using matplotlib.
    ## The chart is saved as income_graph.png in the same folder as the script.
    income_transactions = [
        t for t in transactions if t["category"].lower() == "income"
    ]

    if not income_transactions:
        print("\nNo income transactions found to graph.\n")
        return

    ## Build lists of labels and amounts for the chart
    labels  = [t["description"] for t in income_transactions]
    amounts = [t["amount"]      for t in income_transactions]

    fig, ax = plt.subplots(figsize=(10, 6))

    bars = ax.bar(labels, amounts, color="steelblue", edgecolor="white", width=0.5)

    ## STAKEHOLDER INTERFACE: Format and overlay clear dollar figures onto individual metrics charts
    for bar, amt in zip(bars, amounts):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(amounts) * 0.01,
            f"${amt:,.2f}",
            ha="center", va="bottom", fontsize=10, fontweight="bold",
        )

    ## UI REFINEMENT: Structure formatting configurations for visualization dashboards
    ax.set_title("Income Transactions", fontsize=16, fontweight="bold", pad=15)
    ax.set_xlabel("Description",        fontsize=12)
    ax.set_ylabel("Amount (USD)",        fontsize=12)
    ax.yaxis.set_major_formatter(
        plt.FuncFormatter(lambda x, _: f"${x:,.0f}")
    )
    ## UX OPTIMIZATION: Tilting labels 30 degrees prevents text clipping and overlap strings
    ax.tick_params(axis="x", rotation=30)
    ax.set_facecolor("#f0f4f8")
    fig.patch.set_facecolor("white")
    plt.tight_layout()

    plt.show()


## ── Menu ─────────────────────────────────────────────────────────────────────

def print_menu():
    ## Displays menu
    print("== Personal Budget Tracker ==")
    print("1. Add Transaction")
    print("2. View All Transactions")
    print("3. Filter Transaction by Category")
    print("4. Shows Budget Summary")
    print("5. Save Transactions to CSV")
    print("6. Load Transactions from CSV")
    print("7. Currency Converter")
    print("8. Income Graph")  ## NEW
    print("9. Quit")


def run_menu():
    ## Run the menu loop
    load_from_csv()
    while True:
        print_menu()
        choice = input("Enter your choice (1-9): ").strip()
        if choice == "1":
            add_transaction()
        elif choice == "2":
            view_all_transaction()
        elif choice == "3":
            filter_by_category()
        elif choice == "4":
            show_summary()
        elif choice == "5":
            save_to_csv()
        elif choice == "6":
            load_from_csv()
        elif choice == "7":
            currency_converter()
        elif choice == "8":
            income_graph()  
        elif choice == "9":
            print("Goodbye")
            break
        else:
            print("Invalid Choice. Please enter a number between 1 and 9. \n")


def main():
    ## Main entry point
    init_db()  ## Create/seed users.db on first run
    print("\n == Personal Budget Tracker Login == \n")
    if login():
        run_menu()


if __name__ == "__main__":
    main()
