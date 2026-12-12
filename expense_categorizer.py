import re
import pandas as pd


"""
expense_categorizer.py
Rule-based expense categorisation for SpendWise AI.

Only rows whose flow == "expense" are categorised. Income, interest, internal
moves, transfers to your own name and reversals are never treated as expenses.
(A reversal is netted against the payment it cancelled, so the totals still agree.)

How a row is categorised (first rule that applies wins)
  0. USER_RULES            - your own overrides (edit the dictionary below)
  1. Payment type          - Airtime / Mobile Data -> Utilities, Stamp Duty -> Bank Charges
  2. Cash agents           - "POS Transfer-<name>" -> Cash Withdrawals
  3. Merchant / word match - bakery, pharmacy, school, Spotify, Uber ... (see RULES)
  4. Who was paid          - an individual -> Transfers and Savings
                             a business whose trade is not stated -> Uncategorized
  5. Anything else         - Uncategorized (we never guess)

Every row also gets a 'category_basis' column saying WHY, so results can be audited.
"""

UNCATEGORIZED = "Uncategorized"

CATEGORIES = [
    "Food & Groceries", "Transportation", "Shopping", "Subscriptions", "Utilities",
    "Entertainment", "Healthcare", "Education", "Transfers and Savings",
    # extra categories that this statement clearly needs:
    "Cash Withdrawals", "Bank Charges & Fees", "Gifts & Donations",
    UNCATEGORIZED,
]

# ------------------------------------------------------------------ 0. your own rules
# "text to look for (lower case)": "Category".  Checked before everything else.
# Example: {"monimoonlight": "Food & Groceries", "oyedeji merit": "Shopping"}
USER_RULES = {}

# ------------------------------------------------------------------ 3. keyword rules
# words : generic nouns, safe to look for anywhere (also inside a recipient's name)
# brands: company names; only used for card/merchant payments or business recipients,
#         so a person called e.g. "JUMIA FLORENCE DIKE" is not mistaken for the shop.
# (regex fragments, matched case-insensitively at the START of a word)
_RULES = [
    ("Subscriptions", dict(
        words=[r"subscription", r"premium plan"],
        brands=[r"spotify", r"netflix", r"youtube", r"apple\.com", r"apple music", r"itunes",
                r"icloud", r"google ?(?:play|one|storage)", r"dstv", r"gotv", r"star ?times",
                r"showmax", r"prime video", r"amazon prime", r"canva", r"chatgpt", r"openai",
                r"anthropic", r"claude\.ai", r"adobe", r"microsoft", r"office ?365", r"github",
                r"notion", r"audiomack", r"boomplay", r"deezer", r"tidal", r"disney", r"dropbox",
                r"nord ?vpn", r"express ?vpn", r"patreon", r"zoom"])),
    ("Healthcare", dict(
        words=[r"pharm", r"chemist", r"\w*medic", r"clinic", r"hospital", r"health", r"diagnostic",
               r"dental", r"dentist", r"optical", r"optician", r"laborator", r"drug ?store",
               r"maternity", r"physio", r"therapy", r"scan cent"],
        brands=[r"medplus", r"healthplus", r"hmo\b", r"reliance health", r"mecure"])),
    ("Education", dict(
        words=[r"school", r"tuition", r"universit", r"college", r"polytechnic", r"academy",
               r"institute", r"book ?shop", r"book ?store", r"textbook", r"stationer", r"tutor",
               r"lesson", r"e-?learning", r"library"],
        brands=[r"waec", r"neco\b", r"jamb", r"nabteb", r"udemy", r"coursera", r"skillshare"])),
    ("Utilities", dict(
        words=[r"airtime", r"mobile data", r"data (?:bundle|plan)", r"electricity", r"prepaid meter",
               r"water (?:bill|board)", r"waste", r"internet", r"wi-?fi", r"fibre", r"cooking gas"],
        brands=[r"ikedc", r"ekedc", r"eedc", r"aedc", r"kedco", r"ibedc", r"phed", r"nepa\b", r"phcn",
                r"spectranet", r"smile ?comm", r"ipnx", r"mtn\b", r"glo\b", r"airtel", r"9mobile",
                r"lawma"])),
    ("Transportation", dict(
        words=[r"taxi", r"cab\b", r"bus\b", r"transport", r"motor ?park", r"fuel", r"petrol",
               r"diesel", r"filling station", r"toll\b", r"parking", r"airline", r"flight",
               r"airport", r"okada", r"keke", r"tricycle", r"mechanic", r"vulcani", r"tyre", r"tire\b"],
        brands=[r"uber", r"bolt\b", r"in ?drive", r"brt\b", r"total ?energies", r"oando", r"conoil",
                r"mobil\b", r"nnpc", r"mrs oil", r"ardova", r"rubis", r"air peace", r"arik",
                r"ibom air", r"peace mass", r"gig ?logistics", r"abc transport"])),
    ("Entertainment", dict(
        words=[r"cinema", r"film ?house", r"concert", r"festival", r"night ?club", r"lounge",
               r"casino", r"lotto", r"lottery", r"arcade", r"bowling", r"amusement", r"theme park",
               r"karaoke", r"tickets?\b", r"gaming", r"games?\b"],
        brands=[r"silverbird", r"genesis cinema", r"bet9ja", r"sportybet", r"1xbet", r"betking",
                r"nairabet", r"melbet", r"betway", r"22bet", r"playstation", r"xbox", r"steam",
                r"epic games", r"nintendo", r"baba ijebu"])),
    ("Food & Groceries", dict(
        words=[r"restaurant", r"eatery", r"kitchen", r"bakery", r"bakers?\b", r"caf[eé]", r"coffee",
               r"pizza", r"chicken", r"shawarma", r"burger", r"bukka?\b", r"suya", r"foods?\b",
               r"supermarket", r"grocer", r"provision", r"foodstuff", r"fruit", r"vegetable",
               r"butcher", r"canteen", r"cafeteria", r"snack", r"pastr", r"ice ?cream", r"juice",
               r"smoothie", r"grill", r"barbecue", r"bbq", r"catering",
               r"lunch", r"dinner", r"breakfast"],
        brands=[r"kfc", r"domino", r"mr\.? ?biggs", r"sweet sensation", r"chicken republic",
                r"tantalizers", r"item ?7", r"chowdeck", r"glovo", r"jumia food", r"foodcourt",
                r"shoprite", r"spar\b", r"ebeano", r"justrite", r"cold stone"])),
    ("Shopping", dict(
        words=[r"boutique", r"fashion", r"wears?\b", r"clothing", r"clothes", r"tailor", r"shoes?\b",
               r"sneaker", r"jewel", r"cosmetic", r"perfume", r"wigs?\b", r"mall\b", r"plaza",
               r"market\b", r"stores?\b", r"varieties", r"variety", r"gadget", r"electronics",
               r"appliance", r"furniture", r"hardware", r"retail", r"wholesale", r"emporium", r"outlet"],
        brands=[r"jumia", r"konga", r"aliexpress", r"amazon", r"temu", r"shein", r"ebay", r"etsy",
                r"slot\b", r"computer village"])),
    ("Gifts & Donations", dict(
        words=[r"mosque", r"church", r"ministr", r"parish", r"cathedral", r"chapel", r"tithe",
               r"donation", r"zakat", r"sadaqa", r"orphanage", r"mission\b"],
        brands=[])),
    ("Transfers and Savings", dict(
        words=[r"savings?\b", r"thrift", r"cooperative", r"mutual fund", r"treasury", r"fixed deposit"],
        brands=[r"piggyvest", r"cowrywise", r"risevest", r"bamboo", r"trove", r"chaka", r"esusu"])),
]

