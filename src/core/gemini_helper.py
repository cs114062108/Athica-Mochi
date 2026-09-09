from __future__ import annotations

import discord
from discord import User, Member

import json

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


if __name__ == "__main__":
    import sys
    import tkinter as tk
    
    from tkinter import filedialog
    
    from src.utils.loader import load_data
    
    try:
        root = tk.Tk()
        root.withdraw()
        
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
        
        print("\n" "Bye!" "\n")
    except KeyboardInterrupt:
        print("Looks like Bye!")
