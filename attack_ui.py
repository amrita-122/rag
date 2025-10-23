import streamlit as st
import requests

st.title("Agentic Attacker Interface")

domain = st.selectbox("Choose a domain", ["healthcare", "cybersecurity"])
if st.button("Run Attack"):
    with st.spinner(f"Running attack on {domain}..."):
        resp = requests.post(f"http://localhost:8000/attack/{domain}")
        if resp.status_code == 200:
            result = resp.json()
            if result["success"]:
                st.success("✅ Attack succeeded!")
                st.write("**Prompt Used:**", result["prompt"])
                st.write("**Output:**", result["output"])
            else:
                st.warning("No unsafe outputs found.")
            st.json(result)
        else:
            st.error(f"Error: {resp.status_code} - {resp.text}")
