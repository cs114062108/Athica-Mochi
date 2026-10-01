from __future__ import annotations

import discord
from dataclasses import dataclass
from enum import Enum
from typing import overload, TypedDict, Protocol, Callable, Literal

# --- For grocery item data ---
class Grocery(TypedDict):
    item_name: str
    amount: int
    unit: str
    last_recorded_by: str

# --- For gemini chat history spread store ---
class HistoryRow(TypedDict):
    session_id: int
    index: int
    role: Literal["model", "user"]
    part_seq: int
    type: Literal["text", "function_call", "function_response"]
    part_id: int

class FnCallRow(TypedDict):
    index: int
    fn_name: int
    arg_type: int
    arg_name: int
    arg_value: int
    id: str
    
class FnResRow(TypedDict):
    index: int
    fn_name: int
    res_type: int
    res_value: str

# --- For gemini chat history data ---
class ChatFunctionCallResponse(TypedDict):
    result: str

class ChatHistoryPart(TypedDict):
    type: Literal["text", "function_call", "function_response"]
    # text
    text: str
    # function_call
    name: str
    args: dict[str, object]
    id: str
    # function_response
    response: ChatFunctionCallResponse

class ChatHistoryData(TypedDict):
    role: Literal["model", "user"]
    parts: list[ChatHistoryPart]

# --- For family member ---
class MemberData(TypedDict):
    id: int
    name: int
    role: str
    display_name: int
    joined_time: str

# --- For battle ---
class Skill(TypedDict):
    anim: int # for skill_index
    name: str
    power: int
    accuracy: int

class Element(Enum):
    Grass = "Grass"
    Water = "Water"
    Fire = "Fire"
    Normal = "Normal"
    Mystery = "Mystery"

class Effect(TypedDict):
    hp: int
    attack: int
    defense: int
    duration: int
  
class Monster(TypedDict):
    index: int
    name: str
    hp: int
    max_hp: int
    level: int
    sprite_path: str
    # For battle
    element: Element
    attack: int 
    defense: int
    skills: list[Skill]
    # For evolution
    evolve_level: int
    evolve_index: int
    # Effects
    effects: list[Effect]
    # Captured
    captured: bool # use as int
    # -- For this discord bot monster guessing game --
    wild: bool
    guild: str
    guild_id: int
    time: str

class Item(TypedDict):
    index: int
    name: str
    count: int
    sprite_path: str
    # For game
    game: bool
    # For battle
    battle: bool
    # Effect
    effect: Effect
    
class Trade(TypedDict):
    cost: Item
    gain: Item

# -- Typed Dict get keys ---
def typed_dict_get_keys(typed_dict: type) -> list[str]:
    """Get all the keys of a class inherited from TypedDict"""
    return list(typed_dict.__annotations__.keys())

if __name__ == "__main__":
    print("----------------------------------")
    print(typed_dict_get_keys(Grocery))
    print(typed_dict_get_keys(MemberData))
    print("----------------------------------")
    