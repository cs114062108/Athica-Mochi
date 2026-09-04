from __future__ import annotations

from src.data.api import *
from src.utils import Logger
from src.core.services import spread_manager, family_manager

def record_groceries(item_name: str, amount: int) -> str:
    """Call this tool when the user want to record the amount of an item or grocery.
    You don't need to call this tool is the amount the add or use is zero.

    Args:
        item_name (str): The name of the grocery or item
        amout (int): The amout of the grocery or item, it can be a negative number, but it must be an integer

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
    
    Logger.info(f"[Dummy Tool] {result}")
    return result

# -- Setup --
tools = [
    record_groceries
]
