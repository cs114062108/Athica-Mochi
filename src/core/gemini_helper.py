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
        if mode not in [1, 2]:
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
            print(f"save path: {history_path}")
            
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(formated_md)
        elif mode == 2:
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
