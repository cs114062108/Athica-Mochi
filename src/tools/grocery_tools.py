from __future__ import annotations

from src.mymodule import ExtensionEngine
from src.mymodule import ToolCog

import json

from src.data.api import *
from src.utils import Logger
from src.core.services import family_manager

cog = ToolCog("grocery_tool_cog")

@cog.tool
def read_all_groceries() -> str:
    """Call this tool to read all the groceries recorded.
    It is recommended to call this tool before you record item using `record_groceries` if neccessary.

    Args:
        This tool does not have any required arguments
    
    Returns:
        out (str):
        A jsonfied result to tell you all the item or groceries recorded.
    """
    Logger.info("[Add Grocery Tool] The Gemini AI Agent called `read_all_groceries` to confirm")
    groceries_dict = family_manager.grocery_dict
    groceries_dict_text = json.dumps(groceries_dict, indent=2, ensure_ascii=False)
    output_text = "All groceries recorded recently:\n"
    output_text += f"{groceries_dict_text}"
    return output_text

@cog.tool
def record_groceries(item_name: str, amount: int) -> str:
    """Call this tool when the user want to record the amount of a grocery item.
    Given that items may be added by other members or by manually,
    it is recommended to call `read_all_groceries` to confirm the items recorded recently, 
    so you don't append a second item that means the same thing.
    
    You don't need to call this tool if the amount the add or use is zero.
    
    Args:
        item_name (str): The name of the grocery item, prefer English over Mandarin, also prefer singular over plural
        amout (int): The amout of the grocery item, it can be a negative number, but it must be an integer

    Returns:
        out (str):
        The function will tell you the result. Make sure to report to the user if something went wrong.
    """
    succeeded, final_amount = family_manager.add_or_use_item(item_name, amount)
    if succeeded:
        if amount >= 0:
            result = f"You added {amount} '{item_name}' to the list!"
        else:
            result = f"You removed {amount} '{item_name}' from the list!"
        result += f" Now you have {final_amount} '{item_name}'!"
    else:
        result = f"Sorry, you don't have {amount} '{item_name}' to remove, you only have {final_amount}!"
    
    Logger.info(f"[Check Grocery Tool] {result}")
    return result

@cog.tool
def clear_grocery_item(item_name: str) -> str:
    """Call this tool if the user wants to record that a grocery item has run out.

    Args:
        item_name (str): The name of the grocery item

    Returns:
        out (str):
        The function will tell you the result. Make sure to report to the user if something went wrong.
    """
    succeeded, prev_amount = family_manager.clear_item(item_name)
    if succeeded:
        result = f"Succeeded! It is recorded that you have run out of the previous {prev_amount} '{item_name}'!"
    else:
        if prev_amount == -1:
            result = f"Failed! The is no '{item_name}' in the groceries data!"
        else:
            result = f"Um, the previous amount of '{item_name}' is already {prev_amount}!"

    Logger.info(f"[Clear Grocery Tool] {result}")
    return result

# -- Setup --
def setup(engine: ExtensionEngine):
    engine.add_cog(cog)


if __name__ == "__main__":
    cog.show()
