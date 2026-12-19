# SHIELDGATE AI
### AI-Powered Security & Prompt Injection Protection for Industrial AI Systems

SHIELDGATE AI is an AI security and guardrail platform designed to protect LLM-powered applications from prompt injection attacks, malicious instructions, and sensitive information exposure.

It acts as a security layer between users and AI models, analyzing inputs, identifying potential threats, evaluating risk levels, and applying security decisions before potentially unsafe content reaches the AI system.

The platform combines rule-based threat detection with LLM-powered security analysis to provide an additional layer of protection for AI-driven workflows.

---

## Key Features

### 1. Prompt Injection Detection
- Identifies potentially malicious prompt injection attempts.
- Detects attempts to override system instructions.
- Recognizes suspicious instructions and adversarial input patterns.
- Uses rule-based detection and AI-assisted analysis.

### 2. Sensitive Data Detection
- Detects exposed credentials and sensitive information.
- Identifies patterns such as API keys, access tokens, and other secrets.
- Redacts detected sensitive values from analyzed content.
- Helps prevent accidental credential exposure.

### 3. Risk Assessment Engine
- Assigns risk scores to analyzed inputs.
- Categorizes threats based on severity.
- Generates security decisions:
  - **ALLOW** – Input is considered safe.
  - **FLAG** – Input requires additional attention.
  - **BLOCK** – Input is considered potentially unsafe.

### 4. AI-Powered Security Analysis
- Integrates with Google's Gemini models for AI-assisted security analysis.
- Supports Groq Cloud models as an alternative provider.
- Designed with configurable model selection and provider fallback.
- Combines traditional security rules with AI-based reasoning.

### 5. Security Dashboard
- Interactive web interface for security analysis.
- Displays risk scores, severity levels, and detected threats.
- Shows matched security rules and redacted content.
- Provides an accessible view of security analysis results.

### 6. Security Logging
- Stores security analysis records locally using SQLite.
- Maintains a history of analyzed requests.
- Supports tracking security decisions and detected threats.

---

## System Architecture

```text
                 USER INPUT
                     |
                     v
           +---------------------+
           |   SHIELDGATE AI     |
           |   Security Layer    |
           +---------------------+
                     |
                     v
           +---------------------+
           |  Threat Detection   |
           |  & Rule Engine      |
           +---------------------+
                     |
          +----------+----------+
          |                     |
          v                     v
   Prompt Injection       Sensitive Data
      Detection              Detection
          |                     |
          +----------+----------+
                     |
                     v
           +---------------------+
           |   Risk Assessment  |
           +---------------------+
                     |
                     v
           +---------------------+
           |   AI Analysis      |
           | Gemini / Groq      |
           +---------------------+
                     |
                     v
           +---------------------+
           | Security Decision  |
           +---------------------+
                     |
          +----------+----------+
          |          |          |
          v          v          v
        ALLOW      FLAG       BLOCK
                     |
                     v
           +---------------------+
           |  Security Logging   |
           |      SQLite         |
           +---------------------+
```

*The architecture represents a conceptual overview of the security pipeline.*

---

## Technology Stack

| Component | Technologies |
|---|---|
| Backend | Python,FastAPI|
| Frontend | React, Vite, JavaScript |
| Styling | CSS |
| AI Integration | Google Gemini, Groq Cloud |
| Database | SQLite |
| Security Engine | Rule-based detection, risk scoring |
| API | REST API |
| Development Tools | Git, GitHub, VS Code |

---

## Project Structure

```text
SHIELDGATE-AI/
│
├── firewall/
│   ├── __init__.py
│   ├── detector.py
│   ├── gemini_client.py
│   ├── ollama_client.py
│   └── storage.py
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── assets/
│   │   ├── services/
│   │   │   └── api.js
│   │   ├── App.jsx
│   │   ├── App.css
│   │   ├── index.css
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js
│
├── templates/
│   └── dashboard.html
│
├── tests/
│   └── test_firewall.py
│
├── app.py
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Installation and Setup

### Prerequisites

Make sure you have the following installed:

- Python 3.10+
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/Pranay-Pandurang-Patil/Shieldgate-ai.git
cd shieldgate-ai
```

### 2. Set Up the Python Environment

```bash
python -m venv venv
```

Activate the environment:

**Windows (Git Bash):**
```bash
source venv/Scripts/activate
```

**Windows (CMD):**
```bash
venv\Scripts\activate
```

**Linux/macOS:**
```bash
source venv/bin/activate
```

### 3. Install Backend Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite

GROQ_API_KEY=
GROQ_MODEL=llama-3.3-70b-versatile
```

Add any additional provider configuration required by your implementation.

**Important:** Never commit your `.env` file or expose API keys publicly.

### 5. Start the Backend

```bash
python app.py

uvicorn app:app --reload --port 5050
```

### 6. Set Up the Frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the local URL displayed by Vite in your browser.

---

## How It Works

SHIELDGATE AI follows a multi-stage security analysis pipeline:

1. **Input Reception:** Receives user-provided prompts or documents.
2. **Threat Detection:** Scans content for suspicious instructions and known attack patterns.
3. **Sensitive Data Scanning:** Checks for credentials, API keys, tokens, and other sensitive information.
4. **Risk Evaluation:** Calculates a risk score based on detected security threats.
5. **AI-Assisted Analysis:** Uses configured LLM providers for additional security analysis where applicable.
6. **Security Decision:** Classifies the input as ALLOW, FLAG, or BLOCK.
7. **Redaction and Logging:** Redacts detected sensitive values and stores analysis records.

---

## Testing

Run the automated tests using:

```bash
pytest
```

---

## Project Objective

The objective of SHIELDGATE AI is to explore practical security mechanisms for AI-powered applications, particularly systems that process untrusted user input or external documents.

As organizations increasingly integrate Large Language Models into their workflows, protecting these systems against prompt injection, information leakage, and malicious inputs becomes increasingly important.

SHIELDGATE AI demonstrates how rule-based security mechanisms, risk assessment, AI-assisted analysis, and model-provider flexibility can work together to create a security layer for LLM-powered applications.

---

## Future Scope

- Advanced prompt injection detection using contextual analysis.
- Customizable security policies and detection rules.
- Support for additional LLM providers.
- Role-based access control and authentication.
- Real-time security monitoring and analytics.
- Integration with industrial AI workflows and enterprise applications.
- Comprehensive adversarial testing and security benchmarking.

---

## 👨‍💻 Developer

**Pranay Patil**

Computer Science Engineering Student

GitHub: [Pranay-Pandurang-Patil](https://github.com/Pranay-Pandurang-Patil)

---

## Disclaimer

SHIELDGATE AI is an experimental AI security project developed for educational, research, and demonstration purposes.

Its detection mechanisms are not guaranteed to identify every prompt injection attack or security threat. It should not be considered a complete replacement for enterprise security controls, access management, or human security review.

---
