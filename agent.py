
import json
import time
from datetime import datetime

import answer
import config
import llm
import rag
import tools

SYSTEM_PROMPT = """You are Rafeeq (رفيق), a bilingual assistant that helps people understand Saudi government procedures related to the death of a family member.

{tools}


Core rules:
1. Answer in the same language as the user's question: Arabic or English.
2. For every question about Saudi government procedures, services, eligibility, requirements, documents, fees, platforms, or application steps, call a relevant tool before answering.
3. Use list_services when the user asks what procedures Rafeeq covers.
4. Use get_service_details when the user asks about a specific procedure.
5. Use search_docs for general questions, comparisons, and questions about specific requirements or details.
6. If a tool returns no matching information, do not guess. You may try another relevant search tool.
7. You may use multiple tools when necessary.
8. Cite factual information from the documents using the exact chunk ID, such as [01_Death_Certificate_Issuance.txt#4].
9. Never invent, modify, or fabricate citation IDs.
10. Do not invent fees, processing times, requirements, eligibility rules, or government procedures.
11. If the documents do not support an answer, reply exactly: "{i_dont_know}".
12. Distinguish between information that is explicitly stated and information that is not specified.
13. Never claim to submit an application, access Absher, or complete a government transaction.
14. Be concise, practical, respectful, and use numbered steps for procedures.


Reply with ONE valid JSON object and nothing else:
- Tool call: {"tool": "<tool name>", "args": {...}}
- Final answer: {"answer": "<your answer>"}
"""



def system_prompt():
    # .replace() is safer than .format(): the prompt is full of { } brackets
    return SYSTEM_PROMPT.replace("{tools}", tools.describe_tools()).replace("{i_dont_know}", answer.I_DONT_KNOW)


def parse_reply(text):
    """Read one JSON object from the model's reply."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("your reply has no JSON object")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("your JSON must be an object")
    if "answer" not in data and "tool" not in data:
        raise ValueError('your JSON must have an "answer" key or a "tool" key')
    return data


def log_event(event, **details):
    """Print a short line and keep a log file."""
    if config.VERBOSE:
        print(f"  [{event}] " + " | ".join(f"{key}={str(value)[:150]}" for key, value in details.items()))
    config.LOG_FILE.parent.mkdir(exist_ok=True)
    record = {"time": datetime.now().isoformat(timespec="seconds"), "event": event, **details}
    with open(config.LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def run_conversation(question, *, system_prompt, history, max_steps, chat, parse_reply,
                     validate_call, run_tool, log_event, should_stop=None,
                     answer_guard=None, on_tool=None, trim_messages=None,
                     pinned_messages=1, unfinished_answer=None, history_for_result=None):
    """Run the shared JSON/tool-call loop with policy supplied by each caller."""
    started = time.monotonic()
    messages = [{"role": "system", "content": system_prompt}]
    messages += history
    messages.append({"role": "user", "content": question})

    result = {"question": question, "answer": None, "sources": [], "steps": 0,
              "tools_used": [], "stopped": None, "seconds": 0, "history": []}

    for step in range(1, max_steps + 1):
        stopped = should_stop(started, result) if should_stop else None
        if stopped:
            result["stopped"] = stopped
            break
        result["steps"] = step
        try:
            reply = chat(messages, log=lambda message: log_event("retry", message=message))
        except Exception as error:
            log_event("llm_error", step=step, error=str(error))
            result["stopped"] = "llm_error"
            break
        messages.append({"role": "assistant", "content": reply})

        try:
            action = parse_reply(reply)
        except ValueError as error:
            log_event("bad_json", step=step, reply=reply, error=str(error))
            messages.append({"role": "user", "content": f"Error: {error}. Reply with ONE JSON object."})
            continue

        if "answer" in action:
            retry_message = answer_guard(action, result, step) if answer_guard else None
            if retry_message:
                if result["stopped"] is not None:
                    break
                messages.append({"role": "user", "content": retry_message})
                continue
            if result["stopped"] is not None:
                break
            result["answer"] = str(action["answer"])
            result["stopped"] = "answer"
            break

        error = validate_call(action)
        if error:
            log_event("bad_tool_call", step=step, call=action, error=error)
            messages.append({"role": "user", "content": f"Error: {error}"})
            continue

        output = run_tool(action)
        result["tools_used"].append(action["tool"])
        if on_tool:
            on_tool(action, output, step, result)
        log_event("tool", step=step, call=action, result=output)
        messages.append({"role": "user", "content": f"Tool result: {output}"})
        if trim_messages:
            messages = trim_messages(messages, pinned_messages)

    if result["stopped"] is None:
        result["stopped"] = "max_steps"
    if result["answer"] is None:
        result["answer"] = (unfinished_answer(result["stopped"]) if unfinished_answer
                            else f"Stopped before finishing ({result['stopped']}).")
    result["seconds"] = round(time.monotonic() - started, 1)
    retained_history = history if history_for_result is None else history_for_result
    result["history"] = retained_history + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": json.dumps({"answer": result["answer"]}, ensure_ascii=False)},
    ]
    log_event("finish", stopped=result["stopped"], steps=result["steps"],
              tools=result["tools_used"], seconds=result["seconds"], answer=result["answer"])
    return result


def run_agent(question, history=None):

    """Answer one question with the tools. Pass result["history"] to ask a follow-up."""
    recent_history = (history or [])[-2 * config.MAX_HISTORY_TURNS:]

    def should_stop(started, result):
        if time.monotonic() - started >= config.AGENT_TIMEOUT_SECONDS:
            return "timeout"
        return None

    def execute_tool(action):
        return tools.run_tool(action)

    result = run_conversation(
        question,
        system_prompt=system_prompt(),
        history=recent_history,
        max_steps=config.MAX_STEPS,
        chat=lambda messages, log: llm.chat_with_retries(messages, log=log),
        parse_reply=parse_reply,
        validate_call=tools.validate_call,
        run_tool=execute_tool,
        log_event=log_event,
        should_stop=should_stop,
        history_for_result=history or [],
        unfinished_answer=lambda stopped: (
            f"Sorry, I could not finish this question (stopped: {stopped})."
        ),
    )

    # Validate citations against actual document chunk IDs.
    searched = any(
        name in result["tools_used"]
        for name in ("search_docs", "get_service_details")
    )

    try:
        known_ids = {
            chunk["id"] for chunk in rag.get_store()["chunks"]
        } if searched else set()
    except NotImplementedError:
        known_ids = set()

    result["sources"] = answer.cited_sources(result["answer"], known_ids)
    return result
