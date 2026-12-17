# CareFlow AI
### Intelligent Hospital Workforce Management

CareFlow AI is an AI-powered workforce scheduling prototype
designed to optimize hospital staffing, reduce administrative
work, and assist managers with scheduling decisions.

## Application Preview

### Optimized Workforce Dashboard

![CareFlow Dashboard](Dashboard.png)

The dashboard displays complete weekly shift coverage
across 12 simulated healthcare employees.

### AI-Assisted Employee Replacement

![AI Replacement](ai-replacement.png)

The AI assistant recommends an eligible replacement,
calculates projected working hours, and requires
manager approval before updating the schedule.

## Project Highlights

- 100% shift coverage in a 42-shift simulated schedule
- 12 simulated healthcare employees
- 21 automated tests passed
- Locally hosted AI model with no external API fees
- Human-in-the-loop approval for scheduling changes

## Key Features

- Automated workforce scheduling
- Mathematical scheduling optimization
- Natural-language AI assistant
- Employee call-out management
- Eligible replacement recommendations
- Manager approval workflows
- Activity logging and coverage monitoring

## Technologies

| Technology | Purpose |
|---|---|
| Python | Backend development |
| SciPy MILP | Scheduling optimization |
| Ollama | Local AI hosting |
| Qwen3 | Natural-language interpretation |
| REST API | Frontend and backend communication |
| HTML, CSS, JavaScript | Interactive dashboard |
| unittest | Automated testing |

## System Architecture

```mermaid
flowchart TD
    A[Hospital Administrator] --> B[Web Dashboard]
    B --> C[Python REST API]
    C --> D[AI Agent]
    D --> E[Ollama and Qwen3]
    D --> F[Scheduling Engine]
    F --> G[Constraint Validation]
    G --> H[Proposed Scheduling Action]
    H --> I[Manager Approval]
    I --> B
```

## Installation

### Prerequisites

- Python 3.11 or newer
- Ollama

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Download the AI model:

```bash
ollama pull qwen3:4b-instruct
```

Start the application:

```bash
python app.py
```

Open http://127.0.0.1:8765 in your browser.

## Example AI Commands

- Generate an optimized weekly schedule
- What is our current schedule coverage?
- List all hospital employees
- Report call-out for Wednesday morning RN
- Find replacements for Wednesday morning RN
- Fill Wednesday morning RN

## Testing

Run the automated test suite:

```bash
python -m unittest -v
```

The test suite covers schedule optimization, constraint
validation, AI intent routing, employee replacement,
proposal approval, and outdated proposal protection.

## Future Improvements

- Persistent database integration
- Employee and manager authentication
- Multi-department scheduling
- Advanced workload and cost optimization
- Notifications and reporting

## Project Status

Functional portfolio MVP using fictional hospital data.
Not intended for production healthcare operations.

Developed with AI-assisted programming, iterative testing,
and local deployment.
