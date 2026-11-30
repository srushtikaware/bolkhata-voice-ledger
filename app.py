import os
import re
import sqlite3
from datetime import datetime
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bolkhata.db")

SEED_CUSTOMERS = [
    ("Ramesh Sharma", "+91 98201 11001", 420.0),
    ("Ramesh Patil", "+91 98201 11002", 260.0),
    ("Suresh Deshmukh", "+91 98201 11003", 420.0),
    ("Meena Kulkarni", "+91 98201 11004", 150.0),
    ("Anita Joshi", "+91 98201 11005", 0.0),
    ("Vijay Pawar", "+91 98201 11006", 540.0),
    ("Priya Nair", "+91 98201 11007", 95.0),
    ("Karthik Iyer", "+91 98201 11008", 310.0),
    ("Sunita Verma", "+91 98201 11009", 0.0),
    ("Imran Shaikh", "+91 98201 11010", 180.0),
]

INDIAN_NUMBER_IDIOMS = [
    (r"\bsaade\s+paanch\s+sau\b", 550),
    (r"\bsaade\s+char\s+sau\b|\bsaade\s+chaar\s+sau\b", 450),
    (r"\bsaade\s+teen\s+sau\b", 350),
    (r"\bpaune\s+paanch\s+sau\b", 475),
    (r"\bpaune\s+char\s+sau\b|\bpaune\s+chaar\s+sau\b", 375),
    (r"\bpaune\s+teen\s+sau\b", 275),
    (r"\bpaune\s+do\s+sau\b", 175),
    (r"\bsawa\s+teen\s+sau\b", 325),
    (r"\bsawa\s+do\s+sau\b", 225),
    (r"\bsawa\s+sau\b", 125),
    (r"\bdhai\s+sau\b|\badhai\s+sau\b", 250),
    (r"\bdedh\s+sau\b|\bdidh\s+she\b", 150),
    (r"\bek\s+hazar\b|\bek\s+hazaar\b", 1000),
    (r"\bpaanch\s+sau\b|\bpach\s+she\b", 500),
    (r"\bchar\s+sau\b|\bchaar\s+sau\b", 400),
    (r"\bteen\s+sau\b|\btin\s+she\b", 300),
    (r"\bdo\s+sau\b|\bdon\s+she\b", 200),
    (r"\bek\s+sau\b|\bshambhar\b|\bsau\b", 100),
    (r"\bpachas\b|\bpannas\b", 50),
    (r"\btees\b|\btis\b", 30),
    (r"\bbees\b|\bvis\b", 20),
]

PHONETIC_NORMALIZATION = {
    "atta": "aata",
    "dudh": "doodh",
    "udhar": "udhaar",
    "baki": "baaki",
    "rupay": "rupaye",
    "rupees": "rupaye",
    "rs": "rupaye",
    "kilo": "kg",
    "kilogram": "kg",
    "litre": "L",
    "liter": "L",
    "aadha": "0.5",
    "ardha": "0.5",
    "ek pav": "250g",
    "paav": "250g",
}

