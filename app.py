from flask import Flask, render_template, request, redirect, url_for
from database import get_connection
from datetime import datetime
import re
import os
from dotenv import load_dotenv
import google.generativeai as genai

app = Flask(__name__)

load_dotenv()
print("API KEY FOUND:", os.getenv("GEMINI_API_KEY"))

genai.configure(
    api_key=os.getenv("GEMINI_API_KEY")
)

model = genai.GenerativeModel("gemini-2.5-flash")

# ---------------- AI PREDICTION ----------------
# ---------------- AI PREDICTION ----------------
def predict_health(glucose, haemoglobin, cholesterol):

    prompt = f"""
    Analyze the following blood test results:

    Glucose: {glucose}
    Haemoglobin: {haemoglobin}
    Cholesterol: {cholesterol}

    Return ONLY ONE of these exact labels:

    Healthy
    High Diabetes Risk
    High Cholesterol Risk
    Possible Anemia
    Multiple Health Risks

    Do not explain.
    Do not write a sentence.
    Return only the label.
    """

    try:
        response = model.generate_content(prompt)

        result = response.text.strip()

        allowed = [
            "Healthy",
            "High Diabetes Risk",
            "High Cholesterol Risk",
            "Possible Anemia",
            "Multiple Health Risks"
        ]

        if result in allowed:
            return result

        return "Multiple Health Risks"

    except Exception as e:
        print("Gemini Error:", e)
        return "AI Prediction Unavailable"

def get_all_patients():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients")
    data = cursor.fetchall()
    conn.close()
    return data


# ---------------- HOME ----------------
@app.route("/")
def index():

    patients = get_all_patients()

    total_patients = len(patients)

    healthy_count = sum(
        1 for p in patients
        if p["remarks"] == "Healthy"
    )

    risk_count = total_patients - healthy_count

    return render_template(
        "index.html",
        patients=patients,
        total_patients=total_patients,
        healthy_count=healthy_count,
        risk_count=risk_count
    )


# ---------------- SEARCH ----------------
@app.route("/search")
def search():
    keyword = request.args.get("keyword", "").strip()

    conn = get_connection()
    cursor = conn.cursor()

    if keyword == "":
        cursor.execute("SELECT * FROM patients")
    else:
        cursor.execute(
            "SELECT * FROM patients WHERE fullname LIKE %s",
            ("%" + keyword + "%",)
        )

    data = cursor.fetchall()
    conn.close()

    return render_template(
        "index.html",
        patients=data,
        total_patients=len(data),
        healthy_count=sum(
            1 for p in data
            if p["remarks"] == "Healthy"
        ),
        risk_count=len(data) - sum(
            1 for p in data
            if p["remarks"] == "Healthy"
        )
    )


# ---------------- ADD ----------------
@app.route("/add", methods=["GET", "POST"])
def add():

    error = None

    if request.method == "POST":

        fullname = request.form.get("fullname", "").strip()
        dob = request.form.get("dob", "").strip()
        email = request.form.get("email", "").strip()

        glucose = request.form.get("glucose", "").strip()
        haemoglobin = request.form.get("haemoglobin", "").strip()
        cholesterol = request.form.get("cholesterol", "").strip()

        # Validation
        if not fullname or not dob or not email or not glucose or not haemoglobin or not cholesterol:
            error = "All fields are required"
            return render_template("add.html", error=error)

        email_pattern = r'^[\w\.-]+@[\w\.-]+\.\w+$'
        if not re.match(email_pattern, email):
            error = "Invalid Email format"
            return render_template("add.html", error=error)

        try:
            glucose = float(glucose)
            haemoglobin = float(haemoglobin)
            cholesterol = float(cholesterol)
        except:
            error = "Values must be numbers"
            return render_template("add.html", error=error)

        if dob > str(datetime.today().date()):
            error = "DOB cannot be in future"
            return render_template("add.html", error=error)

        remarks = predict_health(
            glucose,
            haemoglobin,
            cholesterol
        )

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO patients
            (fullname, dob, email, glucose, haemoglobin, cholesterol, remarks)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            fullname,
            dob,
            email,
            glucose,
            haemoglobin,
            cholesterol,
            remarks
        ))

        conn.commit()
        conn.close()

        return redirect("/")

    return render_template("add.html", error=error)


# ---------------- DELETE ----------------
@app.route("/delete/<int:id>")
def delete(id):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM patients WHERE id=%s",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("index"))


# ---------------- EDIT ----------------
@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit(id):

    conn = get_connection()
    cursor = conn.cursor()

    if request.method == "POST":

        fullname = request.form["fullname"]
        dob = request.form["dob"]
        email = request.form["email"]

        glucose = float(request.form["glucose"])
        haemoglobin = float(request.form["haemoglobin"])
        cholesterol = float(request.form["cholesterol"])

        remarks = predict_health(
            glucose,
            haemoglobin,
            cholesterol
        )

        cursor.execute("""
            UPDATE patients
            SET fullname=%s,
                dob=%s,
                email=%s,
                glucose=%s,
                haemoglobin=%s,
                cholesterol=%s,
                remarks=%s
            WHERE id=%s
        """, (
            fullname,
            dob,
            email,
            glucose,
            haemoglobin,
            cholesterol,
            remarks,
            id
        ))

        conn.commit()
        conn.close()

        return redirect("/")

    cursor.execute(
        "SELECT * FROM patients WHERE id=%s",
        (id,)
    )

    data = cursor.fetchone()

    conn.close()

    return render_template(
        "edit.html",
        patient=data
    )


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)