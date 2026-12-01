
"""
Rafeeq tools:
- search_docs: semantic search across the procedure documents
- list_services: list the procedures available in the knowledge base
- get_service_details: retrieve the chunks belonging to a selected procedure
"""

import ast
import operator
import re
from pathlib import Path

import answer
import config
import rag


# ------------------------------------------------------------
# Tool 1: Search the knowledge base
# ------------------------------------------------------------

def search_docs(query):
    """Search procedure documents and return relevant passages with source IDs."""
    hits = [
        hit for hit in rag.search_docs(query, k=config.TOP_K)
        if hit["score"] >= config.MIN_SCORE
    ]

    if not hits:
        return "No matching documents were found."

    return answer.format_sources(hits)


# ------------------------------------------------------------
# Tool 2: List available procedures
# ------------------------------------------------------------

def list_services():
    """List the procedure documents available to Rafeeq."""
    documents = rag.load_documents()

    if not documents:
        return "No procedure documents are currently available."

    names = []
    for doc in documents:
        title = Path(doc["source"]).stem.replace("_", " ").replace("-", " ")
        names.append(f"- {title} ({doc['source']})")

    return "Available procedures:\n" + "\n".join(names)


# ------------------------------------------------------------
# Tool 3: Retrieve a specific procedure
# ------------------------------------------------------------

def get_service_details(service_name):
    """Retrieve a procedure using its Arabic or English name."""
    store = rag.get_store()
    query = service_name.strip().lower()

    if not query:
        return "Please provide a procedure name."

    aliases = {
        "إصدار شهادة وفاة": "01_Death_Certificate_Issuance.txt",
        "إصدار شهادة الوفاة": "01_Death_Certificate_Issuance.txt",
        "death certificate issuance": "01_Death_Certificate_Issuance.txt",

        "عرض شهادة الوفاة": "02_Death_Certificate_View.txt",
        "view death certificate": "02_Death_Certificate_View.txt",

        "تعديل بيانات شهادة الوفاة": "03_Death_Certificate_Amendment.txt",
        "death certificate amendment": "03_Death_Certificate_Amendment.txt",

        "شهادة وفاة بدل مفقود": "04_Death_Certificate_Lost_Replacement.txt",
        "lost death certificate replacement": "04_Death_Certificate_Lost_Replacement.txt",

        "شهادة وفاة بدل تالف": "05_Death_Certificate_Damaged_Replacement.txt",
        "damaged death certificate replacement": "05_Death_Certificate_Damaged_Replacement.txt",

        "حساب المواريث": "06_Inheritance_Calculator.txt",
        "inheritance calculator": "06_Inheritance_Calculator.txt",

        "الاستعلام عن وثيقة حصر الورثة": "07_Heirs_Inventory_Document_Inquiry.txt",
        "heirs inventory document inquiry": "07_Heirs_Inventory_Document_Inquiry.txt",

        "إصدار حصر الورثة": "08_Heirs_Inventory_Issuance.txt",
        "issuance of heirs inventory": "08_Heirs_Inventory_Issuance.txt",

        "إضافة وارث في طلبات تنفيذ مورثه": "09_Add_Heir_To_Enforcement_Requests.txt",
        "adding an heir to enforcement requests": "09_Add_Heir_To_Enforcement_Requests.txt",

        "إضافة مولود لوثيقة ورثة": "10_Add_Newborn_To_Heirs_Document.txt",
        "adding a newborn to an heirs document": "10_Add_Newborn_To_Heirs_Document.txt",

        "طلب رقمنة وثيقة حصر الورثة": "11_Digitize_Heirs_Inventory_Document.txt",
        "digitize heirs inventory document": "11_Digitize_Heirs_Inventory_Document.txt",

        "إصدار حصر تركة": "12_Estate_Inventory.txt",
        "estate inventory issuance": "12_Estate_Inventory.txt",

        "قسمة تركة اتفاقية": "13_Consensual_Estate_Division.txt",
        "consensual estate division": "13_Consensual_Estate_Division.txt",

        "طلب توصيل شهادة وفاة": "14_Death_Certificate_Delivery.txt",
        "death certificate delivery": "14_Death_Certificate_Delivery.txt",
    }

    target = aliases.get(query)

    matching_sources = []

    for chunk in store["chunks"]:
        source = chunk["source"]
        title = Path(source).stem.replace("_", " ").replace("-", " ").lower()

        if target and source == target:
            if source not in matching_sources:
                matching_sources.append(source)
        elif not target and (query in title or query in source.lower()):
            if source not in matching_sources:
                matching_sources.append(source)

    if not matching_sources:
        return (
            f"No exact procedure match was found for '{service_name}'. "
            "Use list_services to see available procedures, "
            "or search_docs to search by topic."
        )

    results = []

    for source in matching_sources:
        for chunk in store["chunks"]:
            if chunk["source"] == source:
                results.append(
                    f"[{chunk['id']}]\n{chunk['text']}"
                )

    return "\n\n".join(results[:8])



# ------------------------------------------------------------
# Tool registry
# ------------------------------------------------------------

TOOLS = {
    "search_docs": {
        "function": search_docs,
        "description": (
            "Search the Rafeeq procedure documents by meaning or topic. "
            "Returns relevant passages with citation IDs."
        ),
        "args": {"query": str},
    },
    "list_services": {
        "function": list_services,
        "description": (
            "List the procedure documents available in Rafeeq's knowledge base."
        ),
        "args": {},
    },
    "get_service_details": {
        "function": get_service_details,
        "description": (
            "Retrieve the contents of a specific procedure document. "
            "Use a procedure name or filename from list_services."
        ),
        "args": {"service_name": str},
    },
}


def describe_registry(registry):
    """Describe the registered tools for the language model."""
    lines = []

    for name, tool in registry.items():
        args = ", ".join(
            f"{arg}: {kind.__name__}"
            for arg, kind in tool["args"].items()
        )
        lines.append(f"- {name}({args}): {tool['description']}")

    return "\n".join(lines)


def describe_tools():
    return describe_registry(TOOLS)


def validate_call(call):
    """Validate the tool name and arguments before execution."""
    if not isinstance(call, dict):
        return "Tool call must be a JSON object."

    tool_name = call.get("tool")
    if tool_name not in TOOLS:
        return f"Unknown tool: {tool_name}"

    args = call.get("args", {})
    if not isinstance(args, dict):
        return "Tool arguments must be a JSON object."

    expected = TOOLS[tool_name]["args"]

    missing = set(expected) - set(args)
    extra = set(args) - set(expected)

    if missing:
        return f"Missing arguments: {', '.join(sorted(missing))}"

    if extra:
        return f"Unexpected arguments: {', '.join(sorted(extra))}"

    for name, expected_type in expected.items():
        if not isinstance(args[name], expected_type):
            return f"Argument '{name}' must be {expected_type.__name__}."

    return None


def run_tool(call):
    """Run a validated tool and return its output as text."""
    tool = TOOLS[call["tool"]]

    try:
        return str(tool["function"](**call.get("args", {})))
    except Exception as error:
        return f"Error from {call['tool']}: {error}"
