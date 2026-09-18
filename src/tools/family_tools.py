from __future__ import annotations

from src.mymodule import ExtensionEngine
from src.mymodule import ToolCog

import json

from src.data.api import *
from src.utils import Logger
from src.core.services import family_manager

cog = ToolCog("family_tool_cog")

@cog.tool
def get_family_role_names() -> str:
    """Call this tool to get the timely mapping of the member name and mention corresponding to a family role.
    Note that a member's name may change by time, but the mention won't
    
    Args:
        This tool does not require any arguments
    
    Returns:
        out (str):
        A jsonfied result telling the mapping of the member name and mention corresponding to a family role
    """
    Logger.info("[Get Family Role Tool] The Gemini AI Agent called `get_family_role_names` to get family role names")
    member_role_name_map = family_manager.get_role_display_name_map()
    member_role_name_text = json.dumps(member_role_name_map, indent=2, ensure_ascii=False)
    output_text = "All family members:\n"
    output_text += f"{member_role_name_text}"
    return output_text

# -- Setup --
def setup(engine: ExtensionEngine):
    engine.add_cog(cog)


if __name__ == "__main__":
    cog.show()
