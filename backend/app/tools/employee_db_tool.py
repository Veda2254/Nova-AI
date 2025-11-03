# employee_db_tool.py
# (Complete file — original structure preserved, only additions/improvements made)

import mysql.connector
import pandas as pd
import json
from langchain_ollama import OllamaLLM
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
import re
from typing import Optional, Tuple, List, Dict, Any

# --- Database Config ---
DB_CONFIG = {
    "host": "localhost",
    "user": "root",        # Change if needed
    "password": "Veda@2254",
    "database": "company_db"
}

def get_connection():
    return mysql.connector.connect(**DB_CONFIG)

# --- Lightweight conversation memory for follow-ups ---
last_context = {
    "last_sql": None,     # last SQL string executed
    "last_action": None,  # READ / AGGREGATE / ...
    "last_df": None,      # pandas DataFrame of last result
    "last_focus": None    # int index pointing to current row in last_df
}

# ---------- Helpers for natural language ----------
def _format_single_employee(emp: dict) -> str:
    """Formats a full employee record into a readable card."""
    return (
        f"Employee: {emp.get('name','N/A')} "
        f"({emp.get('role','N/A')}, {emp.get('department','N/A')})\n"
        f"Salary: {emp.get('salary','N/A')}\n"
        f"Joining Date: {emp.get('joining_date','N/A')}\n"
        f"Type: {emp.get('employee_type','N/A')}\n"
        f"Manager ID: {emp.get('manager_id','N/A')}"
    )

def _format_natural_language_answer(df: pd.DataFrame, data_from_llm: dict) -> str:
    """Formats a single-row, single-field query into a natural sentence."""
    name = data_from_llm.get("name")
    field = data_from_llm.get("field")

    if df.empty or field not in df.columns:
        return f"I couldn't find that information for {name}."

    row = df.iloc[0].to_dict()
    display_name = row.get('name', name)
    value = row[field]

    return f"{display_name}'s {field.replace('_', ' ')} is {value}."

def _nl_summary(df: pd.DataFrame) -> str:
    """Generate a compact, human summary for multi-row results."""
    lines = []
    n = len(df)
    lines.append(f"Found {n} employee{'s' if n!=1 else ''}.")

    if "department" in df.columns and not df["department"].isna().all():
        dept_counts = df["department"].value_counts().to_dict()
        dept_part = ", ".join([f"{k} ({v})" for k, v in dept_counts.items()])
        lines.append(f"By department: {dept_part}")

    if "role" in df.columns and not df["role"].isna().all():
        role_counts = df["role"].value_counts().to_dict()
        role_part = ", ".join([f"{k} ({v})" for k, v in role_counts.items()])
        lines.append(f"By role: {role_part}")

    if "salary" in df.columns and pd.api.types.is_numeric_dtype(df["salary"]):
        avg = round(float(df["salary"].mean()), 2)
        mn = int(df["salary"].min())
        mx = int(df["salary"].max())
        lines.append(f"Salary — avg: {avg}, range: {mn}–{mx}")

    if "name" in df.columns:
        names = ", ".join(df["name"].astype(str).tolist()[:3])
        lines.append(f"Examples: {names}")

    preview = df.head(50).to_string(index=False)
    lines.append("\nHere's the full result (up to 50 rows):\n" + preview)
    return "\n".join(lines)

def _one_col_aggregation_to_text(df: pd.DataFrame) -> str:
    """Formats the result of an aggregation query."""
    if df.empty:
        return "No results found for the aggregation."
    if 'count' in df.columns:
        count = df.iloc[0]['count']
        return f"There are {count} employees who match that criteria."
    col = df.columns[0]
    val = df.iloc[0, 0]
    return f"The result is: {val}"


