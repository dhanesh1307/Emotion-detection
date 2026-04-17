from flask import Flask, render_template, request, redirect, session
import mysql.connector
import subprocess

app = Flask(__name__)
app.secret_key = "secret"

conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="root",
    database="emotion_db"
)
cursor = conn.cursor()

# ================= REGISTER =================
@app.route("/", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        role = request.form["role"]

        # 🔴 CHECK IF USER EXISTS
        cursor.execute("SELECT * FROM employees WHERE email=%s", (email,))
        existing = cursor.fetchone()

        if existing:
            return "User already exists! Try login."

        # ✅ INSERT NEW USER
        cursor.execute(
            "INSERT INTO employees (name, email, password, role) VALUES (%s, %s, %s, %s)",
            (name, email, password, role)
        )
        conn.commit()

        return redirect("/login")

    return render_template("register.html")


# ================= LOGIN =================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        cursor.execute(
            "SELECT * FROM employees WHERE email=%s AND password=%s",
            (email, password)
        )
        user = cursor.fetchone()

        if user:
            session["user_id"] = user[0]
            session["role"] = user[4]

            if user[4] == "manager":
                return redirect("/manager")
            else:
                return redirect("/employee")

        return "Invalid credentials!"

    return render_template("login.html")


# ================= EMPLOYEE =================
@app.route("/employee")
def employee():
    return render_template("employee.html")


@app.route("/start")
def start():
    user_id = session["user_id"]

    subprocess.Popen(["python", "emotion.py", str(user_id)])

    return "Emotion Tracking Started!"


# ================= MANAGER =================
@app.route("/manager")
def manager():
    query = """
    SELECT name, emotion, percentage
FROM (
    SELECT 
        e.name,
        el.emotion,
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY e.id) AS percentage,
        RANK() OVER (PARTITION BY e.id ORDER BY COUNT(*) DESC) as rnk
    FROM emotion_logs el
    JOIN employees e ON e.id = el.employee_id
    WHERE el.created_at >= NOW() - INTERVAL 1 HOUR
    GROUP BY e.id, el.emotion
) ranked
WHERE rnk = 1;
    """

    cursor.execute(query)
    data = cursor.fetchall()

    return render_template("manager.html", data=data)


app.run(debug=True)