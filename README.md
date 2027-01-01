# AI Resume Analyzer

Compares a PDF resume with a job description and shows an estimated ATS score with matched and missing skills.

**Live demo:** https://diksha-resume-analyzer.streamlit.app

## Features
- Account creation and login
- Skill matching and estimated ATS score
- What to learn next
- Resume quality checks and job role overlap
- Voice feedback in English and Hindi
- PDF report, history and dashboard
- GitHub projects and LinkedIn link

## Tech Stack
Python, Streamlit, scikit-learn, pdfplumber, ReportLab, SQLite

## Run Locally
    pip install -r requirements.txt
    streamlit run app.py

## Limitations
Only listed skills are detected. Scanned PDFs are not supported. The score is an estimate. The live demo may lose saved data, so do not use real passwords.

## Author
Diksha Kumari, B.Tech CSE. Built with help from AI tools.
