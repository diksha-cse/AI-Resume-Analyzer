AI Resume Analyzer

Compares a PDF resume with a job description and shows an estimated ATS score with matched and missing skills.

Features

• Account creation and login
• Resume analysis and history
• Dashboard
• GitHub projects and LinkedIn link

Run

py -m pip install -r requirements.txt
py -m streamlit run app.py

Tools

Python, Streamlit, scikit-learn, pdfplumber, SQLite

Limitations

Fixed skill list. Scanned PDFs are not supported. The score is an estimate.