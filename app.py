import sqlite3
from flask import Flask, render_template

app = Flask(__name__)
app.secret_key = 'dev-baseline-secret-key'
DATABASE = 'database.db'

def init_db():
    conn = sqlite3.connect(DATABASE)
    with open('schema.sql', 'r') as f:
        conn.executescript(f.read())
    conn.close()

@app.route('/')
def home():
    return render_template('index.html')

if __name__ == '__main__':
    init_db()
    app.run(debug=True)