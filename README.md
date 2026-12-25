# Online Examination Registration Portal — TIT Bhopal (DBMS Project)

A normalized **3NF SQLite3 + Streamlit** web application for college exam registration.

## Demo Login Credentials
- **Student Portal:** Roll No `0191CS251001` | Password `student123`
- **Admin Portal:** Username `admin` | Password `admin123`

## How to Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## How to Deploy on Streamlit Community Cloud
1. Extract this ZIP and push all files (`app.py`, `requirements.txt`, `.streamlit/config.toml`) to a GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **New app**, select your repository, branch `main`, and set **Main file path** to `app.py`.
4. Click **Deploy!** — SQLite3 will auto-create all tables and sample data on first run.
