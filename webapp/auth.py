"""Simple shared-password gate.

The password comes from the PPA_APP_PASSWORD env var. There is no default on
purpose: a default in the code (it used to be 'webadmin123') goes stale as soon
as the server sets a real one, and then nobody knows which password is live.

Where to set it:
  - Server: docker-compose.override.yml next to docker-compose.yml (not in git),
        services:
          web:
            environment:
              PPA_APP_PASSWORD: <password>
    then `docker compose up -d web` to apply.
  - Local run: PPA_APP_PASSWORD=<password> in Setup/.env (read below; it never
    overrides a value already in the environment, so the server's wins).

Call require_auth() at the top of every page (after apply_theme) — it blocks the
page with st.stop() until the correct password is entered. Auth is per browser
session (st.session_state).
"""
import hmac
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / "Setup" / ".env", override=False)

_SESSION_KEY = "ppa_authed"


def _expected_password() -> str:
    return os.getenv("PPA_APP_PASSWORD", "").strip()


def require_auth() -> None:
    # Already signed in this session → show a logout control and continue.
    if st.session_state.get(_SESSION_KEY):
        with st.sidebar:
            if st.button("Log out"):
                st.session_state[_SESSION_KEY] = False
                st.rerun()
        return

    # Login screen.
    st.title("🔒 PPA Console")
    expected = _expected_password()
    if not expected:
        st.error("Login isn't set up: PPA_APP_PASSWORD is not set on this server. "
                  "See webapp/auth.py for where to set it.")
        st.stop()

    st.caption("Enter the password to continue.")
    with st.form("login"):
        pw = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Enter")
    if submitted:
        # strip(): a pasted password often carries a stray space or newline
        if hmac.compare_digest(pw.strip(), expected):
            st.session_state[_SESSION_KEY] = True
            st.rerun()
        else:
            st.error("Incorrect password.")
    st.stop()  # nothing below renders until authenticated
