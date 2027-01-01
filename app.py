import hashlib, hmac, json, os, re, sqlite3, urllib.request
from contextlib import closing
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd
import pdfplumber
import streamlit as st
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

st.set_page_config(page_title="AI Resume Analyzer", page_icon="📄", layout="wide")

DB_NAME = "users.db"
MAX_FILE_SIZE = 5 * 1024 * 1024

# skill: what to do to learn it
SKILLS = {
    "python": "Practise functions, lists and files; build a small project.",
    "java": "Learn OOP and collections.",
    "c programming": "Practise arrays, pointers and functions.",
    "sql": "Learn SELECT, JOIN and GROUP BY with SQLite.",
    "html": "Build a simple multi-page website.",
    "css": "Learn flexbox and responsive layout.",
    "javascript": "Learn DOM events and build a small app.",
    "machine learning": "Train a basic classifier with scikit-learn.",
    "data analytics": "Analyse a CSV dataset with pandas.",
    "communication": "Practise explaining your project aloud.",
    "teamwork": "Join a group project and describe your role.",
    "git": "Learn commit, branch and push.",
    "github": "Upload projects with a clear README.",
    "streamlit": "Build a small dashboard.",
    "deep learning": "Learn neural network basics.",
    "data science": "Study statistics, pandas and visualisation.",
    "excel": "Practise formulas and pivot tables.",
    "react": "Learn components and state.",
    "flask": "Build a small web API.",
    "django": "Follow the official tutorial.",
    "mysql": "Practise creating and querying tables.",
    "mongodb": "Learn documents and basic queries.",
    "power bi": "Build one dashboard from sample data.",
    "problem solving": "Solve a few coding problems every week.",
    "leadership": "Lead a small college activity.",
}

st.markdown("""
<style>
[data-testid="stMetric"] {padding: 18px; border-radius: 12px;
    border: 1px solid rgba(128,128,128,.3); border-left: 4px solid #3b82f6;}
.stButton button, .stDownloadButton button {border-radius: 9px; font-weight: 600;}
</style>
""", unsafe_allow_html=True)


def query(sql, values=()):
    with closing(sqlite3.connect(DB_NAME, timeout=10)) as db:
        with db:
            return db.execute(sql, values).fetchall()


query("CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, salt BLOB, password BLOB)")
query("CREATE TABLE IF NOT EXISTS history (email TEXT, date TEXT, file TEXT, score INTEGER, missing TEXT)")
query("CREATE TABLE IF NOT EXISTS profile (email TEXT PRIMARY KEY, github TEXT, linkedin TEXT)")


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200000)


def extract_skills(text):
    text = text.lower()
    return [s for s in SKILLS
            if re.search(rf"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])", text)]


def analyze(resume, job):
    found, required = extract_skills(resume), extract_skills(job)
    matched = [s for s in required if s in found]
    missing = [s for s in required if s not in found]
    try:
        v = TfidfVectorizer(stop_words="english").fit_transform([resume, job])
        similarity = float(cosine_similarity(v[0], v[1])[0][0])
    except ValueError:
        similarity = 0.0
    skill = len(matched) / len(required) if required else 0.0
    final = 0.7 * skill + 0.3 * similarity if required else similarity
    return {"score": round(final * 100), "skill": round(skill * 100),
            "similarity": round(similarity * 100), "matched": matched,
            "missing": missing, "found": found}


def read_pdf(file):
    if file.size > MAX_FILE_SIZE:
        raise ValueError("PDF size must not exceed 5 MB.")
    try:
        with pdfplumber.open(file) as pdf:
            text = "\n".join(p.extract_text() or "" for p in pdf.pages)
    except Exception:
        raise ValueError("Unable to read this PDF file.")
    if not text.strip():
        raise ValueError("No readable text found. Upload a text-based PDF.")
    return text


def make_report(r):
    buffer = BytesIO()
    styles = getSampleStyleSheet()
    parts = [Paragraph("Resume Analysis Report", styles["Title"]),
             Paragraph(f"Resume: {escape(r['file'])}", styles["Normal"]),
             Paragraph(f"Date: {r['date']}", styles["Normal"]), Spacer(1, 16),
             Paragraph(f"Estimated ATS Score: {r['score']}%", styles["Heading2"]),
             Paragraph(f"Skill match: {r['skill']}% | Text similarity: {r['similarity']}%", styles["Normal"]),
             Paragraph("Matched Skills", styles["Heading2"]),
             Paragraph(", ".join(r["matched"]) or "None", styles["Normal"]),
             Paragraph("What to Learn Next", styles["Heading2"])]
    parts += [Paragraph(f"{s.title()}: {SKILLS[s]}", styles["Normal"]) for s in r["missing"]]
    if not r["missing"]:
        parts.append(Paragraph("No missing listed skills.", styles["Normal"]))
    parts += [Spacer(1, 20), Paragraph("This is an estimate, not an official company ATS result. "
                                       "Add a skill to your resume only after you learn it.", styles["Italic"])]
    SimpleDocTemplate(buffer, pagesize=A4).build(parts)
    return buffer.getvalue()