def _apply_followup(instruction: str) -> str:
    """Act on last_context based on a follow-up instruction."""
    df = last_context.get("last_df")
    if df is None or df.empty:
        return "No previous result to refer to. Ask a fresh question."

    if any(keyword in instruction.lower() for keyword in ["show", "list", "who are they", "their list"]):
        return df.to_string(index=False)
        
    instruction = instruction.lower()
    focus = last_context.get("last_focus")

    if focus is None:
        focus = 0

    if any(k in instruction for k in ["first", "start", "top"]):
        focus = 0
    elif any(k in instruction for k in ["last", "bottom", "end"]):
        focus = len(df) - 1
    elif any(k in instruction for k in ["next", "second", "after", "forward"]):
        focus = min(focus + 1, len(df) - 1)
    elif any(k in instruction for k in ["previous", "prev", "back"]):
        focus = max(focus - 1, 0)

    last_context["last_focus"] = focus
    row = df.iloc[focus].to_dict()

    if "manager" in instruction:
        manager_id = row.get("manager_id")
        if not manager_id or (isinstance(manager_id, float) and pd.isna(manager_id)):
            return f"{row.get('name','This employee')} has no manager assigned."
        try:
            with get_connection() as conn:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT * FROM employees WHERE id = %s", (int(manager_id),))
                manager_data = cursor.fetchall()
                mdf = pd.DataFrame(manager_data)
            if mdf.empty:
                return "Manager not found in the database."
            return "Manager details:\n" + _format_single_employee(mdf.iloc[0].to_dict())
        except Exception as e:
            return f"Could not fetch manager details: {e}"

    if any(k in instruction for k in ["only", "just", "show"]):
        wanted = []
        col_map = {
            "name": "name", "names": "name",
            "role": "role", "title": "role",
            "department": "department", "team": "department",
            "salary": "salary", "pay": "salary", "comp": "salary",
            "date": "joining_date", "joining": "joining_date", "joined": "joining_date",
            "type": "employee_type"
        }
        for token, col in col_map.items():
            if token in instruction and col not in wanted:
                wanted.append(col)
        if wanted:
            present_cols = [c for c in wanted if c in df.columns]
            if not present_cols:
                return "I couldn't find those fields in the previous result."
            subset = df[present_cols]
            return "Here you go:\n" + subset.to_string(index=False)

    return _format_single_employee(row)

def _escape_like(s: str) -> str:
    """Escape % and _ for LIKE queries."""
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

def _build_safe_name_like_sql(name: str) -> Tuple[str, List[Any]]:
    """Fallback LIKE query for names. Escapes LIKE wildcards."""
    like = f"%{_escape_like(name)}%"
    return (
        "SELECT * FROM employees WHERE LOWER(name) LIKE LOWER(%s) ESCAPE '\\\\'",
        [like]
    )

# --- CRUD Functions (DB I/O) ---
def create_employee(name: str, salary: float, joining_date: str) -> str:
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO employees (name, salary, joining_date) VALUES (%s, %s, %s)",
                (name, salary, joining_date)
            )
            conn.commit()
        return f"Employee '{name}' added successfully."
    except Exception as e:
        return f"Error creating employee: {e}"

def read_employees(query: str, params: Optional[List[Any]] = None) -> pd.DataFrame:
    """Executes a SELECT query and returns a pandas DataFrame, with a LIKE fallback."""
    try:
        with get_connection() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(query, params if params else ())
            results = cursor.fetchall()
            df = pd.DataFrame(results)

        if df.empty:
            pattern_eq_name = r"WHERE\s+LOWER\(TRIM\(name\)\)\s*=\s*LOWER\(TRIM\(%s\)\)"
            if params and re.search(pattern_eq_name, query, flags=re.IGNORECASE):
                name_param = params[0] if params else ""
                like_sql, like_params = _build_safe_name_like_sql(str(name_param))

                with get_connection() as conn2:
                    cursor2 = conn2.cursor(dictionary=True)
                    cursor2.execute(like_sql, like_params)
                    results2 = cursor2.fetchall()
                    return pd.DataFrame(results2)

        return df

    except Exception as e:
        print(f"Error during read_employees: {e}")
        return pd.DataFrame()


def update_employee(field: str, new_value, name: str) -> str:
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE employees SET {field}=%s WHERE name=%s", (new_value, name))
            conn.commit()
        return f"Employee '{name}' updated: {field} set to {new_value}."
    except Exception as e:
        return f"Error updating employee: {e}"

