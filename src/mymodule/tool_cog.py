from __future__ import annotations
from typing import Optional, Any, TYPE_CHECKING, TypeVar, Generic

from src.mymodule import errors

TOOL_T = TypeVar('TOOL_T')

class ToolCog(Generic[TOOL_T]):
    """
    Class that collects and manages tool functions from a cog file
    """
    __tool_names: list[str]
    tools: list[TOOL_T]
    name: str
    
    def __init__(self, name: str):
        """
        Arg:
            name (str):
                The name of the cog
        """
        self.name = name
        self.__tool_names = []  
        self.tools = []
    
    def tool(self, func: TOOL_T):
        """Decorator that adds a function to the tool cog object as a tool"""
        if func.__name__ not in self.__tool_names:
            self.__tool_names.append(func.__name__)
            self.tools.append(func)
        return func
    
    def show(self):
        print(f"Cog name: {self.name}")
        print(f"Cog tool names: {self.__tool_names}")
        print(f"Cog tools: {self.tools}")
