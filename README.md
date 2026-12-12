# 💰 SpendWise AI

**An AI-powered personal finance and bank statement analyser built with Python, Streamlit and Google Gemini.**

SpendWise AI helps users understand their financial activity by converting bank statements into structured financial summaries, spending categories and AI-generated insights.

## Features

- **PDF Bank Statement Upload:** Upload bank statements for automatic transaction extraction.
- **Transaction Reconciliation:** Compare extracted transactions against statement totals.
- **Automatic Categorisation:** Group expenses into meaningful spending categories.
- **Manual Category Correction:** Review and correct automatically assigned categories.
- **Financial Overview:** View total income, total outflows and net cash flow.
- **Spending Visualisation:** Explore spending distribution and income-versus-outflow charts.
- **AI Financial Insights:** Use Google Gemini to analyse financial patterns and identify potential saving opportunities.
- **CSV Export:** Download extracted transactions for further analysis.

## Technology Stack

- Python
- Streamlit
- Pandas
- Matplotlib
- PDFPlumber
- Google Gemini API
- Python-dotenv

## Project Structure

```text
SpendWise-AI/
│
├── app.py
├── ai_insights.py
├── statement_reader.py
├── expense_categorizer.py
├── requirements.txt
├── .gitignore
├── .env
└── data/
```

## Installation

1. Clone the repository:

```bash
git clone YOUR_REPOSITORY_URL
```

2. Navigate into the project directory:

```bash
cd SpendWise-AI
```

3. Create and activate a virtual environment:

```bash
python -m venv .venv
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

5. Create a `.env` file in the project root and add your Gemini API key:

```env
GEMINI_API_KEY=your_api_key_here
```

6. Run the application:

```bash
streamlit run app.py
```

## How It Works

1. Upload a supported bank statement in PDF format.
2. SpendWise AI extracts and reconciles the transactions.
3. Transactions are automatically categorised.
4. Review and correct expense categories where necessary.
5. Explore financial summaries and visualisations.
6. Generate AI-powered financial insights.
7. Download transaction data as a CSV file.

## Privacy and Security

- API credentials should be stored in environment variables.
- Never upload your `.env` file or API keys to GitHub.
- Bank statement data is sensitive. Use caution when sharing financial information with external AI services.

## Current Limitations

- Transaction categorisation may require manual correction.
- Transfers and cash withdrawals cannot automatically be interpreted as personal consumption.
- AI-generated insights depend on the quality and completeness of extracted data.
- The application currently supports PDF bank statement uploads.

## Future Improvements

- Persistent user-defined transaction categories.
- Improved transaction search and filtering.
- More advanced financial dashboards.
- Additional bank statement formats.
- Downloadable AI-generated financial reports.

## Author

Developed as a personal finance technology project using Python and AI.