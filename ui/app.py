"""Streamlit chat client for the AgentHub API."""

import os
from typing import Any
from uuid import uuid4

import httpx
import streamlit as st

API_URL = os.getenv("AGENTHUB_API_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="AgentHub", page_icon="◈", layout="wide")
st.markdown(
    """
    <style>
    .stApp { background: linear-gradient(145deg, #0b1220 0%, #111827 55%, #172554 100%); }
    [data-testid="stSidebar"] { background: rgba(15, 23, 42, .94); }
    .hero {
        padding: 1.4rem 1.6rem; border: 1px solid rgba(148, 163, 184, .22);
        border-radius: 18px; background: rgba(15, 23, 42, .72); margin-bottom: 1rem;
    }
    .hero h1 { margin: 0; font-size: 2rem; }
    .hero p { color: #a5b4fc; margin: .35rem 0 0; }
    .status { color: #94a3b8; font-size: .85rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = str(uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []


def api_health() -> dict[str, Any] | None:
    try:
        return httpx.get(f"{API_URL}/health", timeout=3).json()
    except (httpx.HTTPError, ValueError):
        return None


def send_message(message: str) -> dict[str, Any]:
    response = httpx.post(
        f"{API_URL}/api/chat",
        json={"message": message, "conversation_id": st.session_state.conversation_id},
        timeout=90,
    )
    if response.is_error:
        try:
            detail = response.json().get("message") or response.text
        except ValueError:
            detail = response.text
        raise RuntimeError(detail or f"API returned HTTP {response.status_code}")
    return response.json()


with st.sidebar:
    st.subheader("AgentHub")
    health = api_health()
    if health:
        st.success("API connected")
        if not health.get("openai_configured"):
            st.warning("OpenAI key not configured")
        st.caption(
            "Gmail/Drive: "
            + ("connected" if health.get("gmail_configured") else "not connected")
        )
        st.caption(
            "WhatsApp: "
            + ("connected" if health.get("whatsapp_configured") else "optional / not connected")
        )
        with st.expander("Optional: connect your Gmail and Drive"):
            st.markdown(
                "Each user connects their own Google account. "
                "Company search still works without this.\n\n"
                "1. Enable Gmail API and Drive API in Google Cloud.\n"
                "2. Create a **Desktop** OAuth client.\n"
                "3. Save the download as `credentials.json`.\n"
                "4. Run `.\\scripts\\connect_google.ps1` and approve access."
            )
    else:
        st.error("API unavailable")
    st.caption(f"API: {API_URL}")
    st.caption(f"Conversation: {st.session_state.conversation_id[:8]}…")
    if st.button("New conversation", use_container_width=True):
        st.session_state.conversation_id = str(uuid4())
        st.session_state.messages = []
        st.rerun()
    st.divider()
    st.caption("Try asking")
    st.markdown(
        "- What is our remote work policy?\n"
        "- Show Avery Chen's high-priority tasks.\n"
        "- Search my unread Gmail and summarize the subjects.\n"
        "- Find a Drive file and quote the relevant section.\n"
        "- Compare our leave policy with the latest email about time off."
    )

st.markdown(
    """
    <div class="hero">
      <h1>AgentHub</h1>
      <p>Company knowledge and work, in one secure assistant.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

for item in st.session_state.messages:
    with st.chat_message(item["role"]):
        st.markdown(item["content"])
        events = item.get("tool_events", [])
        if events:
            with st.expander(f"Tool activity · {len(events)} execution(s)"):
                for event in events:
                    icon = "✓" if event["status"] == "completed" else "!"
                    st.markdown(f"**{icon} {event['tool_name']}** · `{event['status']}`")
                    if event.get("input_json"):
                        st.code(event["input_json"], language="json")
                    if event.get("output_preview"):
                        st.caption(event["output_preview"])

if prompt := st.chat_input("Ask about company policies, procedures, or tasks…"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    with st.chat_message("assistant"):
        with st.spinner("AgentHub is working…"):
            try:
                payload = send_message(prompt)
                answer = payload["message"]
                events = payload.get("tool_events", [])
                st.markdown(answer)
                if events:
                    with st.expander(f"Tool activity · {len(events)} execution(s)"):
                        for event in events:
                            st.markdown(f"**{event['tool_name']}** · `{event['status']}`")
                st.session_state.messages.append(
                    {"role": "assistant", "content": answer, "tool_events": events}
                )
            except (httpx.HTTPError, RuntimeError) as exc:
                message = f"AgentHub could not complete the request: {exc}"
                st.error(message)
                st.session_state.messages.append({"role": "assistant", "content": message})
