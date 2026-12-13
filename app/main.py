"""
app/main.py
===========
Streamlit entry point for the Knowledge Intelligence Platform.

Run from the project root (knowledge-intelligence-platform/):
    streamlit run app/main.py

All business logic lives in the sub-packages; this file is responsible
only for the UI layout, user-input handling, and wiring the services together.
"""

import streamlit as st
import requests
import os

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:8000")


def login(username, password):
    resp = requests.post(
        f"{API_BASE_URL}/auth/token",
        data={"username": username, "password": password}
    )
    if resp.status_code == 200:
        return resp.json()["access_token"]
    return None

def main():
    st.set_page_config(page_title="Knowledge Intelligence Platform", layout="wide")

    if "token" not in st.session_state:
        st.title("Login to Platform")
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.button("Login"):
            token = login(username, password)
            if token:
                st.session_state.token = token
                st.success("Logged in successfully!")
                st.rerun()
            else:
                st.error("Invalid credentials")
        return

    st.title("🧠 Knowledge Intelligence Platform (Enterprise)")
    headers = {"Authorization": f"Bearer {st.session_state.token}"}

    tab1, tab2, tab3 = st.tabs(["Ingestion", "Retrieval", "Graph Stats"])

    with tab1:
        st.header("Document Ingestion")
        uploaded_files = st.file_uploader("Upload Docs/Images", accept_multiple_files=True)
        if st.button("Ingest"):
            files = [("files", (f.name, f.getvalue(), f.type)) for f in uploaded_files]
            resp = requests.post(f"{API_BASE_URL}/ingestion/", files=files, headers=headers)
            if resp.status_code == 200:
                st.success(f"Success: {resp.json()}")
            else:
                st.error(f"Failed: {resp.text}")

    with tab2:
        st.header("Query Knowledge Graph")
        query = st.text_input("Question")
        if st.button("Ask"):
            resp = requests.post(f"{API_BASE_URL}/retrieval/query", json={"query": query}, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                st.write(data["answer"])
                if data["citations"]:
                    st.json(data["citations"])
            else:
                st.error(f"Failed: {resp.text}")

    with tab3:
        st.header("Graph Stats")
        if st.button("Get Stats"):
            resp = requests.get(f"{API_BASE_URL}/graph/stats", headers=headers)
            if resp.status_code == 200:
                st.json(resp.json())
            else:
                st.error(f"Failed: {resp.text}")

if __name__ == "__main__":
    main()