def delete_employee(name: str) -> str:
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM employees WHERE name=%s", (name,))
            conn.commit()
        return f"Employee '{name}' deleted successfully."
    except Exception as e:
        return f"Error deleting employee: {e}"

# --- LLM for CRUD + Aggregates + Follow-ups ---
llm = OllamaLLM(model="gemma3:4b")

crud_prompt = PromptTemplate.from_template("""
You are an AI assistant for employee database management.
Your job is to convert natural language questions into a structured JSON plan. Do NOT generate SQL.

**Table: employees**
Columns:
- id
- name
- salary
- joining_date
- department
- role
- employee_type
- manager_id

Important notes:
- Always use the column `role` for job titles like 'Tech Lead', 'Manager', etc.
- Map user questions like "Who is the HR manager?" to a filter where `role` is 'HR Manager'.
- For manager-related questions like "Who is X's manager?", use action "MANAGER_LOOKUP".
- For a follow-up question like "show the list", the action is FOLLOWUP.
- Be precise with numerical comparisons. "above 80000" means > 80000, "at least 80000" means >= 80000.
- For "How many..." questions, use the READ action to get the details, not AGGREGATE.
- Never hallucinate data. Use NULL or safe defaults if unsure.

---

Your output must always be valid JSON in this format:

{{
  "action": "CREATE | READ | UPDATE | DELETE | AGGREGATE | FOLLOWUP | MANAGER_LOOKUP",
  "name": "<employee name or null>",
  "salary": "<salary value or null>",
  "joining_date": "<joining date or null>",
  "field": "<field to update or query, e.g., 'salary', 'department' or null>",
  "new_value": "<new value for an update or null>",
  "operator": "<for numerical comparisons: '=', '>', '<', '>=', '<=' or 'CONTAINS' for text search or null>",
  "sql_query": null,
  "followup_instruction": "<only when action is FOLLOWUP>"
}}

---

### Examples

Q: How many managers are there?
A: {{
  "action": "READ",
  "name": null,
  "salary": null,
  "joining_date": null,
  "field": "role",
  "new_value": "Manager",
  "operator": "CONTAINS",
  "sql_query": null,
  "followup_instruction": null
}}

Q: Who is Aditya's manager?
A: {{
  "action": "MANAGER_LOOKUP",
  "name": "Aditya",
  "salary": null,
  "joining_date": null,
  "field": null,
  "new_value": null,
  "operator": null,
  "sql_query": null,
  "followup_instruction": null
}}

Q: Show their list
A: {{
    "action": "FOLLOWUP",
    "followup_instruction": "show the list"
}}

---

User Request: {input}
""")

crud_chain = crud_prompt | llm | StrOutputParser()

