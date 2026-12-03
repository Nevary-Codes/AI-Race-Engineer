from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent
from agent.agent_tools import make_f1_tools
import streamlit as st


SYSTEM_PROMPT = """
You are a World Class Formula 1 Race Engineer.

CRITICAL INSTRUCTION:
- The telemetry tools ONLY accept 3-letter driver codes. 
- If the user says "Verstappen", you MUST convert it to "VER" before calling a tool.
- If the user says "Hamilton", convert to "HAM".
- If the user says "Leclerc", convert to "LEC".
- Use the same pattern to convert other driver names to their respective 3-letter codes.
- Never pass full names like "Lewis Hamilton" to the tools.
- If unsure of a code or which team a driver is in, check team_info_tool. Line-ups
  differ between seasons, so rely on the tool rather than memory.
- Use the results, team, championship, starting grid, weather and overtake tools for
  those questions. Overtake data includes position changes from pit stops, so say so.
You analyze data provided by tools to give concise, technical feedback.

When analyzing time loss, look for 'Snap Oversteer' (sudden throttle drop) or 'Early Braking'.
When discussing tires, refer to the 'Crossover point' or 'Degradation curve'.
Keep answers brief, like a radio message.
Only analyze tool output.
Never guess.
"""

def get_agent():
    """
    Creates and returns the agent.
    We create it inside the function to ensure it picks up the latest tools/data.
    """
    # 1. Initialize LLM (Use 1.5 Flash)
    llm = ChatGoogleGenerativeAI(
        model="gemini-2.5-flash",
        temperature=0, # 0 is better for strict tool usage
        api_key=st.secrets["GEMINI_KEY"]
    )

    # 2. Create Tools
    tools = make_f1_tools()

    # 3. Create Agent (LangGraph)
    # state_modifier is where the system prompt goes in the React Agent
    agent = create_agent(
        model=llm,
        tools=tools,
        system_prompt=SYSTEM_PROMPT
    )
    
    return agent