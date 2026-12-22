"""Streamlit chat client for the MILO API."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import streamlit as st

API_URL = os.getenv("AGENTHUB_API_URL", "http://localhost:8000").rstrip("/")
ASSETS = Path(__file__).resolve().parent / "assets"
LOGO_PATH = ASSETS / "milo-octopus.png"
LOGO_ANIMATION_PATH = ASSETS / "milo-octopus.gif"

SUGGESTIONS = {
    ":material/person_search: Who reached out": (
        "Who reached out to me recently? Check the channels that are connected "
        "and tell me who is waiting for a reply."
    ),
    ":material/priority_high: What is urgent": (
        "What is urgent right now? Check open high-priority tasks and any connected "
        "inbox or messages."
    ),
    ":material/mail: Unread Gmail": (
        "Search my unread Gmail and summarize who wrote and what they need."
    ),
    ":material/task_alt: Avery's priority tasks": "Show Avery Chen's high-priority tasks.",
    ":material/menu_book: Remote work policy": "What is our remote work policy? Cite the source.",
}

st.set_page_config(
    page_title="MILO · My Intelligent Life Organizer",
    page_icon=str(LOGO_PATH),
    layout="centered",
)
st.logo(str(LOGO_PATH), size="large")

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


def render_tool_activity(events: list[dict[str, Any]]) -> None:
    if not events:
        return
    with st.status("Looked this up for you", type="compact", state="complete"):
        for event in events:
            state = "complete" if event.get("status") == "completed" else "error"
            with st.status(str(event.get("tool_name", "tool")), type="step", state=state):
                if event.get("input_json"):
                    st.code(event["input_json"], language="json")
                if event.get("output_preview"):
                    st.caption(event["output_preview"])


def render_message(item: dict[str, Any]) -> None:
    avatar = ":material/person:" if item["role"] == "user" else ":material/support_agent:"
    with st.chat_message(item["role"], avatar=avatar):
        if item["role"] == "assistant":
            render_tool_activity(item.get("tool_events", []))
        st.markdown(item["content"])


with st.sidebar:
    st.markdown("### MILO · My Intelligent Life Organizer")
    health = api_health()
    if health:
        st.badge("Ready to help", icon=":material/check_circle:", color="green")
        if not health.get("openai_configured"):
            st.warning("Add an OpenAI key to start chatting.", icon=":material/key:")
        with st.container(horizontal=True):
            gmail_on = health.get("gmail_configured")
            st.badge(
                "Gmail and Drive on" if gmail_on else "Gmail and Drive optional",
                icon=":material/mail:",
                color="green" if gmail_on else "gray",
            )
        st.badge(
            "WhatsApp on" if health.get("whatsapp_configured") else "WhatsApp optional",
            icon=":material/chat:",
            color="green" if health.get("whatsapp_configured") else "gray",
        )
        st.badge("Slack coming next", icon=":material/forum:", color="gray")
        with st.expander("Connect your work channels", icon=":material/link:"):
            st.markdown(
                "MILO is meant to be one place for the channels you already use. "
                "Gmail and Drive can be connected now. WhatsApp is optional. "
                "Slack is planned next.\n\n"
                "Each person connects their own accounts. Company answers still work "
                "without these connections.\n\n"
                "**Gmail and Drive**\n"
                "1. Enable the Gmail API and Drive API.\n"
                "2. Create a **Desktop** OAuth client.\n"
                "3. Save the download as `credentials.json`.\n"
                "4. Run `.\\scripts\\connect_google.ps1` and approve access."
            )
    else:
        st.error("I can't reach the MILO service right now.", icon=":material/cloud_off:")
    st.caption(f"Conversation {st.session_state.conversation_id[:8]}")
    if st.button("Start a new conversation", icon=":material/edit_square:", width="stretch"):
        st.session_state.conversation_id = str(uuid4())
        st.session_state.messages = []
        st.rerun()

with st.container(horizontal=True, vertical_alignment="center"):
    st.image(str(LOGO_ANIMATION_PATH), width=88, alt="MILO · My Intelligent Life Organizer")
    with st.container():
        st.title("MILO · My Intelligent Life Organizer")
        st.caption("Hi, I'm MILO")
st.markdown(
    "Connect the channels you already use, such as Gmail, Drive, WhatsApp, and later Slack. "
    "Ask who reached out, what is urgent, and what still needs a reply. "
    "I'll check the connected places and show you what I used."
)

for item in st.session_state.messages:
    render_message(item)

prompt = st.chat_input(
    "Ask who reached out, what is urgent, or what needs a reply…",
    submit_mode="disable",
)

if not st.session_state.messages:
    suggestions = st.empty()
    selected = suggestions.pills(
        "Try asking",
        list(SUGGESTIONS.keys()),
        label_visibility="collapsed",
    )
    if selected:
        prompt = SUGGESTIONS[selected]
    if prompt:
        suggestions.empty()

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    render_message({"role": "user", "content": prompt})
    with st.chat_message("assistant", avatar=":material/support_agent:"):
        with st.status(":shimmer[Looking through what I know]", type="compact") as status:
            try:
                payload = send_message(prompt)
                events = payload.get("tool_events", [])
                for event in events:
                    state = "complete" if event.get("status") == "completed" else "error"
                    with st.status(str(event.get("tool_name", "tool")), type="step", state=state):
                        if event.get("input_json"):
                            st.code(event["input_json"], language="json")
                status.update(label="Looked this up for you", state="complete")
                answer = payload["message"]
                st.markdown(answer)
                st.session_state.messages.append(
                    {"role": "assistant", "content": answer, "tool_events": events}
                )
            except (httpx.HTTPError, RuntimeError) as exc:
                status.update(label="I couldn't finish that", state="error")
                message = f"I couldn't complete that request. {exc}"
                st.error(message, icon=":material/error:")
                st.session_state.messages.append({"role": "assistant", "content": message})