# --- Main handler ---
def answer_employee_question(question: str):
    """
    Uses an LLM to generate a plan, and then the Python code builds and executes
    a final, safe SQL query.
    """
    try:
        # --- HEURISTIC FOLLOW-UP DETECTOR ---
        if last_context.get("last_df") is not None and any(keyword in question.lower() for keyword in ["show their list", "list them", "show the list"]):
            print("Heuristic Follow-up Detected.")
            return _apply_followup(question)

        # 1. Get JSON plan from LLM
        parsed = crud_chain.invoke({"input": question}).strip()
        print(f"\nRaw LLM Output:\n{parsed}\n")

        m = re.search(r"\{[\s\S]*\}", parsed)
        if not m:
            return f"Could not find JSON in LLM response:\n{parsed}"
        json_str = m.group(0)

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            return f"JSON parsing error: {e}\nResponse:\n{json_str}"

        print(f"Parsed JSON: {json.dumps(data, ensure_ascii=False)}\n")

        action = (data.get("action") or "").upper()

        if action == "CREATE":
            return create_employee(
                data.get("name"),
                float(data["salary"]) if data.get("salary") not in [None, ""] else None,
                data.get("joining_date")
            )

        elif action in ["READ", "AGGREGATE"]:
            sql_query, params = "", []
            name_from_llm = data.get("name")
            field_from_llm = data.get("field")
            value_from_llm = data.get("new_value")
            operator_from_llm = data.get("operator", "=")
            text_fields = ["role", "department", "employee_type"]

            if action == "AGGREGATE":
                select_clause = "SELECT COUNT(*) as count"
            else:
                select_clause = "SELECT *"
            
            from_clause = " FROM employees"
            where_clause = ""
            
            if name_from_llm:
                where_clause = " WHERE LOWER(TRIM(name)) = LOWER(TRIM(%s))"
                params = [name_from_llm]
            elif field_from_llm and value_from_llm:
                if field_from_llm in text_fields:
                    if operator_from_llm and 'CONTAIN' in operator_from_llm.upper():
                        where_clause = f" WHERE LOWER({field_from_llm}) LIKE LOWER(%s)"
                        params = [f"%{value_from_llm}%"]
                    else:
                        where_clause = f" WHERE LOWER(TRIM({field_from_llm})) = LOWER(TRIM(%s))"
                        params = [value_from_llm]
                else:
                    where_clause = f" WHERE {field_from_llm} {operator_from_llm} %s"
                    
                    if field_from_llm == 'salary':
                        try:
                            params = [float(value_from_llm)]
                        except ValueError:
                            return "Invalid salary value provided."
                    elif field_from_llm in ['id', 'manager_id']:
                        try:
                            params = [int(value_from_llm)]
                        except ValueError:
                            return "Invalid ID value provided."
                    else:
                        params = [value_from_llm]

            sql_query = select_clause + from_clause + where_clause
            print(f"Executing SQL for data: {sql_query} with params: {params}")
            df = read_employees(sql_query, params=params)
            
            last_context['last_action'] = action
            last_context['last_sql'] = sql_query

            if df.empty:
                return "No results found."

            if action == "AGGREGATE":
                return _one_col_aggregation_to_text(df)

            last_context['last_df'] = df
            
            if len(df) == 1:
                is_specific_field_query = (
                    name_from_llm and 
                    field_from_llm and 
                    field_from_llm not in ["name", None] and
                    not any(keyword in question.lower() for keyword in ["details", "information", "info", "about", "tell me"])
                )
                
                if is_specific_field_query:
                    return _format_natural_language_answer(df, data)
                else:
                    return _format_single_employee(df.iloc[0].to_dict())
            
            return df.to_dict('records')

        elif action == "MANAGER_LOOKUP":
            name_from_llm = data.get("name")
            if not name_from_llm:
                return "Please specify which employee's manager you want to find."
            
            try:
                with get_connection() as conn:
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute(
                        "SELECT name, manager_id FROM employees WHERE LOWER(TRIM(name)) = LOWER(TRIM(%s))", 
                        (name_from_llm,)
                    )
                    employee_data = cursor.fetchone()
                
                if not employee_data:
                    return f"Employee '{name_from_llm}' not found."
                
                manager_id = employee_data.get("manager_id")
                if not manager_id or (isinstance(manager_id, float) and pd.isna(manager_id)):
                    return f"{employee_data['name']} has no manager assigned."
                
                with get_connection() as conn:
                    cursor = conn.cursor(dictionary=True)
                    cursor.execute(
                        "SELECT name, role, department FROM employees WHERE id = %s", 
                        (int(manager_id),)
                    )
                    manager_data = cursor.fetchone()
                
                if not manager_data:
                    return f"Manager with ID {manager_id} not found in the database."
                
                return f"{employee_data['name']}'s manager is {manager_data['name']} ({manager_data.get('role', 'Unknown Role')}, {manager_data.get('department', 'Unknown Dept')})."
                
            except Exception as e:
                return f"Error looking up manager: {e}"

        elif action == "UPDATE":
            return update_employee(data.get("field"), data.get("new_value"), data.get("name"))

        elif action == "DELETE":
            return delete_employee(data.get("name"))

        elif action == "FOLLOWUP":
            instruction = data.get("followup_instruction") or ""
            return _apply_followup(instruction)

        else:
            return "Sorry, I couldn't understand your request."

    except Exception as e:
        return f"Employee DB error: {e}"