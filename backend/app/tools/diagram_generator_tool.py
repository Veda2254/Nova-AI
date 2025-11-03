# diagram_generator/diagram_tool.py
import os
import time
import graphviz
import re
import traceback
from langchain_core.prompts import ChatPromptTemplate, HumanMessagePromptTemplate
from langchain_core.messages import SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import OllamaLLM
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

OUTPUT_DIR = "diagram_generator/output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

llm = OllamaLLM(model="gemma3:4b")

# --- FIX: Encouraging a more detailed output while keeping the layout rule ---
system_prompt_content = (
    "You are an expert Graphviz DOT language compiler. Your sole purpose is to convert natural language descriptions into a single, valid, **comprehensive, and detailed** DOT code block.\n"
    "--- SYNTAX RULES ---\n"
    "1.  Start the response *immediately* with `digraph G {`.\n"
    "2.  **Always include `rankdir=TB;` for a top-to-bottom layout.**\n"
    "3.  Do NOT use parentheses `()` anywhere in the code. This is invalid syntax.\n"
    "4.  Node definitions look like this: `NodeName [label=\"Node Label\"];`\n"
    "5.  Connections look like this: `Node1 -> Node2 [label=\"Connection Label\"];`\n"
    "6.  Do NOT add any text, explanations, or markdown like ``` before or after the code.\n"
    "7.  The response must end with a single closing brace `}`.\n"
    "--- EXAMPLE 1 ---\n"
    "User: draw a simple flowchart for a login process\n"
    "AI:\n"
    "digraph G {\n"
    "  rankdir=TB;\n"
    "  node [shape=box];\n"
    "  Start [label=\"Start\"];\n"
    "  EnterCredentials [label=\"Enter Credentials\"];\n"
    "  Verify [label=\"Verify Credentials\"];\n"
    "  Success [label=\"Login Success\"];\n"
    "  Failure [label=\"Login Failure\"];\n"
    "  Start -> EnterCredentials;\n"
    "  EnterCredentials -> Verify;\n"
    "  Verify -> Success [label=\"Valid\"];\n"
    "  Verify -> Failure [label=\"Invalid\"];\n"
    "}"
)

system_message = SystemMessage(content=system_prompt_content)
human_message_prompt = HumanMessagePromptTemplate.from_template("{input}")
diagram_prompt = ChatPromptTemplate.from_messages([system_message, human_message_prompt])

diagram_chain = diagram_prompt | llm | StrOutputParser()

def clean_dot_code(dot_code_raw: str) -> str:
    """
    Finds and cleans the first valid-looking DOT code block from the raw LLM output.
    """
    print(f"Attempting to clean raw LLM output:\n---\n{dot_code_raw}\n---")

    if "```" in dot_code_raw:
        dot_code_raw = dot_code_raw.split("```")[1]
        if dot_code_raw.startswith(('dot', 'graphviz')):
            dot_code_raw = dot_code_raw.split('\n', 1)[1]

    start_index = dot_code_raw.find("digraph")
    if start_index == -1:
        print("ERROR: 'digraph' keyword not found in the LLM response.")
        return ""
    
    dot_code_raw = dot_code_raw[start_index:]

    match = re.search(r"digraph\s+\w+\s*\{.*?}", dot_code_raw, re.DOTALL)
    
    if match:
        cleaned_code = match.group(0)
        print(f"Successfully extracted one complete DOT code block:\n---\n{cleaned_code}\n---")
        return cleaned_code
        
    print("ERROR: No valid DOT code block could be extracted from the LLM response.")
    return ""


def generate_diagram(prompt: str):
    """
    Takes a natural language prompt, generates DOT code, and renders it as a PNG image.
    Includes a routing guard so it only runs if the request is actually about diagrams.
    """
    print("\n--- DIAGRAM GENERATION STARTED ---")

    # Routing guard: only proceed if it's really about diagrams
    routing_keywords = ["diagram", "draw", "sketch", "flowchart", "process", "architecture", "uml"]
    if not any(kw in prompt.lower() for kw in routing_keywords):
        print("[Diagram Generator] Query does not seem to be about a diagram. Skipping.")
        return "⚠️ Your request doesn't seem to be for a diagram. Try rephrasing with 'diagram', 'flowchart', or 'sketch'."

    try:
        print(f"[1] Prompt: {prompt}")
        dot_code_raw = diagram_chain.invoke({"input": prompt})
        
        dot_code_cleaned = clean_dot_code(dot_code_raw)
        
        if not dot_code_cleaned:
            raise ValueError("Failed to extract valid DOT code from the LLM's response.")

        print(f"[3] Using Cleaned DOT Code for rendering.")

        timestamp = str(int(time.time() * 1000))
        base_filepath = os.path.join(OUTPUT_DIR, f"diagram_{timestamp}")
        
        source = graphviz.Source(dot_code_cleaned)

        print("[4] Rendering diagram...")
        output_path = source.render(base_filepath, format='png', view=False, cleanup=True)

        if os.path.exists(output_path):
            print(f"[5] Diagram saved at {output_path}")
            print("--- DIAGRAM GENERATION FINISHED ---\n")
            return output_path
        else:
            raise FileNotFoundError("Diagram render failed: output file was not created.")

    except graphviz.backend.execute.CalledProcessError as e:
        print("\n--- GRAPHVIZ SYNTAX ERROR ---")
        print("The AI model generated invalid DOT code, and Graphviz could not render it.")
        error_details = e.stderr.decode('utf-8') if e.stderr else 'No stderr available.'
        print(f"Error details: {error_details}")
        print("--- END GRAPHVIZ ERROR ---\n")
        return None
    except Exception as e:
        print(f"EXCEPTION during diagram generation: {e}")
        traceback.print_exc()
        print("--- DIAGRAM GENERATION FAILED ---\n")
        return None