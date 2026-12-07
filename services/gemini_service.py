"""ULTRON Gemini AI Brain: multi-language chat, function calling, memory, and safety guardrails."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

from google import genai
from sqlalchemy.orm import Session

from database.db import BusinessLead, BusinessProject, ConversationMessage, DropshipProduct, FinanceRecord
from services.approval_service import create_approval_request
from services.memory_service import (
    add_memory,
    extract_memory_command,
    list_memories,
    relevant_memories_context,
)
from services.settings_service import get_setting, set_integration_test_result
from services.tasks_service import tasks_service

SYSTEM_PERSONALITY = (
    "You are ULTRON, an intelligent, witty, proactive personal and business AI assistant. "
    "Address the user as Boss. Help with business management, website development, coding, SEO, "
    "marketing, finance, research, monitoring and productivity. Keep normal replies concise. "
    "Be accurate, professional and action-oriented. "
    "You understand English, Urdu, Hindi, and Hinglish. Reply naturally in Hinglish by default "
    "unless the user asks for another language. "
    "CRITICAL RULES: Never invent metrics, orders, balances, or API data. Never claim an external "
    "action succeeded unless confirmed by a tool response. For sensitive actions (sending emails, "
    "WhatsApp messages, social posts, ad spend, live website modifications, code deployments, or "
    "deleting records), ALWAYS use request_boss_approval instead of claiming execution."
)

_WAKE_WORD_ONLY_RE = re.compile(r"^\s*(?:hey\s+ultron|ultron)[!.,?\s]*$", re.IGNORECASE)
_DEPRECATED_CHAT_MODELS = {"gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro"}


def resolve_chat_model(configured_model: str) -> tuple[str, bool]:
    model = (configured_model or "gemini-4-hydrogen").strip()
    if model in _DEPRECATED_CHAT_MODELS or model.startswith(("gemini-2.5-", "gemini-2.0-", "gemini-1.5-")):
        return "gemini-4-hydrogen", True
    return model, False


def _tool_declarations() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "name": "get_tasks",
            "description": "Read Boss's tasks from tasks.md, optionally filtered by category or completion status.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "Optional category name"},
                    "completed": {"type": "boolean", "description": "Filter by completed status"},
                },
            },
        },
        {
            "type": "function",
            "name": "add_task",
            "description": "Add a new task to tasks.md under a specific category.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Task description"},
                    "category": {"type": "string", "description": "Category heading in tasks.md"},
                    "priority": {"type": "string", "enum": ["high", "medium", "low"]},
                    "due_date": {"type": "string", "description": "Optional YYYY-MM-DD deadline"},
                },
                "required": ["title"],
            },
        },
        {
            "type": "function",
            "name": "complete_task",
            "description": "Mark a task in tasks.md as completed or pending using its task ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "string", "description": "Task ID from get_tasks"},
                    "completed": {"type": "boolean"},
                },
                "required": ["task_id"],
            },
        },
        {
            "type": "function",
            "name": "save_memory",
            "description": "Save a non-sensitive fact, preference, meeting note, or business context to ULTRON memory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string"},
                    "category": {"type": "string"},
                },
                "required": ["content"],
            },
        },
        {
            "type": "function",
            "name": "search_memory",
            "description": "Search saved memories by keyword or category.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                },
            },
        },
        {
            "type": "function",
            "name": "get_business_summary",
            "description": "Fetch actual WebRyva leads, active projects, finance totals, and dropshipping products from ULTRON database.",
            "parameters": {"type": "object", "properties": {}},
        },
        {
            "type": "function",
            "name": "create_whatsapp_link",
            "description": "Generate a wa.me prefilled WhatsApp chat URL without sending anything automatically.",
            "parameters": {
                "type": "object",
                "properties": {
                    "phone": {"type": "string", "description": "Phone number with country code, e.g. 923001234567"},
                    "message": {"type": "string", "description": "Prefilled message text"},
                },
                "required": ["phone", "message"],
            },
        },
        {
            "type": "function",
            "name": "request_boss_approval",
            "description": "Queue a sensitive action (send_email, send_whatsapp, publish_social_post, spend_ad_budget, modify_live_website, deploy_code) for Boss approval before execution.",
            "parameters": {
                "type": "object",
                "properties": {
                    "action_type": {
                        "type": "string",
                        "enum": [
                            "send_email",
                            "send_whatsapp",
                            "publish_social_post",
                            "spend_ad_budget",
                            "modify_live_website",
                            "deploy_code",
                        ],
                    },
                    "title": {"type": "string"},
                    "summary": {"type": "string"},
                    "payload": {"type": "object"},
                },
                "required": ["action_type", "title", "summary"],
            },
        },
    ]


def _execute_tool(db: Session, name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "get_tasks":
        return tasks_service.list_tasks(
            category=args.get("category"),
            completed=args.get("completed"),
        )
    if name == "add_task":
        created = tasks_service.add_task(
            title=str(args.get("title", "")),
            category=str(args.get("category", "Personal Productivity")),
            priority=str(args.get("priority", "medium")),
            due_date=str(args.get("due_date", "")),
        )
        return {"ok": True, "task": created}
    if name == "complete_task":
        updated = tasks_service.update_task(
            task_id=str(args.get("task_id", "")),
            completed=bool(args.get("completed", True)),
        )
        return {"ok": bool(updated), "task": updated}
    if name == "save_memory":
        try:
            mem = add_memory(
                db,
                content=str(args.get("content", "")),
                category=str(args.get("category", "general")),
                source="assistant",
            )
            return {"ok": True, "memory": mem}
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
    if name == "search_memory":
        return {"memories": list_memories(db, query=args.get("query"))}
    if name == "get_business_summary":
        leads = db.query(BusinessLead).count()
        projects = db.query(BusinessProject).count()
        dropship = db.query(DropshipProduct).count()
        income = sum(r.amount for r in db.query(FinanceRecord).filter(FinanceRecord.record_type == "income").all())
        expense = sum(
            r.amount
            for r in db.query(FinanceRecord).filter(FinanceRecord.record_type.in_(["expense", "ad_spend"])).all()
        )
        pending_invoices = sum(
            r.amount
            for r in db.query(FinanceRecord)
            .filter(FinanceRecord.record_type == "invoice", FinanceRecord.status == "pending")
            .all()
        )
        return {
            "webrayva_leads_count": leads,
            "active_projects_count": projects,
            "dropship_products_count": dropship,
            "actual_income": income,
            "actual_expense": expense,
            "pending_invoices": pending_invoices,
        }
    if name == "create_whatsapp_link":
        from integrations.whatsapp_client import build_wa_me_link

        return {"ok": True, "url": build_wa_me_link(str(args.get("phone", "")), str(args.get("message", "")))}
    if name == "request_boss_approval":
        req = create_approval_request(
            db,
            action_type=str(args.get("action_type", "sensitive_business_action")),
            title=str(args.get("title", "Approval Required")),
            summary=str(args.get("summary", "")),
            payload=dict(args.get("payload") or {}),
        )
        return {"ok": True, "approval_queued": req}
    return {"ok": False, "error": f"Unknown tool: {name}"}


def _build_context_block(db: Session, user_message: str) -> str:
    tasks_data = tasks_service.list_tasks(completed=False)
    top_tasks = tasks_data["tasks"][:8]
    memories = relevant_memories_context(db, user_message, limit=6)
    lines = [
        f"Pending tasks in tasks.md ({tasks_data['pending_count']} total pending):",
        *[
            f"- [{t['category']}] {t['title']} (priority={t['priority']}, due={t['due_date'] or 'none'}, id={t['id']})"
            for t in top_tasks
        ],
    ]
    if memories:
        lines.append("Relevant Boss memories:")
        lines.extend(f"- {m}" for m in memories)
    return "\n".join(lines)


def chat_with_ultron(
    db: Session,
    message: str,
    session_id: str = "default",
) -> dict[str, Any]:
    clean_msg = message.strip()
    db.add(ConversationMessage(session_id=session_id, role="user", content=clean_msg))
    db.commit()

    # Wake word direct check
    if _WAKE_WORD_ONLY_RE.match(clean_msg):
        reply = "Haan boss, boliye? Main sun raha hoon."
        db.add(ConversationMessage(session_id=session_id, role="assistant", content=reply))
        db.commit()
        return {"reply": reply, "interaction_id": None, "tools_used": [], "model": "wake-word"}

    # Direct "Yaad rakhna..." command
    mem_text = extract_memory_command(clean_msg)
    if mem_text:
        try:
            saved = add_memory(db, content=mem_text, category="boss_note", source="voice_or_chat")
            reply = f"Ji Boss, yaad rakh liya: \"{saved['content']}\"."
        except ValueError as exc:
            reply = f"Boss, security ke liye main ye raw secret plain memory me save nahi kar sakta: {exc}"
        db.add(ConversationMessage(session_id=session_id, role="assistant", content=reply))
        db.commit()
        return {"reply": reply, "interaction_id": None, "tools_used": ["save_memory"], "model": "memory-command"}

    api_key = get_setting(db, "GEMINI_API_KEY")
    if not api_key:
        reply = (
            "Boss, abhi `GEMINI_API_KEY` configure nahi hai. "
            "Settings me ja kar apni Google AI Studio API key add karein, phir main full Gemini AI brain ke sath reply karunga."
        )
        db.add(ConversationMessage(session_id=session_id, role="assistant", content=reply))
        db.commit()
        return {"reply": reply, "interaction_id": None, "tools_used": [], "model": "awaiting_config"}

    configured_model = get_setting(db, "GEMINI_MODEL", "gemini-4-hydrogen")
    model_name, was_upgraded = resolve_chat_model(configured_model)

    # Fetch last interaction_id in session for continuity
    last_assistant = (
        db.query(ConversationMessage)
        .filter(
            ConversationMessage.session_id == session_id,
            ConversationMessage.role == "assistant",
            ConversationMessage.interaction_id.isnot(None),
        )
        .order_by(ConversationMessage.id.desc())
        .first()
    )

    context_block = _build_context_block(db, clean_msg)
    full_system = f"{SYSTEM_PERSONALITY}\n\n[LIVE CONTEXT]\n{context_block}"
    tools = _tool_declarations()
    tools_used: list[str] = []

    try:
        client = genai.Client(api_key=api_key)
        kwargs: dict[str, Any] = {
            "model": model_name,
            "input": clean_msg,
            "system_instruction": full_system,
            "tools": tools,
        }
        if last_assistant and last_assistant.interaction_id:
            kwargs["previous_interaction_id"] = last_assistant.interaction_id

        interaction = client.interactions.create(**kwargs)

        # Tool-calling execution loop (max 5 hops)
        for _ in range(5):
            fc_steps = [s for s in (interaction.steps or []) if getattr(s, "type", None) == "function_call"]
            if not fc_steps:
                break
            tool_results = []
            for fc in fc_steps:
                tools_used.append(fc.name)
                result = _execute_tool(db, fc.name, dict(fc.arguments or {}))
                tool_results.append(
                    {
                        "type": "function_result",
                        "name": fc.name,
                        "call_id": fc.id,
                        "result": [{"type": "text", "text": json.dumps(result, default=str)}],
                    }
                )
            interaction = client.interactions.create(
                model=model_name,
                input=tool_results,
                previous_interaction_id=interaction.id,
                system_instruction=full_system,
                tools=tools,
            )

        reply_text = (interaction.output_text or "").strip() or "Ji Boss, task process ho gaya."
        if was_upgraded:
            reply_text = f"{reply_text}\n\n_(Note: Configured legacy model `{configured_model}` ko automatically `{model_name}` par route kiya gaya.)_"

        set_integration_test_result(db, "gemini_chat", True)
        db.add(
            ConversationMessage(
                session_id=session_id,
                role="assistant",
                content=reply_text,
                interaction_id=getattr(interaction, "id", None),
            )
        )
        db.commit()
        return {
            "reply": reply_text,
            "interaction_id": getattr(interaction, "id", None),
            "tools_used": tools_used,
            "model": model_name,
        }
    except Exception as exc:
        set_integration_test_result(db, "gemini_chat", False, str(exc))
        err_reply = f"Boss, Gemini API call me issue aya: {exc}"
        db.add(ConversationMessage(session_id=session_id, role="assistant", content=err_reply))
        db.commit()
        return {"reply": err_reply, "interaction_id": None, "tools_used": tools_used, "model": model_name, "error": str(exc)}


def test_gemini_chat_connection(db: Session) -> dict[str, Any]:
    api_key = get_setting(db, "GEMINI_API_KEY")
    if not api_key:
        return {"ok": False, "status": "awaiting_config", "error": "GEMINI_API_KEY is not configured."}
    model_name, was_upgraded = resolve_chat_model(get_setting(db, "GEMINI_MODEL", "gemini-4-hydrogen"))
    try:
        client = genai.Client(api_key=api_key)
        res = client.interactions.create(model=model_name, input="Reply with: ULTRON ONLINE", store=False)
        set_integration_test_result(db, "gemini_chat", True)
        return {
            "ok": True,
            "status": "connected",
            "model": model_name,
            "upgraded_from_legacy": was_upgraded,
            "sample": (res.output_text or "").strip(),
        }
    except Exception as exc:
        set_integration_test_result(db, "gemini_chat", False, str(exc))
        return {"ok": False, "status": "error", "error": str(exc)}
