import os
from dotenv import load_dotenv
from google import genai
import time

load_dotenv()

client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY")
)


def generate_financial_insights(financial_data):
    prompt = f"""
    You are SpendWise AI, an intelligent personal finance analyst.

    Analyse the following bank statement information:

    {financial_data}

    Provide your analysis under these headings:

    1. FINANCIAL OVERVIEW
    Summarise total income, total outflows and net cash flow.

    2. SPENDING BEHAVIOUR
    Identify the largest outflow categories and notable patterns.
    Distinguish actual consumption from transfers and cash withdrawals.

    3. AREAS OF CONCERN
    Highlight unusual patterns, unclear transactions and areas
    that deserve attention.

    4. SAVING OPPORTUNITIES
    Identify realistic opportunities to save money based only
    on the available evidence.

    5. THREE PRACTICAL RECOMMENDATIONS
    Give three specific and actionable recommendations.

    6. OVERALL FINANCIAL ASSESSMENT
    Give a balanced assessment of the available financial information.

    IMPORTANT FINANCIAL RULES:

    - Total debits should be described as total outflows, not
      automatically as money consumed.
    - Transfers are not automatically expenses or savings.
    - Cash withdrawals are not automatically money spent.
    - Do not assume transfers to individuals are personal expenses.
    - Distinguish recorded expenses from uncertain outflows.
    - Never claim that a transfer represents wealth accumulation
      unless the data confirms it.
    - Never invent transactions, figures or financial information.
    - Acknowledge uncertainty where necessary.
    - Do not make definitive claims about financial health
      based on a single bank statement.
    - Avoid generic motivational advice.

    Your analysis must be accurate, practical and easy to understand.
    """

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt
            )

            return response.text

        except Exception as e:
            if "503" in str(e) and attempt < 2:
                time.sleep(5 * (attempt + 1))
            else:
                raise