import html
import re
import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage

# IMPORT YOUR AGENT SETUP
from agent.main import get_agent
# IMPORT THE TOOLS MODULE DIRECTLY (So we can inject data into it)
import agent.agent_tools as tools_module 
from agent.openf1 import load_session

# 1. PAGE CONFIG
st.set_page_config(page_title="AI Race Engineer", page_icon="🏎️", layout="wide")
st.title("🏎️ AI Race Engineer")

# 2. INITIALIZE SESSION STATE
if "messages" not in st.session_state:
    st.session_state.messages = []
if "data_loaded" not in st.session_state:
    st.session_state.data_loaded = False

# 3. SIDEBAR: DATA SELECTION
with st.sidebar:
    st.header("🏁 Race Setup")
    
    # User Inputs
    year = st.selectbox("Year", [2026, 2025, 2024, 2023], index=3)
    # You can get a full list of circuits, but a text box is flexible for now
    grand_prix = st.text_input("Grand Prix (e.g. 'Bahrain', 'Monza')", "Bahrain")
    session_type = st.selectbox("Session", ["R", "Q", "S", "SQ", "FP1", "FP2", "FP3"], index=0)
    
    # LOAD BUTTON
    if st.button("Load Session Data", type="primary"):
        with st.spinner(f"Downloading telemetry for {year} {grand_prix}..."):
            try:
                # B. Load the Session
                session = load_session(year, grand_prix, session_type)
                
                # C. INJECT DATA INTO TOOLS MODULE (The Magic Step)
                tools_module.SESSION = session
                st.session_state.session = session
                
                # D. Initialize Agent (only after data is ready)
                st.session_state.agent = get_agent()
                st.session_state.data_loaded = True
                
                # E. Success Message
                st.success(f"Loaded: {session.title}")
                
                # Clear chat history so we don't mix data from different races
                st.session_state.messages = []
                
            except Exception as e:
                st.error(f"Failed to load data: {e}")

    # TEAM PANEL
    if st.session_state.data_loaded:
        st.divider()
        st.subheader("👥 Teams")
        for name, team in st.session_state.session.teams().items():
            colour = team["colour"] or ""
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", colour):
                colour = "#888888"
            drivers = "<br>".join(
                html.escape(f"{d['driver_number']} · {d.get('name_acronym')} · {d.get('full_name')}")
                for d in team["drivers"]
            )
            st.markdown(
                f'<div style="border-left:4px solid {colour};padding-left:8px;margin-bottom:10px">'
                f'<b>{html.escape(name)}</b><br><small>{drivers}</small></div>',
                unsafe_allow_html=True,
            )

# 4. MAIN CHAT INTERFACE
if not st.session_state.data_loaded:
    # Show a welcome screen if no data is loaded
    st.info("👈 Please select a race and click 'Load Session Data' in the sidebar to begin.")
else:
    # 5. DISPLAY CHAT HISTORY
    for message in st.session_state.messages:
        role = "user" if isinstance(message, HumanMessage) else "assistant"
        with st.chat_message(role):
            st.markdown(message.content)

    # 6. HANDLE USER INPUT
    if prompt := st.chat_input("Radio check. What do you need?"):
        
        # Add user message to state
        st.session_state.messages.append(HumanMessage(content=prompt))
        with st.chat_message("user"):
            st.markdown(prompt)

        # Get AI Response
        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            with st.spinner("Analyzing telemetry..."):
                try:
                    # Invoke Agent
                    response = st.session_state.agent.invoke({"messages": st.session_state.messages})
                    
                    # Clean the response (Handle Gemini's list output)
                    raw_content = response["messages"][-1].content
                    ai_text = ""
                    
                    if isinstance(raw_content, list):
                        for block in raw_content:
                            if isinstance(block, dict) and "text" in block:
                                ai_text += block["text"]
                            elif isinstance(block, str):
                                ai_text += block
                    else:
                        ai_text = raw_content
                    
                    message_placeholder.markdown(ai_text)
                    st.session_state.messages.append(AIMessage(content=ai_text))
                    
                except Exception as e:
                    st.error(f"Error analyzing data: {e}")