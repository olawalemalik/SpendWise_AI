"""
statement_reader.py
Parser for OPay-style PDF statements (Wallet + Savings sections in one PDF).

Why line-by-line regex fails on these PDFs
------------------------------------------
Every description is a vertically centred cell, so one transaction can look like

    Transfer to ENIOLA KHADIJAT DARAMOLA | OPay |                  <- text ABOVE the numbers
    06 Oct 2026 10:27:04 06 Oct 2026 100.00 -- 0.00 Mobile 2610...   <- the numbers
    8148566927                                                     <- text BELOW the numbers

and descriptions can be 1 to 5 lines long (and even be cut by a page break).
Reading plain text lines cannot tell which lines belong to which transaction.

This parser uses word POSITIONS instead:
  1. numbers (time, amounts, channel, reference)  = words left/right of the Description column
  2. description words                            = words inside the Description column
  3. description lines are grouped into blocks, and each block is attached to the
     transaction row whose vertical position is closest to the block's centre.
"""
import re
import pdfplumber
import pandas as pd

# ---------------------------------------------------------------- patterns
AMT = r"(?:\d[\d,]*\.\d{2}|--|—|–)"          # 1,234.50  or the "--" placeholder

NUM_RE = re.compile(                           # the non-description cells of one row
    r"^(?P<trans_time>\d{2} [A-Za-z]{3} \d{4} \d{2}:\d{2}:\d{2}) "
    r"(?P<value_date>\d{2} [A-Za-z]{3} \d{4}) "
    r"(?P<debit>" + AMT + r") (?P<credit>" + AMT + r") "
    r"(?P<balance>\d[\d,]*\.\d{2}) "
    r"(?P<channel>[A-Za-z]+) (?P<reference>[A-Za-z0-9]+)$"
)
PERIOD_RE = re.compile(r"^(Wallet|Savings) Account Period")
HEADER_RE = re.compile(r"^Trans\. Time")
SUMMARY_RE = re.compile(r"^₦([\d,]+\.\d{2}) ₦([\d,]+\.\d{2}) (\d+)$")
NAME_RE = re.compile(r"^(?P<name>.+?) (?P<number>\d{10})$")

LINE_TOL = 1.5      # words whose 'top' differs by less than this are on the same line
BLOCK_GAP = 12.0    # bigger vertical gap between description lines = a new transaction
MAX_DIST = 7.0      # max distance between a block's centre and its transaction row


def _money(text):
    return 0.0 if text in ("--", "—", "–") else float(text.replace(",", ""))


# ---------------------------------------------------------------- geometry helpers
def _lines(words):
    """Group words into text lines -> [(top, text), ...] sorted top to bottom."""
    groups = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if groups and abs(w["top"] - groups[-1][0]) <= LINE_TOL:
            groups[-1][1].append(w)
        else:
            groups.append((w["top"], [w]))
    return [(top, " ".join(w["text"] for w in sorted(ws, key=lambda w: w["x0"])))
            for top, ws in groups]


def _blocks(desc_lines):
    """Split description lines into blocks (one block = one transaction's description)."""
    blocks = []
    for top, text in desc_lines:
        if blocks and top - blocks[-1]["last"] <= BLOCK_GAP:
            blocks[-1]["lines"].append(text)
            blocks[-1]["last"] = top
        else:
            blocks.append({"first": top, "last": top, "lines": [text]})
    return blocks


def _column_bounds(page):
    """x-range of the Description column, read from the column header."""
    x = {w["text"]: w["x0"] for w in page.extract_words()
         if w["text"] in ("Description", "Debit(₦)")}
    return x.get("Description", 164.0) - 3, x.get("Debit(₦)", 290.2) - 3


def _read_info(pdf):
    """Account holder + the totals printed above each section (used for checking)."""
    summaries, holder, pending, vals, prev = {}, None, None, [], ""
    for page in pdf.pages:
        for raw in (page.extract_text() or "").split("\n"):
            line = raw.strip()
            if holder is None and prev.startswith("Account Name"):
                m = NAME_RE.match(line)
                holder = m.group("name") if m else None
            prev = line
            p = PERIOD_RE.match(line)
            if p:
                pending, vals = p.group(1), []
            elif pending and SUMMARY_RE.match(line):
                vals.append(SUMMARY_RE.match(line).groups())
            elif pending and HEADER_RE.match(line):
                if len(vals) == 2:
                    (op, td, dc), (cl, tc, cc) = vals
                    summaries[pending] = dict(
                        opening=_money(op), closing=_money(cl),
                        total_debit=_money(td), total_credit=_money(tc),
                        debit_count=int(dc), credit_count=int(cc))
                pending = None
    return summaries, holder


