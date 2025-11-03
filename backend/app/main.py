# backend/app/main.py
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import shutil
import os
import traceback
from typing import List, Dict, Any

from .tools.code_assistant_tool import process_code_query
from .tools.diagram_generator_tool import generate_diagram
from .tools.employee_db_tool import answer_employee_question
from .tools.pdf_qa_tool import answer_pdf_question, load_pdf_context

app = FastAPI(title="Unified AI Assistant Backend")

app.mount("/diagram_generator/output", StaticFiles(directory="diagram_generator/output"), name="diagrams")
os.makedirs("temp_uploads", exist_ok=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- State Management ---
# This single dictionary now acts as a simple cache for the last uploaded PDF.
# The frontend's state is the primary source of truth.
pdf_context_cache = {}

# --- Pydantic Models ---
class ChatRequest(BaseModel):
    message: str
    history: List[Dict[str, Any]]
    # --- NEW: Receive the PDF status from the frontend ---
    pdf_uploaded: bool = False

# --- API Endpoints ---
@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    message = request.message.lower()

    try:
        # --- NEW: More robust router using frontend state ---
        is_pdf_query = "pdf" in message or "document" in message or "summarize" in message

        if "diagram" in message or "flowchart" in message or "draw" in message:
            result = generate_diagram(request.message)
            return {"answer": result, "type": "image_path"}

        elif "employee" in message or "salary" in message or "department" in message:
            result = answer_employee_question(request.message)
            return {"answer": result, "type": "text"}

        # Check if the frontend says a PDF is uploaded AND the query is about a PDF
        elif request.pdf_uploaded and is_pdf_query:
             result = answer_pdf_question(request.message, request.history)
             return {"answer": result, "type": "text"}

        else:
            result = process_code_query(request.message)
            return {"answer": result, "type": "text"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/upload_pdf")
async def upload_pdf_endpoint(file: UploadFile = File(...)):
    upload_dir = "temp_uploads"
    safe_filename = os.path.basename(file.filename)
    temp_file_path = os.path.join(upload_dir, safe_filename)

    try:
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # This function populates our simple backend cache
        load_pdf_context(temp_file_path, pdf_context_cache)

        os.remove(temp_file_path)

        return {"message": f"PDF '{safe_filename}' uploaded and processed successfully."}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process PDF: {str(e)}")