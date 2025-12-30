import os
import boto3
import psycopg2
from flask import Flask, request, redirect

app = Flask(__name__)

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

# ---------------------------
# SSM Parameter Helper
# ---------------------------
def get_param(name: str, decrypt: bool = False) -> str:
    ssm = boto3.client("ssm", region_name=AWS_REGION)
    return ssm.get_parameter(
        Name=name,
        WithDecryption=decrypt
    )["Parameter"]["Value"]

# ---------------------------
# Database Connection
# ---------------------------
def get_db_connection():
    return psycopg2.connect(
        host=get_param("/assetvault/db/host"),
        dbname=get_param("/assetvault/db/name"),
        user=get_param("/assetvault/db/user"),
        password=get_param("/assetvault/db/password", decrypt=True),
        sslmode="require"
    )

# ---------------------------
# Initialize Database
# ---------------------------
def init_db():
    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS assets (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    asset_type TEXT NOT NULL,
                    ip_address TEXT,
                    status TEXT DEFAULT 'active'
                );
            """)
        conn.commit()

# ---------------------------
# Routes
# ---------------------------
@app.get("/health")
def health():
    return "ok", 200

@app.get("/")
def index():
    init_db()

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, name, asset_type, ip_address, status
                FROM assets
                ORDER BY id DESC;
            """)
            rows = cur.fetchall()

    table_rows = ""
    for r in rows:
        table_rows += f"""
        <tr>
            <td>{r[0]}</td>
            <td>{r[1]}</td>
            <td>{r[2]}</td>
            <td>{r[3] or ''}</td>
            <td>{r[4]}</td>
        </tr>
        """

    return f"""
    <h1>AssetVault</h1>

    <form method="POST" action="/add">
        <input name="name" placeholder="Asset Name" required />
        <input name="asset_type" placeholder="Type (camera, switch, server)" required />
        <input name="ip_address" placeholder="IP address (optional)" />
        <button type="submit">Add Asset</button>
    </form>

    <br/>

    <table border="1" cellpadding="6">
        <tr>
            <th>ID</th>
            <th>Name</th>
            <th>Type</th>
            <th>IP</th>
            <th>Status</th>
        </tr>
        {table_rows}
    </table>
    """

@app.post("/add")
def add_asset():
    name = request.form.get("name")
    asset_type = request.form.get("asset_type")
    ip = request.form.get("ip_address")

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO assets (name, asset_type, ip_address) VALUES (%s, %s, %s);",
                (name, asset_type, ip)
            )
        conn.commit()

    return redirect("/")

# ---------------------------
# Entry Point
# ---------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
