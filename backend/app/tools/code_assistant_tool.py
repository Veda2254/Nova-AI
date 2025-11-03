# code_assistant_tool.py

import traceback
from langchain_ollama import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate, HumanMessagePromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Load model
llm = OllamaLLM(model="gemma3:4b")

# --- System + Human prompt for consistent coding assistance ---
system_prompt = SystemMessagePromptTemplate.from_template(
    "You are an expert coding assistant. "
    "You explain code clearly, provide working examples when needed, and always format code properly. "
    "If the query is ambiguous, ask clarifying questions before answering."
)

human_prompt = HumanMessagePromptTemplate.from_template("{input}")

# Create a ChatPromptTemplate
code_prompt = ChatPromptTemplate.from_messages([system_prompt, human_prompt])

# Chain LLM with parser
code_chain = code_prompt | llm | StrOutputParser()

def process_code_query(query: str) -> str:
    """
    Processes a coding-related query using the LLM assistant.
    Provides helpful, clear, and structured responses.
    """
    try:
        print("\n--- CODE ASSISTANT STARTED ---")
        print(f"[1] User Query: {query}")

        response = code_chain.invoke({"input": query})

        print("[2] Raw Response Received from LLM")
        print(f"---\n{response}\n---")
        print("--- CODE ASSISTANT FINISHED ---\n")
        return response

    except Exception as e:
        print(f"❌ Exception in process_code_query: {e}")
        traceback.print_exc()
        return f"❌ Code assistant error: {e}"