def _regions(page, words, account):
    """
    Cut a page into regions that contain transaction rows.
    A page may hold the end of one account and the start of another (Wallet -> Savings),
    so we split at each 'Wallet/Savings Account Period' block and column header.
    Returns [(y_start, y_end, account, reaches_page_end), ...] and the account at page end.
    """
    events = []
    for w in words:
        if w["text"] == "Period:":
            acct = next((o["text"] for o in words
                         if abs(o["top"] - w["top"]) < 2 and o["text"] in ("Wallet", "Savings")), None)
            events.append((w["top"], "period", acct))
        elif w["text"] == "Trans." and w["x0"] < 80:
            events.append((w["top"], "header", None))
    events.sort(key=lambda e: e[0])

    regions, start, pending, in_rows = [], 0.0, None, account is not None
    for y, kind, acct in events:
        if kind == "period":
            if in_rows:
                regions.append((start, y - 1, account, False))
            in_rows, pending = False, acct
        else:
            account, in_rows, start = pending, True, y + 5
    if in_rows:
        regions.append((start, page.height + 1, account, True))
    return regions, account


# ---------------------------------------------------------------- parser
def parse_statement(pdf_file):
    """
    Returns (df, summaries, leftovers)
      df         one row per transaction (both accounts) incl. a 'flow' column
      summaries  totals printed on the statement, for checking
      leftovers  text that could not be attached to any transaction (should be ~empty)
    """
    rows, leftovers, carry, account = [], [], [], None

    with pdfplumber.open(pdf_file) as pdf:
        summaries, holder = _read_info(pdf)
        x_lo, x_hi = _column_bounds(pdf.pages[0])

        for page in pdf.pages:
            words = page.extract_words()
            regions, account = _regions(page, words, account)

            for i, (y0, y1, acct, to_page_end) in enumerate(regions):
                sel = [w for w in words if y0 <= w["top"] < y1]
                num_words = [w for w in sel if w["x0"] < x_lo or w["x0"] >= x_hi]
                desc_words = [w for w in sel if x_lo <= w["x0"] < x_hi]

                anchors = []
                for top, text in _lines(num_words):
                    m = NUM_RE.match(text)
                    if m:
                        anchors.append({**m.groupdict(), "account": acct, "y": top, "parts": []})

                if anchors and carry and i == 0:       # description started on the previous page
                    anchors[0]["parts"].extend(carry)
                carry = []

                for b in _blocks(_lines(desc_words)):
                    centre = (b["first"] + b["last"]) / 2
                    near = min(anchors, key=lambda a: abs(a["y"] - centre), default=None)
                    if near is not None and abs(near["y"] - centre) <= MAX_DIST:
                        near["parts"].extend(b["lines"])
                    elif anchors and b["first"] > anchors[-1]["y"] and to_page_end:
                        carry.extend(b["lines"])       # cut by the page break -> next page
                    else:
                        leftovers.extend(b["lines"])
                rows.extend(anchors)
    leftovers.extend(carry)

    df = pd.DataFrame([{
        "account": r["account"],
        "datetime": pd.to_datetime(r["trans_time"], format="%d %b %Y %H:%M:%S"),
        "value_date": pd.to_datetime(r["value_date"], format="%d %b %Y"),
        "description": re.sub(r"\s+", " ", " ".join(r["parts"])).strip(),
        "debit": _money(r["debit"]),
        "credit": _money(r["credit"]),
        "balance": _money(r["balance"]),
        "channel": r["channel"],
        "reference": r["reference"],
    } for r in rows])

    df["flow"] = [_flow(d, db, cr, holder) for d, db, cr in
                  zip(df["description"], df["debit"], df["credit"])]
    return df, summaries, leftovers


# ---------------------------------------------------------------- classification
def _flow(desc, debit, credit, holder):
    """
    internal      money moving between the Wallet and the OWealth savings pot
    own_transfer  transfer to the account holder's own name
    interest      OWealth interest
    reversal      refund of a reversed payment
    income        real money coming in
    expense       real money going out
    """
    if desc.startswith(("Withdrawal and Payment", "Auto-save to OWealth")):
        return "internal"
    if desc.startswith("OWealth Interest"):
        return "interest"
    if holder and desc.startswith(f"Transfer to {holder}"):
        return "own_transfer"
    if desc.startswith("Reversal"):
        return "reversal"
    if credit > 0 and debit == 0:
        return "income"
    return "expense"


def real_transactions(df):
    """Rows that are real income / spending (no internal shuffling between accounts)."""
    return df[df["flow"].isin(["income", "expense", "interest", "reversal"])].copy()


# ---------------------------------------------------------------- sanity checks
def reconcile(df, summaries):
    """Compare parsed counts/totals with the totals printed on the statement."""
    out = []
    for acct, s in summaries.items():
        sub = df[df["account"] == acct]
        checks = [
            ("debit count", int((sub["debit"] > 0).sum()), s["debit_count"]),
            ("credit count", int((sub["credit"] > 0).sum()), s["credit_count"]),
            ("total debit", round(sub["debit"].sum(), 2), s["total_debit"]),
            ("total credit", round(sub["credit"].sum(), 2), s["total_credit"]),
        ]
        for name, got, want in checks:
            out.append({"account": acct, "check": name, "parsed": got,
                        "statement": want, "ok": abs(got - want) < 0.005})
    return pd.DataFrame(out)