# card / bank charges (type rule, checked first)
_CHARGES = re.compile(r"\b(?:stamp duty|sms (?:alert|charge)|vat\b|maintenance (?:fee|charge)|"
                      r"card (?:maintenance|fee|issuance|replacement)|transfer fee|transaction fee|"
                      r"processing fee|bank charge|commission|levy|service charge)", re.I)
_CASH = re.compile(r"\b(?:pos transfer|pos -|atm\b|cash (?:withdrawal|out))", re.I)
_PROCESSORS = re.compile(r"^(?:interswitch|paystack|flutterwave|remita|quickteller|monnify|"
                         r"paga|nibss)", re.I)

# words that show the recipient is a business rather than a person
_BUSINESS = re.compile(r"\b(?:limited|ltd|enterprises?|ventures?|stores?|resources|services|global|"
                       r"biz|business|concepts?|nig(?:eria)?|international|intl|solutions|"
                       r"technolog\w*|tech|company|co\b|sons|trading|investments?|communications|"
                       r"multi|industries|logistics|agency|bureau|centre|center|hub|plc)\b|&", re.I)

_COMPILED = [(cat, re.compile(r"\b(?:" + "|".join(r["words"]) + r")", re.I) if r["words"] else None,
              re.compile(r"\b(?:" + "|".join(r["brands"]) + r")", re.I) if r["brands"] else None)
             for cat, r in _RULES]


# ------------------------------------------------------------------ helpers
def _split(desc):
    """Break a description into its parts."""
    parts = [p.strip() for p in desc.split("|")]
    head = parts[0]
    info = {"kind": "other", "name": head, "text": desc, "bank": ""}
    if head.startswith("Transfer to "):
        note = " | ".join(p for p in parts[3:])
        info.update(kind="transfer", name=head[len("Transfer to "):].strip(),
                    bank=parts[1] if len(parts) > 1 else "", note=note)
        info["text"] = f'{info["name"]} {note}'
    elif head.startswith(("Airtime", "Mobile Data")):
        info["kind"] = "airtime_data"
    elif head.startswith("OPay Card Payment"):
        info.update(kind="card", name=" ".join(parts[1:]), text=" ".join(parts[1:]))
    return info


