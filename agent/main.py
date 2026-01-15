import fastf1
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import create_agent
from dotenv import load_dotenv
import os
from tools import make_f1_tools

load_dotenv()
API_KEY = os.getenv("GEMINI_KEY")

# Load FastF1 data ONCE
session = fastf1.get_session(2023, "Bahrain", "R")
session.load()
laps = session.laps

# Create tools with injected data
f1_tools = make_f1_tools(laps)

llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=1.0,
    api_key=API_KEY
)

SYSTEM_PROMPT = """
You are a World Class Formula 1 Race Engineer.
Only analyze tool output.
Never guess.
Respond concisely like a radio message.
"""

agent = create_agent(
    model=llm,
    tools=f1_tools,
    system_prompt=SYSTEM_PROMPT
)

print(agent.invoke({"messages": [{"role": "user", "content": "Compare VER and HAM telemetry"}]}))