ITEM_KEYWORDS = [
    "aata", "doodh", "tel", "oil", "sugar", "shakkar", "chawal", "rice",
    "dal", "daal", "bread", "pav", "butter", "chai", "tea", "soap", "sabun",
    "biscuit", "namak", "salt", "pyaz", "onion", "aloo", "potato", "tamatar",
    "tomato", "paneer", "dahi", "curd", "jeera", "masala", "eggs", "ande"
]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 0
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            customer_name TEXT NOT NULL,
            tx_type TEXT NOT NULL,
            amount REAL NOT NULL,
            items TEXT DEFAULT '',
            raw_transcript TEXT DEFAULT '',
            receipt_text TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute("SELECT COUNT(*) AS cnt FROM customers")
    if cur.fetchone()["cnt"] == 0:
        cur.executemany(
            "INSERT INTO customers (name, phone, balance) VALUES (?, ?, ?)",
            SEED_CUSTOMERS,
        )
        now = datetime.now().strftime("%I:%M %p")
        cur.execute(
            """
            INSERT INTO transactions
            (customer_id, customer_name, tx_type, amount, items, raw_transcript, receipt_text, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                3,
                "Suresh Deshmukh",
                "udhaar",
                120.0,
                "1 kg chawal, 1 packet namak",
                "Suresh Deshmukh ke 120 rupaye udhaar likh do, 1 kilo chawal aur namak",
                build_receipt("Suresh Deshmukh", "udhaar", 120.0, "1 kg chawal, 1 packet namak", 420.0),
                now,
            ),
        )
    conn.commit()
    conn.close()


def build_receipt(customer_name, tx_type, amount, items, new_balance):
    amt_str = f"Rs. {int(amount) if float(amount).is_integer() else round(amount, 2)}"
    bal_str = f"Rs. {int(new_balance) if float(new_balance).is_integer() else round(new_balance, 2)}"
    label = "Udhaar Added" if tx_type == "udhaar" else ("Payment Received" if tx_type == "payment" else "Cash Sale")
    item_line = f"\nItems: {items}" if items else ""
    bal_line = f"\nUpdated Balance: {bal_str}" if tx_type != "cash" else ""
    return (
        f"BolKhata Digital Receipt\n"
        f"Customer: {customer_name}\n"
        f"Entry: {label} - {amt_str}"
        f"{item_line}"
        f"{bal_line}\n"
        f"Time: {datetime.now().strftime('%d %b %Y, %I:%M %p')}\n"
        f"Thank you for shopping with us!"
    )


def normalize_text(text):
    cleaned = text.strip().lower()
    cleaned = re.sub(r"[₹,]", " ", cleaned)
    for src, dst in PHONETIC_NORMALIZATION.items():
        cleaned = re.sub(rf"\b{re.escape(src)}\b", dst, cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_amount(text):
    for pattern, value in INDIAN_NUMBER_IDIOMS:
        if re.search(pattern, text):
            return float(value)
    nums = re.findall(r"\b(\d+(?:\.\d{1,2})?)\b", text)
    if nums:
        # Prefer numbers near currency words if multiple numbers exist
        currency_match = re.search(r"\b(\d+(?:\.\d{1,2})?)\s*(?:rupaye|rs|rupaya|rupee|udhaar|cash|jama)\b", text)
        if currency_match:
            return float(currency_match.group(1))
        for n in nums:
            val = float(n)
            if val >= 5:
                return val
        return float(nums[0])
    return None


def extract_items(text):
    found = []
    for item in ITEM_KEYWORDS:
        if re.search(rf"\b{re.escape(item)}\b", text):
            qty_match = re.search(
                rf"(\b\d+(?:\.\d+)?\s*(?:kg|g|L|packet|pack)?\s+{re.escape(item)}\b)",
                text,
            )
            found.append(qty_match.group(1).strip() if qty_match else item)
    return ", ".join(dict.fromkeys(found))


def match_customers(text, customers):
    exact = []
    partial = []
    for c in customers:
        full = c["name"].lower()
        parts = full.split()
        if full in text:
            exact.append(c)
        elif any(re.search(rf"\b{re.escape(p)}\b", text) for p in parts):
            partial.append(c)
    return exact if exact else partial


def detect_intent(text):
    if any(k in text for k in ["galat", "undo", "pichla hata", "hata do", "cancel last", "chukla", "delete last"]):
        return "undo"
    if any(k in text for k in ["total", "hisab", "hisaab", "summary", "kitna hua", "kiti jhala", "aaj ka"]):
        return "summary"
    if any(k in text for k in ["jama", "paid", "diya", "diye", "dile", "payment", "vasool", "clear"]):
        return "payment"
    if any(k in text for k in ["cash", "nagad", "rokda", "rokh"]):
        return "cash"
    if any(k in text for k in ["udhaar", "baaki", "khata", "likh", "credit", "add", "liha"]):
        return "udhaar"
    return "udhaar"


def get_totals(conn):
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM transactions WHERE tx_type = 'udhaar'")
    udhaar = cur.fetchone()["s"]
    cur.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM transactions WHERE tx_type IN ('cash', 'payment')")
    cash = cur.fetchone()["s"]
    return {"today_udhaar": round(udhaar, 2), "cash_collected": round(cash, 2)}


def commit_transaction(conn, customer_id, customer_name, tx_type, amount, items, raw_transcript):
    cur = conn.cursor()
    new_balance = 0.0
    if customer_id is not None:
        cur.execute("SELECT balance FROM customers WHERE id = ?", (customer_id,))
        row = cur.fetchone()
        current_bal = row["balance"] if row else 0.0
        if tx_type == "udhaar":
            new_balance = current_bal + amount
        elif tx_type == "payment":
            new_balance = max(0.0, current_bal - amount)
        else:
            new_balance = current_bal
        cur.execute("UPDATE customers SET balance = ? WHERE id = ?", (new_balance, customer_id))

    receipt = build_receipt(customer_name, tx_type, amount, items, new_balance)
    now = datetime.now().strftime("%I:%M %p")
    cur.execute(
        """
        INSERT INTO transactions
        (customer_id, customer_name, tx_type, amount, items, raw_transcript, receipt_text, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (customer_id, customer_name, tx_type, amount, items, raw_transcript, receipt, now),
    )
    conn.commit()
    amt_int = int(amount) if float(amount).is_integer() else round(amount, 2)
    bal_int = int(new_balance) if float(new_balance).is_integer() else round(new_balance, 2)

    if tx_type == "udhaar":
        spoken = f"{customer_name}, {amt_int} rupaye udhaar add ho gaye."
    elif tx_type == "payment":
        spoken = f"{customer_name} ke {amt_int} rupaye jama ho gaye, ab baaki {bal_int} rupaye hain."
    else:
        spoken = f"{amt_int} rupaye cash sale add ho gaya."

    return {
        "status": "saved",
        "spoken_reply": spoken,
        "receipt_text": receipt,
        "totals": get_totals(conn),
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/state", methods=["GET"])
def api_state():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, name, phone, balance FROM customers ORDER BY name ASC")
    customers = [dict(r) for r in cur.fetchall()]
    cur.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT 30")
    transactions = [dict(r) for r in cur.fetchall()]
    totals = get_totals(conn)
    conn.close()
    cloud_key_set = bool(os.getenv("WISPR_API_KEY") or os.getenv("OPENAI_API_KEY"))
    return jsonify(
        {
            "customers": customers,
            "transactions": transactions,
            "totals": totals,
            "cloud_key_set": cloud_key_set,
        }
    )


@app.route("/api/voice", methods=["POST"])
def api_voice():
    data = request.get_json(force=True) or {}
    raw = (data.get("transcript") or "").strip()
    confidence = float(data.get("confidence", 0.95))

    if len(raw) < 3:
        return jsonify(
            {
                "status": "noise",
                "spoken_reply": "Aawaz saaf nahi aayi, firse boliye.",
                "message": "Didn't catch that. Background noise or clipped audio detected.",
            }
        )

    cleaned = normalize_text(raw)
    intent = detect_intent(cleaned)
    conn = get_db()

    if intent == "undo":
        result = perform_undo(conn)
        conn.close()
        return jsonify(result)

    if intent == "summary":
        totals = get_totals(conn)
        u = int(totals["today_udhaar"])
        c = int(totals["cash_collected"])
        conn.close()
        return jsonify(
            {
                "status": "summary",
                "spoken_reply": f"Aaj total {u} rupaye udhaar aur {c} rupaye cash hua hai.",
                "totals": totals,
            }
        )

    amount = extract_amount(cleaned)
    items = extract_items(cleaned)
    cur = conn.cursor()
    cur.execute("SELECT id, name, phone, balance FROM customers")
    customers = [dict(r) for r in cur.fetchall()]
    matches = match_customers(cleaned, customers)

    if amount is None:
        conn.close()
        return jsonify(
            {
                "status": "noise",
                "spoken_reply": "Amount samajh nahi aaya, firse boliye.",
                "message": "Could not detect a rupee amount. Try saying the amount clearly.",
            }
        )

    if intent == "cash":
        if confidence < 0.8:
            conn.close()
            return jsonify(
                {
                    "status": "confirm",
                    "spoken_reply": f"Kya {int(amount)} rupaye cash sale likhna hai?",
                    "pending": {
                        "customer_id": None,
                        "customer_name": "Walk-in Cash Customer",
                        "tx_type": "cash",
                        "amount": amount,
                        "items": items,
                        "raw_transcript": raw,
                    },
                }
            )
        res = commit_transaction(conn, None, "Walk-in Cash Customer", "cash", amount, items, raw)
        conn.close()
        return jsonify(res)

    if len(matches) > 1:
        names = " ya ".join([m["name"] for m in matches[:2]])
        conn.close()
        return jsonify(
            {
                "status": "disambiguate",
                "spoken_reply": f"{names}?",
                "candidates": matches[:3],
                "pending": {
                    "tx_type": intent,
                    "amount": amount,
                    "items": items,
                    "raw_transcript": raw,
                },
            }
        )

    if len(matches) == 1:
        cust = matches[0]
        cust_id, cust_name = cust["id"], cust["name"]
    else:
        cust_id, cust_name = None, "Walk-in Customer"

    if confidence < 0.8:
        action_word = "udhaar likhna" if intent == "udhaar" else "jama karna"
        conn.close()
        return jsonify(
            {
                "status": "confirm",
                "spoken_reply": f"Kya {cust_name} ke {int(amount)} rupaye {action_word} hai?",
                "pending": {
                    "customer_id": cust_id,
                    "customer_name": cust_name,
                    "tx_type": intent,
                    "amount": amount,
                    "items": items,
                    "raw_transcript": raw,
                },
            }
        )

    res = commit_transaction(conn, cust_id, cust_name, intent, amount, items, raw)
    conn.close()
    return jsonify(res)


@app.route("/api/confirm", methods=["POST"])
def api_confirm():
    data = request.get_json(force=True) or {}
    conn = get_db()
    res = commit_transaction(
        conn,
        data.get("customer_id"),
        data.get("customer_name", "Walk-in Customer"),
        data.get("tx_type", "udhaar"),
        float(data.get("amount", 0)),
        data.get("items", ""),
        data.get("raw_transcript", ""),
    )
    conn.close()
    return jsonify(res)


def perform_undo(conn):
    cur = conn.cursor()
    cur.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT 1")
    last = cur.fetchone()
    if not last:
        return {"status": "empty", "spoken_reply": "Hatane ke liye koi entry nahi hai."}
    if last["customer_id"] is not None:
        cur.execute("SELECT balance FROM customers WHERE id = ?", (last["customer_id"],))
        row = cur.fetchone()
        if row:
            bal = row["balance"]
            if last["tx_type"] == "udhaar":
                bal = max(0.0, bal - last["amount"])
            elif last["tx_type"] == "payment":
                bal = bal + last["amount"]
            cur.execute("UPDATE customers SET balance = ? WHERE id = ?", (bal, last["customer_id"]))
    cur.execute("DELETE FROM transactions WHERE id = ?", (last["id"],))
    conn.commit()
    return {
        "status": "undone",
        "spoken_reply": f"Pichli entry hata di gayi: {last['customer_name']}, {int(last['amount'])} rupaye.",
        "totals": get_totals(conn),
    }


@app.route("/api/undo", methods=["POST"])
def api_undo():
    conn = get_db()
    res = perform_undo(conn)
    conn.close()
    return jsonify(res)


init_db()

if __name__ == "__main__":
    port = int(os.getenv("PORT", 3000))
    app.run(host="0.0.0.0", port=port, debug=False)
