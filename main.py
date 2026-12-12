
from google import genai
from dotenv import load_dotenv
import os
import matplotlib.pyplot as plt
import pandas


print("=" * 40)
print("     Spend Wise AI")
print("=" * 40)
print("=" * 40)
print("Type 'quit' to exit.")

load_dotenv()


client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
while True:
    text = input("Send your bank statement: ")
    data = pandas.read_csv("data/bank_sample_statement.csv")
    income_transactions = len(data[data["Credit"] > 0])

    total_income = data["Credit"].sum()
    total_expenses = data["Debit"].sum()
    net_cash_flow = total_income - total_expenses
    expense_transactions = (data[data["Debit"] > 0])
    category_expenses = expense_transactions.groupby("Category")["Debit"].sum()
    total_debit = category_expenses.sum()
    highest_category = category_expenses.idxmax()
    highest_amount = category_expenses.max()
    total_transaction = len(data)
    # number_of_debit_transaction = len("Debit")
    number_of_debit_transaction = len(data[data["Debit"] >0])
    number_of_credit_transaction = len(data[data["Credit"] > 0])

    average_transaction = total_expenses / number_of_debit_transaction

    print("=" * 20 + "MONTHLY FINANCIAL SUMMARY " + "=" * 20)
    print(f"Total income : N{total_income}")
    print(f"Total expenses : ₦{total_expenses:,.2f}")
    print(f"Net Cash Flow : N{net_cash_flow}")
    print("\n")

    print(f"Income Transactions : {income_transactions}")
    print(f"Expense Transactions : {len(expense_transactions)}")
    print("\n")
    print(f"Average Expenses  :  N{average_transaction}")
    print("=" * 65)


    def categorize_expenses(description):
        description = description.lower()
        if  "bolt" in description  or "uber" in description:
            return  "Transportation"
        elif "netflix" in description  or "spotify" in description:
            return "Subscription"
        elif  "chicken republic" in  description  or "food purchase" in description:
            return  "Food"
        elif  "shop rite" in  description  or "restaurant" in description:
            return  "Shopping"
        elif  "online transfer" in  description  or "salary" in description:
            return  "Income"
        elif "electricity bill" in description:
            return "Utilities"
        else:
            return "Uncategorized"

    data["Category"] = data["Description"].apply(categorize_expenses)


    print(data[["Description", "Category"]])


    category_percentage = (category_expenses / total_expenses * 100).round(2)
    print(category_percentage)
    df = category_expenses.to_frame(name="Amount_Spent")
    df["Percentage"] = category_percentage
    df = df.reset_index()
    plt.figure(figsize=(9, 6))

    plt.pie(
        df["Amount_Spent"],
        labels=df["Category"],
        autopct="%1.1f%%",
        startangle=90
    )
    plt.title("Monthly Spending Distribution")
    plt.show()
    plt.figure(figsize=(9, 6))

    plt.bar(
        df["Category"],
        df["Amount_Spent"]
    )

    plt.title("Spending by Category")
    plt.xlabel("Expense Categories")
    plt.ylabel("Amount Spent (₦)")

    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.show()

    plt.figure(figsize=(7, 5))

    plt.bar(
        ["Income", "Expenses"],
        [total_income, total_expenses]
    )

    plt.title("Income vs Expenses")
    plt.ylabel("Amount (₦)")

    plt.show()

    financial_data = df.to_string(index=False)
    prompt = f"""
    You are a personal finance assistant.

    Analyse the following financial data:

    {financial_data}

    Total income: ₦{total_income}
    Total expenses: ₦{total_expenses}
    Net cash flow: ₦{net_cash_flow}

    Provide:
    1. A summary of the user's spending.
    2. The biggest spending concern.
    3. Three practical ways to manage expenses better.
    4. An overall financial assessment.
    5. Do not make definitive claims about someone's financial health
    based on a single statement. Distinguish observations from assumptions.
    Do not invent missing financial information.
    """
    print(df)
    print(f"Highest Spending Category: {highest_category}")
    print(f"Amount Spent: ₦{highest_amount:,.2f}")
    ranking_expenses_highest = df.sort_values("Amount_Spent", ascending=False)
    print(ranking_expenses_highest)
    ranking_expenses_lowest = df.sort_values("Amount_Spent", ascending=True)
    print(ranking_expenses_lowest)
    highest_spending = ranking_expenses_highest.iloc[0]
    lowest_spending = ranking_expenses_lowest.iloc[0]

    print("\nFINANCIAL INSIGHTS")
    print("-" * 30)

    print(f"Highest spending: {highest_spending['Category']}")
    print(f"Amount: ₦{highest_spending['Amount_Spent']:,.2f}")
    print(f"Percentage: {highest_spending['Percentage']}%")

    print(f"\nLowest spending: {lowest_spending['Category']}")
    print(f"Amount: ₦{lowest_spending['Amount_Spent']:,.2f}")
    print(f"Percentage: {lowest_spending['Percentage']}%")
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt
    )

    print("\nSPENDWISE AI ANALYSIS")
    print("=" * 40)
    print(response.text)
    if text == "quit":
        print("Goodbye!")
        break