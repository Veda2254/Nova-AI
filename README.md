# Nova AI: Multi-Tool AI Assistant

Nova AI is an intelligent, multi-modal assistant built with a FastAPI backend and a React frontend. It leverages local large language models (LLMs) via Ollama and the LangChain framework to provide a suite of powerful tools through a single chat interface.

The frontend features a clean, responsive design with a dynamic 3D cube animation background powered by GSAP.

<img width="1919" height="906" alt="Screenshot 2025-09-26 114549" src="https://github.com/user-attachments/assets/bc00117f-0658-4cdc-a4fd-35c828842e2c" />


## Features

* **PDF Question-Answering:** Upload a PDF document and ask questions about its content. The system uses an advanced Retrieval-Augmented Generation (RAG) pipeline.
* **Diagram Generation:** Create `graphviz` flowcharts, architecture diagrams, and more by describing them in natural language (e.g., "draw a flowchart for a login process").
* **Employee Database Q&A:** Connects to a MySQL database (`company_db`) to answer questions about employees, salaries, and departments using natural language.
* **AI Code Assistant:** Get explanations for code snippets, debug assistance, or generate new code.
* **Dynamic Tool Routing:** The FastAPI backend intelligently routes your query to the correct tool based on keywords (e.g., "pdf", "diagram", "employee").

## Tech Stack

### Backend
* **Framework:** FastAPI
* **LLM Service:** Ollama
* **LLM Models:** `gemma3:4b` (generation), `nomic-embed-text` (embeddings)
* **AI Framework:** LangChain (LCEL, agents, retrievers)
* **PDF Q&A Pipeline:**
    * **Loader:** `PyPDFLoader`
    * **Vector Store:** `DocArrayInMemorySearch` (for semantic search)
    * **Keyword Retriever:** `BM25Retriever`
    * **Retriever:** `EnsembleRetriever` (combining semantic and keyword search)
* **Database Tool:** MySQL (`mysql-connector-python`), Pandas
* **Diagram Tool:** `graphviz`

### Frontend
* **Framework:** React.js
* **Animation:** `gsap` (GreenSock Animation Platform)
* **Markdown:** `react-markdown`
* **Styling:** CSS

## Project Structure

* **nova-ai/**
    * `.gitignore`
    * **backend/**
        * `requirements.txt`
        * `temp_uploads/`
        * `diagram_generator/output/`
        * **app/**
            * `main.py`
            * **tools/**
                * `code_assistant_tool.py`
                * `diagram_generator_tool.py`
                * `employee_db_tool.py`
                * `pdf_qa_tool.py`
    * **frontend/**
        * `package.json`
        * `package-lock.json`
        * **public/**
            * `index.html`
        * **src/**
            * `App.js`
            * `App.css`
            * `Cubes.js`
            * `Cubes.css`
            * `index.js`
            * `index.css`
            * `SendIcon.js`

## Setup & Installation

### 1. Backend

**Prerequisites:**
* Python 3.8+
* [Ollama](https://ollama.com/) installed and running.
* A running MySQL server.

1.  **Clone the repository:**
    ```bash
    git clone [https://github.com/veda2254/nova-ai.git](https://github.com/veda2254/nova-ai.git)
    cd nova-ai/backend
    ```

2.  **Create a virtual environment and install dependencies:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows: .\venv\Scripts\activate
    pip install -r requirements.txt
    ```

3.  **Pull the required Ollama models:**
    ```bash
    ollama pull gemma3:4b
    ollama pull nomic-embed-text
    ```

4.  **Set up the Employee Database (Optional):**
    * Ensure your MySQL server is running.
    * Update the `DB_CONFIG` in `backend/app/tools/employee_db_tool.py` with your credentials.
    * Create the `company_db` database and an `employees` table.

### 2. Frontend

1.  **Navigate to the frontend directory:**
    ```bash
    cd ../frontend
    ```

2.  **Install Node.js dependencies:**
    ```bash
    npm install
    ```

## How to Run

1.  **Start the Backend Server:**
    * From the `backend/` directory:
    ```bash
    uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
    ```
    * The API will be live at `http://127.0.0.1:8000`.

2.  **Start the Frontend React App:**
    * From the `frontend/` directory (in a new terminal):
    ```bash
    npm start
    ```
    * The app will open in your browser at `http://localhost:3000`.

## API Endpoints

The FastAPI server exposes the following endpoints:

* **`POST /api/chat`**: The main endpoint for all chat interactions.
    * **Body**:
        ```json
        {
          "message": "Your query string",
          "history": [],
          "pdf_uploaded": true/false
        }
        ```
* **`POST /api/upload_pdf`**: Handles PDF file uploads.
    * **Body**: `multipart/form-data` with a `file` field.
* **`GET /diagram_generator/output/{filename}`**: Static route to serve generated diagram images.
