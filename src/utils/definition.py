import discord
from dataclasses import dataclass
from enum import Enum
from typing import overload, TypedDict, Protocol, Callable

# --- For family member ---
class MemberData(TypedDict):
    id: int
    name: int
    role: int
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