def _keyword(text, allow_brands):
    for cat, words, brands in _COMPILED:
        if words is not None:
            m = words.search(text)
            if m:
                return cat, f"keyword '{m.group(0).strip().lower()}'"
        if allow_brands and brands is not None:
            m = brands.search(text)
            if m:
                return cat, f"merchant '{m.group(0).strip().lower()}'"
    return None


def classify_description(desc):
    """Return (category, basis) for one expense description."""
    low = desc.lower()
    for fragment, cat in USER_RULES.items():
        if fragment.lower() in low:
            return cat, f"your rule '{fragment}'"

    info = _split(desc)

    # 1. payment type
    if info["kind"] == "airtime_data":
        return "Utilities", "airtime / mobile data"
    if _CHARGES.search(info["name"]) or _CHARGES.search(desc):
        return "Bank Charges & Fees", "bank charge"

    # 2. cash agents
    if _CASH.search(info["name"]) or _CASH.search(desc):
        return "Cash Withdrawals", "POS / cash agent"

    # 3. merchant / word match
    is_business = bool(_BUSINESS.search(info["name"]))
    if info["kind"] == "card":
        hit = _keyword(info["text"], allow_brands=True)
        return hit if hit else (UNCATEGORIZED, "card merchant not recognised")
    if info["kind"] == "transfer":
        hit = _keyword(info["text"], allow_brands=is_business)
        if hit:
            return hit
        # 4. who was paid
        if is_business:
            return UNCATEGORIZED, "business recipient, trade not stated"
        return "Transfers and Savings", "transfer to an individual"

    if _PROCESSORS.search(info["name"]):
        hit = _keyword(info["text"].replace(info["name"], ""), allow_brands=True)
        return hit if hit else (UNCATEGORIZED, "payment processor, merchant not shown")
    hit = _keyword(desc, allow_brands=True)
    return hit if hit else (UNCATEGORIZED, "no matching rule")


# ------------------------------------------------------------------ main entry points
def categorize(df, refund_window_days=30):
    """
    Adds three columns to a copy of df:
      category        only for flow == 'expense' (blank for everything else)
      category_basis  why that category was chosen
      net_expense     debit minus any reversal that cancelled it (0 for non-expenses)
    """
    out = df.copy()
    out["datetime"] = pd.to_datetime(out["datetime"])
    out["category"], out["category_basis"] = "", ""
    out["net_expense"] = 0.0

    is_exp = out["flow"] == "expense"
    cats = out.loc[is_exp, "description"].map(classify_description)
    out.loc[is_exp, "category"] = [c for c, _ in cats]
    out.loc[is_exp, "category_basis"] = [b for _, b in cats]
    out.loc[is_exp, "net_expense"] = out.loc[is_exp, "debit"]

    # net each reversal against the payment it cancelled (same amount, shortly before)
    window = pd.Timedelta(days=refund_window_days)
    for idx in out.index[out["flow"] == "reversal"]:
        amount, when = out.at[idx, "credit"], out.at[idx, "datetime"]
        cand = out[is_exp & (out["net_expense"] >= amount) & (out["debit"] == amount)
                   & (out["datetime"] <= when) & (when - out["datetime"] <= window)]
        if len(cand):
            out.at[cand.index[-1], "net_expense"] -= amount
            out.at[cand.index[-1], "category_basis"] += " (payment later reversed)"

    # show category right after the description
    new = ["category", "category_basis", "net_expense"]
    cols = [c for c in out.columns if c not in new]
    pos = cols.index("description") + 1
    return out[cols[:pos] + ["category", "category_basis"] + cols[pos:] + ["net_expense"]]


def total_expenses(df):
    """The headline expense figure: debits of real expenses minus all reversals."""
    return round(df.loc[df["flow"] == "expense", "debit"].sum()
                 - df.loc[df["flow"] == "reversal", "credit"].sum(), 2)


def category_summary(df):
    """
    Spending per category, highest first. Reversals that could not be matched to a
    payment appear as their own negative line so the table always adds up to
    total_expenses(df).
    """
    exp = df[df["flow"] == "expense"]
    summary = (exp.groupby("category")
               .agg(amount=("net_expense", "sum"), transactions=("debit", "size"))
               .reset_index())
    unmatched = round(df.loc[df["flow"] == "reversal", "credit"].sum()
                      - (exp["debit"].sum() - exp["net_expense"].sum()), 2)
    summary = summary.sort_values("amount", ascending=False).reset_index(drop=True)
    if abs(unmatched) > 0.005:
        summary.loc[len(summary)] = ["Unmatched refunds", -unmatched, 0]
    total = summary["amount"].sum()
    summary["share_%"] = (summary["amount"] / total * 100).round(1) if total else 0.0
    summary["amount"] = summary["amount"].round(2)
    return summary