ROLES = {
    "Python Developer": ["python", "sql", "git", "github"],
    "Frontend Developer": ["html", "css", "javascript", "react"],
    "Data Analyst": ["python", "sql", "excel", "data analytics", "power bi"],
    "Machine Learning Intern": ["python", "machine learning", "data science", "sql"],
    "Java Developer": ["java", "sql", "git", "problem solving"],
}


def quality_checks(resume):
    text = resume.lower()
    patterns = {
        "Email address": r"[\w.+-]+@[\w-]+\.\w+",
        "Phone number": r"\+?\d[\d\s-]{8,}\d",
        "Education section": r"education|college|university|b\.?tech",
        "Skills section": r"skills",
        "Projects section": r"project",
        "Experience or training": r"experience|internship|training",
    }
    return {name: bool(re.search(p, text)) for name, p in patterns.items()}


def voice_player(r):
    english = f"Your estimated A T S score is {r['score']} percent. "
    hindi = f"आपका अनुमानित स्कोर {r['score']} प्रतिशत है। "
    if r["missing"]:
        names = ", ".join(r["missing"])
        english += f"Missing skills are {names}."
        hindi += f"ये स्किल्स नहीं मिलीं: {names}।"
    else:
        english += "No listed skill is missing."
        hindi += "कोई लिस्टेड स्किल छूटी नहीं है।"
    page = """
    <button id="en">🔊 English</button> <button id="hi">🔊 हिन्दी</button>
    <button id="stop">■ Stop</button>
    <style>button {padding:10px 16px;border:0;border-radius:8px;
      background:#2563eb;color:white;font-weight:600;cursor:pointer}</style>
    <script>
    function speak(text, lang) {
      speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = lang;
      const voice = speechSynthesis.getVoices().find(v => v.lang === lang);
      if (voice) u.voice = voice;
      speechSynthesis.speak(u);
    }
    document.getElementById("en").onclick = () => speak(__EN__, "en-IN");
    document.getElementById("hi").onclick = () => speak(__HI__, "hi-IN");
    document.getElementById("stop").onclick = () => speechSynthesis.cancel();
    </script>
    """
    page = page.replace("__EN__", json.dumps(english))
    st.iframe(page.replace("__HI__", json.dumps(hindi)), height=70)


def account_page(mode):
    st.title(mode)
    with st.form(f"form_{mode}"):
        email = st.text_input("Email").strip().lower()
        password = st.text_input("Password", type="password", help="At least 8 characters")
        submitted = st.form_submit_button(mode, type="primary")
    if not submitted:
        return
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or len(password) < 8:
        st.error("Enter a valid email and a password of at least 8 characters.")
        return
    row = query("SELECT salt, password FROM users WHERE email=?", (email,))
    if mode == "Create account":
        if row:
            st.error("Account already exists. Please log in.")
        else:
            salt = os.urandom(16)
            query("INSERT INTO users VALUES (?, ?, ?)", (email, salt, hash_password(password, salt)))
            st.success("Account created. Please log in.")
    elif row and hmac.compare_digest(hash_password(password, row[0][0]), row[0][1]):
        st.session_state.user = email
        st.rerun()
    else:
        st.error("Email or password is incorrect.")


user = st.session_state.get("user")
if not user:
    page = st.sidebar.radio("Navigation", ["Home", "Log in", "Create account"])
    if page == "Home":
        st.title("📄 AI Resume Analyzer")
        st.subheader("Know what your resume is missing before you apply")
        for col, (head, text) in zip(st.columns(3), [
                ("1. Upload", "Add your resume as a PDF."),
                ("2. Compare", "Paste the job description."),
                ("3. Improve", "See missing skills and what to learn.")]):
            with col.container(border=True):
                st.subheader(head)
                st.write(text)
        st.info("Create an account or log in from the menu to start.")
    else:
        account_page(page)
    st.stop()

page = st.sidebar.radio("Navigation", ["Dashboard", "Analyze Resume", "History", "Profile"])
st.sidebar.caption(f"Logged in: {user}")
if st.sidebar.button("Log out"):
    st.session_state.clear()
    st.rerun()

rows = query("SELECT date, file, score, missing FROM history WHERE email=? ORDER BY rowid DESC", (user,))
table = pd.DataFrame(rows, columns=["Date", "Resume", "ATS Score (%)", "Missing Skills"])

if page == "Dashboard":
    st.title("📊 Your Dashboard")
    a, b, c = st.columns(3)
    a.metric("Resumes Analyzed", len(rows))
    b.metric("Latest ATS Score", f"{rows[0][2]}%" if rows else "-")
    c.metric("Best ATS Score", f"{max(r[2] for r in rows)}%" if rows else "-")
    if rows:
        st.subheader("Score Progress")
        st.line_chart([r[2] for r in reversed(rows)])
        st.subheader("Recent Activity")
        st.dataframe(table.head(5), hide_index=True)
    else:
        st.info("Upload your first resume to get started.")

