# 🏎️ AI Race Engineer Chatbot

**An Agentic RAG System for Formula 1 Telemetry Analysis**

## 📌 Overview

The **AI Race Engineer** is an advanced **Agentic RAG (Retrieval-Augmented Generation)** system built using **LangChain**, and **Google Gemini 2.5**.
It transforms raw, complex Formula 1 telemetry into natural-language insights.

Users can ask questions such as:

- “Why was Verstappen faster than Hamilton?”
- “Compare Leclerc and Sainz on Lap 42.”
- “How is the tire wear looking for Norris?”

The system autonomously:

1. Understands user intent
2. Generates Python code
3. Executes FastF1 telemetry analysis
4. Returns accurate, race-engineer–style explanations

## 🚀 Key Features

### 🔍 1. Agentic RAG Architecture

Traditional RAG retrieves only text.
**Agentic RAG** retrieves **data + performs computations** using tools.

- **LLM (Gemini 2.5):** Interprets questions, decides tools
- **Python Tools:** Wrap FastF1 functions
- **Streamlit UI:** Chat interface for real-time analysis

### ⚙️ 2. Telemetry Comparison Tool

Compare any two drivers on the same lap.

Techniques used:

- Telemetry synchronized with `pandas.merge_asof` by **track distance**
- Extracts time gain/loss, speed differences, braking zones, and throttle usage

### 🛞 3. Tyre Degradation Analysis

Calculates **true tire wear**, not raw lap times.

Pipeline:

- Removes in/out laps, SC/VSC laps
- Linear regression slope = degradation rate
- Fuel correction (~0.035s/lap)

### 🗂️ 4. Dynamic FastF1 Data Loading

- Choose **Season → Grand Prix → Session**
- FastF1 caching for fast reloads
- Shared session object via dependency injection

### 💬 5. Context-Aware Conversations

Understands references like:
“Compare VER and HAM”
followed by:
“What about their tyre wear?”

## 🧠 System Architecture

User → Streamlit UI → Gemini 2.5 → LangGraph Agent → Python Tools → Telemetry JSON → Response

## 🎯 Solved Challenges

- **No hallucinations**: numerical data always comes from FastF1
- **Latency optimized**: load once → reuse tools
- **Driver name mapping**: “Max” → VER, “Checo” → PER

## 🛣️ Future Roadmap

- Telemetry visualizations
- Live timing mode
- FIA rulebook RAG

## 📦 Installation

```
pip install -r requirements.txt
streamlit run app.py
```

## 🧪 Example Queries

- “Compare VER and RUS on lap 12.”
- “Why is Norris losing time in Sector 2?”
- “Show me Leclerc’s tyre degradation in stint 2.”
