
# AI-Powered Online Examination System (OES)

This is a premium, modern Online Examination System with smart AI analytics powered by Google Gemini.

## Features
- **Admin Dashboard**: Create tests, manage questions, AI-powered question generation, and detailed analytics.
- **Student Dashboard**: Attempt exams, view history, and get AI-driven performance insights.
- **AI Features**:
  - Automatic Question Generation (MCQ, FIB, TF, Descriptive).
  - AI-Powered Evaluation for Descriptive answers.
  - Smart Performance Insights for students.
- **Security**: Fullscreen mode, tab switch detection, copy-paste disabled, and timer auto-submit.
- **UI/UX**: Glassmorphism design, Dark/Light mode, responsive layout, and Chart.js integration.

## Tech Stack
- **Frontend**: HTML5, CSS3 (Glassmorphism), JavaScript (Vanilla).
- **Backend**: Flask (Python).
- **Database**: MySQL.
- **AI**: Google Gemini API.

## Setup Instructions
1.  **Prerequisites**:
    - Python 3.x installed.
    - MySQL Server installed and running.
2.  **Configuration**:
    - Open `config.py` and verify MySQL credentials.
    - (Already configured with provided credentials).
3.  **Install Dependencies**:
    ```bash
    pip install flask mysql-connector-python google-generativeai flask-bcrypt flask-session
    ```
4.  **Run the Project**:
    ```bash
    python app.py
    ```
5.  **Access**:
    - Open `http://127.0.0.1:5000` in your browser.
    - Register as 'Admin' or 'Student'.
    - If it's the first time, the system will automatically create the `oes_db` database and necessary tables.

## Project Structure
- `app.py`: Main application logic.
- `database.py`: Database connection and initialization.
- `ai_module.py`: Gemini API integration for generation and insights.
- `templates/`: HTML files for UI.
- `static/`: CSS and JS files for styling and interactivity.
