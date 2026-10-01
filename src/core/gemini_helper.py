from __future__ import annotations

import discord
from discord import User, Member

import json
import re

# Chat History
from src.utils import ChatHistoryData

def format_chat_history_readable(history: list[ChatHistoryData], user: User | Member | str, max_lenth: int | None = None) -> str:
    """
    Formats chat history as a clean, human-readable Markdown transcript.
    
    Args:
        user (User, Member, str): The user object or name
        max_lenth (int, None): The max lenth
    
    Returns:
        out (str):
            The markdown text
    """
    if not history:
        return "No chat history found."
    if max_lenth:
        history = history[-max_lenth:]

    if hasattr(user, "display_name"):
        user_display_name = user.display_name
    else:
        user_display_name = str(user)
    
    lines = [f"# Chat History Transcript for User: {user_display_name}\n"]
    for idx, entry in enumerate(history, 1):
        role_title = "👤 User" if entry["role"] == "user" else "🤖 Gemini AI"
        lines.append(f"### [{idx}] {role_title}")
        for part in entry["parts"]:
            p_type = part.get("type")
            if p_type == "text":
                lines.append(f"{part['text']}\n")
            elif p_type == "function_call":
                lines.append(f"🔧 **Tool Call:** `{part['name']}` with args `{json.dumps(part['args'], ensure_ascii=False)}`\n")
            elif p_type == "function_response":
                lines.append(f"⚙️ **Tool Response (`{part['name']}`):**\n```json\n{json.dumps(part['response'], indent=2, ensure_ascii=False)}\n```\n")
            elif p_type == "inline_data":
                lines.append(f"🖼️ *[Attached Media: {part['mime_type']}]*\n")
        lines.append("---")
    return "\n".join(lines)

def convert_to_sdk_history(exported_history: list[ChatHistoryData]) -> list[dict[str, object]]:
    """
    Convert the exported format or the history restored from a spreadsheet
    into the `history` format recognized by the Gemini SDK (`start_chat`).
    
    Example of Input Format (exported_history):
    [
        {
            "role": "user",
            "parts": [{"type": "text", "text": "Hello"}]
        },
        {
            "role": "model",
            "parts": [
                {"type": "function_call", "name": "read_groceries", "args": {}, "id": "call_1234567"}
            ]
        },
        {
            "role": "user",
            "parts": [
                {"type": "function_response", "name": "read_groceries", "response": {"result": "..."}}
            ]
        }
    ]
    
    Output format (Gemini SDK compatible):
    [
        {
            "role": "user",
            "parts": [{"text": "Hello"}]
        },
        {
            "role": "model",
            "parts": [
                {"function_call": {"name": "read_groceries", "args": {}, "id": "call_1234567"}}
            ]
        },
        {
            "role": "user",
            "parts": [
                {"function_response": {"name": "read_groceries", "response": {"result": "..."}}}
            ]
        }
    ]
    """
    sdk_history: list[dict[str, object]] = []

    for entry in exported_history:
        role = entry.get("role", "user")
        raw_parts = entry.get("parts", [])
        converted_parts: list[dict[str, object]] = []

        for part in raw_parts:
            # If it is already a plain string
            if isinstance(part, str):
                converted_parts.append({"text": part})
                continue

            part_type = part.get("type")

            # 1. Normal text (Text)
            if part_type == "text" or "text" in part:
                text_val = part.get("text", "")
                if text_val:
                    converted_parts.append({"text": text_val})

            # 2. Tool/Function Call
            elif part_type == "function_call" or "function_call" in part:
                if "function_call" in part:
                    fc = part["function_call"]
                else:
                    fc = {
                        "name": part.get("name", ""),
                        "args": part.get("args", {}),
                        "id": part.get("id", "")
                    }
                converted_parts.append({"function_call": fc})

            # 3. Tool/Function Response
            elif part_type == "function_response" or "function_response" in part:
                if "function_response" in part:
                    fr = part["function_response"]
                else:
                    fr = {
                        "name": part.get("name", ""),
                        "response": part.get("response", {})
                    }
                converted_parts.append({"function_response": fr})

            # 4. Fault Tolerance for Other/Legacy Data
            elif "content" in part:
                converted_parts.append({"text": str(part["content"])})

        if converted_parts:
            sdk_history.append({
                "role": role,
                "parts": converted_parts
            })

    return sdk_history

def parse_quota_error(error_msg: str) -> dict[str, str | int | None]:
    """
    Extract quota_id and retry delay from Gemini API 429 Exception message.
    
    Example outputs:
    - quota_id: "GenerateRequestsPerMinutePerProjectPerModel-FreeTier" (RPM)
    - quota_id: "GenerateRequestsPerDayPerProjectPerModel-FreeTier" (RPD)
    """
    quota_id_match = re.search(r'quota_id:\s*"([^"]+)"', error_msg)
    retry_match = re.search(r'seconds:\s*(\d+)', error_msg)
    
    return {
        "quota_id": quota_id_match.group(1) if quota_id_match else "Unknown_Quota",
        "retry_seconds": int(retry_match.group(1)) if retry_match else None
    }


if __name__ == "__main__":
    import sys
    import tkinter as tk
    
    from tkinter import filedialog
    
    from src.utils.loader import load_data
    
    argc = len(sys.argv)
    if argc != 2:
        exit(1)
    
    try:
        mode = int(sys.argv[1])
        if mode not in [1, 2, 3]:
            exit(1)
    except Exception as err:
        print(f"{err.__class__.__name__}: {err}")
        exit(1)
    
    try:
        root = tk.Tk()
        root.withdraw()
        
        if mode == 1:
            history_path = filedialog.askopenfilename(
                filetypes=[("Chat History", ["*.json"])], 
            )
            print(f"selected file: {history_path}")
            
            history = load_data(history_path)
            formated_md = format_chat_history_readable(history, user="Test")
            
            save_path = filedialog.asksaveasfilename(
                filetypes=[("Markdown", ["*.md"])],
            )
            print(f"save path: {save_path}")
            
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(formated_md)
        
        elif mode == 2:
            exp_history_path = filedialog.askopenfilename(
                filetypes=[("Exported Chat History", ["*.json"])], 
            )
            print(f"selected file: {exp_history_path}")
            
            exp_history = load_data(exp_history_path)
            
            sdk_history = convert_to_sdk_history(exp_history)
            sdk_history_text = json.dumps(sdk_history, indent=2, ensure_ascii=False)
            
            save_path = filedialog.asksaveasfilename(
                filetypes=[("SDK Chat History", ["*.json"])],
            )
            print(f"save path: {save_path}")
            
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(sdk_history_text)
        
        elif mode == 3:
            err_path = filedialog.askopenfilename(
                filetypes=[("Err message", ["*.txt"])], 
            )
            print(f"selected file: {err_path}")
            
            with open(err_path, "r", encoding="utf-8") as f:
                err_text = f.read()
            
            output = parse_quota_error(err_text)
            output_text = json.dumps(output, indent=2, ensure_ascii=False)
            print()
            print("----------------------------------")
            print(output_text)
        
        print("\n" "Bye!" "\n")
    except KeyboardInterrupt:
        print("Looks like Bye!")