elif page == "Analyze Resume":
    st.title("📄 Resume Analysis")
    left, right = st.columns(2)
    pdf = left.file_uploader("Upload Resume (PDF)", type=["pdf"])
    job = right.text_area("Paste Job Description", height=160)
    if st.button("Analyze Resume", type="primary"):
        st.session_state.pop("result", None)
        if not pdf or not job.strip():
            st.error("Upload your resume and enter a job description.")
        else:
            try:
                with st.spinner("Analyzing your resume..."):
                    text = read_pdf(pdf)
                    result = analyze(text, job)
                    result["checks"] = quality_checks(text)
                result["file"] = pdf.name
                result["date"] = datetime.now().strftime("%d-%m-%Y %H:%M")
                query("INSERT INTO history VALUES (?, ?, ?, ?, ?)",
                      (user, result["date"], pdf.name, result["score"], ", ".join(result["missing"])))
                st.session_state.result = result
            except ValueError as error:
                st.error(str(error))
    r = st.session_state.get("result")
    if r:
        st.divider()
        st.subheader(f"Results for {r['file']}")
        a, b, c = st.columns(3)
        a.metric("Estimated ATS Score", f"{r['score']}%")
        b.metric("Skill Match", f"{r['skill']}%")
        c.metric("Text Similarity", f"{r['similarity']}%")
        st.progress(r["score"] / 100)
        tabs = st.tabs(["Skills", "Resume Quality", "Job Roles", "Voice Assistant"])
        with tabs[0]:
            a, b = st.columns(2)
            a.success("Matched: " + (", ".join(r["matched"]) or "none"))
            b.warning("Missing: " + (", ".join(r["missing"]) or "none"))
            if r["missing"]:
                st.subheader("What to Learn Next")
                for s in r["missing"]:
                    st.markdown(f"- **{s.title()}:** {SKILLS[s]}")
        with tabs[1]:
            checks = r.get("checks", {})
            st.metric("Checks passed", f"{sum(checks.values())} of {len(checks)}")
            for name, passed in checks.items():
                st.write(("✅ " if passed else "⚠️ Please review: ") + name)
        with tabs[2]:
            st.caption("Based only on listed skills, not a guarantee of suitability.")
            overlap = {role: round(100 * len(set(need) & set(r["found"])) / len(need))
                       for role, need in ROLES.items()}
            st.bar_chart(pd.Series(overlap, name="Skill overlap (%)"))
        with tabs[3]:
            st.write("Listen to your result in English or Hindi.")
            voice_player(r)
        st.download_button("📥 Download Report", make_report(r),
                           "Resume_Analysis_Report.pdf", "application/pdf", type="primary")
        st.caption("This is an estimate, not a company's ATS score.")

elif page == "History":
    st.title("📚 Analysis History")
    if rows:
        st.dataframe(table, hide_index=True)
    else:
        st.info("Your analysis history is empty.")

else:
    st.title("👤 Your Profile")
    saved = query("SELECT github, linkedin FROM profile WHERE email=?", (user,))
    github = st.text_input("GitHub Username", value=saved[0][0] if saved else "").strip()
    linkedin = st.text_input("LinkedIn Profile URL", value=saved[0][1] if saved else "").strip().split("?")[0]
    good_github = bool(re.fullmatch(r"[A-Za-z0-9-]+", github))
    good_linkedin = linkedin.startswith("https://www.linkedin.com/")
    if st.button("Save Profile", type="primary"):
        if (github and not good_github) or (linkedin and not good_linkedin):
            st.error("Enter a GitHub username (not a link) and a full LinkedIn URL.")
        else:
            query("INSERT OR REPLACE INTO profile VALUES (?, ?, ?)", (user, github, linkedin))
            st.success("Profile saved.")
    if good_linkedin:
        st.link_button("Open LinkedIn Profile", linkedin)
    st.divider()
    st.subheader("GitHub Projects")
    if st.button("Show GitHub Projects"):
        if not good_github:
            st.warning("Enter a valid GitHub username first.")
        else:
            try:
                request = urllib.request.Request(
                    f"https://api.github.com/users/{github}/repos?sort=updated&per_page=10",
                    headers={"User-Agent": "AI-Resume-Analyzer"})
                with urllib.request.urlopen(request, timeout=10) as response:
                    repos = json.load(response)
                for repo in repos:
                    with st.container(border=True):
                        st.markdown(f"**[{repo['name']}]({repo['html_url']})**")
                        st.caption(repo["language"] or "Language not specified")
                if not repos:
                    st.info("No public repositories found.")
            except Exception:
                st.error("Unable to load GitHub projects. Check the username and internet.")