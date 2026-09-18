from __future__ import annotations

from src.mymodule import ExtensionEngine
from src.mymodule import ToolCog

import json

from src.data.api import *
from src.utils import Logger
from src.core.services import family_manager

cog = ToolCog("note_tool_cog")

@cog.tool
def read_all_notes() -> str:
    """Call this tool to read all the groceries recorded.
    It is recommended to call this tool before you edit a note using `edit_last_note` if neccessary.

    Args:
        This tool does not have any required arguments
    
    Returns:
        out (str):
        A jsonfied result to tell you all the notes data written.
    """
    Logger.info("[Check Notes Tool] The Gemini AI Agent called `read_all_notes` to read the notes")
    notes = family_manager.notes
    notes_text = json.dumps(notes, indent=2, ensure_ascii=False)
    output_text = "All notes written recently:\n"
    output_text += f"{notes_text}"
    return output_text

@cog.tool
def edit_last_note(name: str, content: str) -> str:
    """Call this tool when the user want to edit the last note written.
    Given that notes may be added by other members or by manually,
    it is recommended to call `read_all_notes` to confirm notes written recently.
    If the currently last note isn't as expected, make sure to report and ask the user if he or she still wants to do the edit
    
    Args:
        name (str): The name or role of the user. If role and name both exists, prefer role over name.
        content (str): What the user want you to write down

    Returns:
        out (str):
        The function will tell you the result. 
        Make sure to report the result to the user and alert if something went wrong.
    """
    note = {"name": name, "content": content}
    Logger.info(f"[Edit Last Note Tool] Gemini AI Agent try to edit the last note {note}")
    note_str = json.dumps(note, indent=2, ensure_ascii=False)
    succeed, prev_note = family_manager.edit_last_note(name=name, content=content)
    prev_note_str = json.dumps(prev_note, indent=2, ensure_ascii=False) if prev_note else ""
    if succeed:
        result = f"Succeeded, you ({name}) have edited the previous last note" + "\n"
        result += f"* Previous:\n" + f"{prev_note_str}" + "\n"
        result += f"* Current:\n" + f"{note_str}"
    else:
        if prev_note is None:
            result = f"Failed, there are no previous notes!"
        else:
            result = f"Failed, the last note is not updated!\n" + f"```json\n{note_str}```"
    return result

@cog.tool
def write_to_notes(name: str, content: str) -> str:
    """Call this tool to write note to the data.
    The function returns a message to tell it succeeds or not.
    
    Args:
        name (str): The name or role of the user. If role and name both exists, prefer role over name.
        content (str): What the user want you to write down
    
    Returns:
        out (str):
        The function will tell you the result. Make sure to tell the user the result, and report the problem if something went wrong
    """
    note = {"name": name, "content": content}
    Logger.info(f"[Write Note Tool] Gemini AI writing a note {note}")
    note = family_manager.add_note(name, content)
    note_text = json.dumps(note, indent=2, ensure_ascii=False)
    result = f"You ({name}) added a note:\n"
    result += note_text
    return result


# -- Setup --
def setup(engine: ExtensionEngine):
    engine.add_cog(cog)


if __name__ == "__main__":
    cog.show()
