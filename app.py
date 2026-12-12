import streamlit as st
import matplotlib.pyplot as plt
import pandas as pd
from ai_insights import generate_financial_insights
from statement_reader import parse_statement, reconcile, real_transactions
from expense_categorizer import categorize, category_summary



st.set_page_config(page_title="SpendWise AI", page_icon="💰", layout="wide")

st.title("💰 SpendWise AI")
st.subheader("Your Personal AI Expense Manager")
st.write("Upload your bank statement to analyse your finances.")
st.divider()

uploaded_file = st.file_uploader("Upload your bank statement", type=["pdf"])

if uploaded_file is not None:
    with st.spinner("Reading your statement..."):
        df, summaries, leftovers = parse_statement(uploaded_file)

    st.success(f"{len(df)} rows read from the PDF")

    # --- accuracy check: do our totals match the totals printed on the statement? ---
    check = reconcile(df, summaries)
    if check["ok"].all():
        st.success("✅ Parsed counts and totals match the statement exactly")
    else:
        st.error("⚠️ Some totals do not match the statement")
        st.dataframe(check)
    if leftovers:
        with st.expander(f"{len(leftovers)} text lines could not be attached to a transaction"):
            st.write(leftovers)



    # --- Categorise transactions ---

    df = categorize(df)
    real = real_transactions(df)
    income = real.loc[real["flow"].isin(["income", "interest"]), "credit"].sum()
    spent = (
            real.loc[real["flow"] == "expense", "debit"].sum()
             - real.loc[real["flow"] == "reversal", "credit"].sum()
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total income", f"₦{income:,.2f}")
    c2.metric("Total outflows", f"₦{spent:,.2f}")
    c3.metric("Net cash flow", f"₦{income - spent:,.2f}")
    c4.metric("Real transactions", len(real))

    st.subheader("Transactions")

    view = st.radio(
        "Show",
        ["Real income & spending", "Everything (incl. internal moves)"],
        horizontal=True
    )

    st.dataframe(
        real if view.startswith("Real") else df,
        use_container_width=True
    )

    # --- Manual transaction categorisation ---
    st.subheader("Review & Correct Expense Categories")

    expense_rows = df[df["flow"] == "expense"].copy()

    categories = [
        "Food & Groceries",
        "Transportation",
        "Shopping",
        "Subscriptions",
        "Utilities",
        "Entertainment",
        "Healthcare",
        "Education",
        "Transfers and Savings",
        "Cash Withdrawals",
        "Bank Charges & Fees",
        "Gifts & Donations",
        "Uncategorized"
    ]

    edited_expenses = st.data_editor(
        expense_rows[["description", "debit", "category"]],
        column_config={
            "description": st.column_config.TextColumn(
                "Transaction Description",
                disabled=True
            ),
            "debit": st.column_config.NumberColumn(
                "Amount (₦)",
                disabled=True,
                format="₦%.2f"
            ),
            "category": st.column_config.SelectboxColumn(
                "Category",
                options=categories,
                required=True
            )
        },
        disabled=["description", "debit"],
        use_container_width=True,
        key="expense_editor"
    )

    # Apply the user's corrections
    df.loc[edited_expenses.index, "category"] = edited_expenses["category"]

    st.success("Expense categories updated!")

    st.download_button(
        "Download all transactions (CSV)",
               df.to_csv(index=False).encode("utf-8"),
                "transactions.csv",
                "text/csv"
    )
    st.subheader("Expense Categories")

    expense_summary = category_summary(df)

    st.dataframe(expense_summary, use_container_width=True)

    # --- AI Financial Analysis ---

    st.divider()
    st.subheader("🤖 AI Financial Insights")

    expense_count = int((real["flow"] == "expense").sum())
    average_expense = spent / expense_count if expense_count else 0

    category_data = expense_summary.copy()

    financial_data = f"""
    FINANCIAL SUMMARY

    Total Income: ₦{income:,.2f}
    Total Outflows: ₦{spent:,.2f}
    Net Cash Flow: ₦{income - spent:,.2f}

    Number of Real Transactions: {len(real)}
    Number of Income Transactions: {
        int(real["flow"].isin(["income", "interest"]).sum())
    }
    Number of Expense Transactions: {expense_count}
    Average Outflow per Transaction: ₦{average_expense:,.2f}

    EXPENSE CATEGORY BREAKDOWN

    {category_data.to_string(index=False)}
    """

    if st.button("✨ Generate AI Financial Insights"):
        with st.spinner("Gemini is analysing your financial data..."):
            try:
                insights = generate_financial_insights(financial_data)
                st.markdown(insights)


            except Exception as e:

                st.error("Unable to generate financial insights.")

                with st.expander("Technical details"):

                    st.code(str(e))
    # Prepare category data for charts
    chart_data = category_data.copy()

    # Keep only positive amounts for the pie chart
    chart_data = chart_data[chart_data["amount"] > 0]

    st.subheader("Spending Distribution")

    fig, ax = plt.subplots(figsize=(10, 6))

    wedges, texts, autotexts = ax.pie(
        chart_data["amount"],
        labels=None,
        autopct=lambda p: f"{p:.1f}%" if p >= 3 else "",
        startangle=90,
        pctdistance=0.7
    )

    ax.legend(
        wedges,
        chart_data["category"],
        title="Expense Categories",
        loc="center left",
        bbox_to_anchor=(1, 0, 0.5, 1)
    )

    ax.axis("equal")
    fig.tight_layout()

    st.pyplot(fig)
    plt.close(fig)

    st.subheader("Income vs Expenses")

    cashflow_data = pd.DataFrame({
        "Type": ["Income", "Expenses"],
        "Amount": [income, spent]
    })

    st.bar_chart(
        cashflow_data,
        x="Type",
        y="Amount"
    )