# 🤖 AI Agent for Power BI

## 📌 Overview
The **AI Agent for Power BI** is an intelligent assistant designed to **analyze Power BI dashboards** and provide **actionable insights** in real-time.  
It can interpret charts, detect anomalies, suggest optimizations, and answer business-related questions based on the underlying data.

This tool integrates **natural language processing (NLP)** and **data visualization analysis** to help decision-makers extract the maximum value from their dashboards — without needing deep technical knowledge.

---

## 🚀 Key Features
- **📊 Dashboard Understanding**  
  Reads and interprets Power BI `.pbix` or exported `.json` files.

- **💬 Conversational Analysis**  
  Ask questions in plain English (or other languages) and receive relevant, data-driven answers.

- **🔍 Anomaly Detection**  
  Automatically highlights unusual trends or outliers.

- **💡 Optimization Suggestions**  
  Recommends improvements for visuals, measures, and KPIs.

- **📈 Custom Reports**  
  Generates summaries and decision-making recommendations.

---

## 🛠️ Tech Stack
- **Frontend:** [Chainlit](https://docs.chainlit.io/) for the conversational UI
- **Backend:** Python with FastAPI
- **AI Models:** OpenAI GPT (custom prompts for dashboard analysis)
- **Database:** SQLite (for storing chat sessions and discussions)
- **Integration:** Power BI export formats (`.pbix`, `.json`)