"""FindMyRupee web app. Start it with:  streamlit run app.py"""
import os
from pathlib import Path

import streamlit as st

# On Streamlit Community Cloud the key is stored under "Secrets" instead of in a .env file.
try:
    if "GEMINI_API_KEY" in st.secrets:
        os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
except FileNotFoundError:
    pass

from views import ask, results  # noqa: E402  (the key has to be set first)

st.set_page_config(page_title="FindMyRupee", page_icon=str(Path(__file__).parent / "static" / "icon.svg"), layout="wide")
static = Path(__file__).parent / "static"
st.html(static / "style.css")
st.logo(str(static / "logo.svg"), size="large")

st.navigation([
    st.Page(ask.page, title="Ask", url_path="ask", default=True),
    st.Page(results.page, title="Test results", url_path="results"),
], position="top").run()
