import discord as dc
import json, os
from src.utils import loader
from src.utils import Logger, Monster, Item

from src.data.api import IS_CLOUD

class Info:
    _monsters_data: list[Monster]
    _items_data: list[Item]
    _bad_words: list[str]
    _badword_replace: str
    
    # Gemini model names
    gemini_model_names: list[str]
    
    # Gemini response timeout
    gemini_response_timeout: float = 180.0
    
    def __init__(self, monsters_data: list[Monster] | None = None, 
                 items_data: list[Item] | None = None, 
                 badword_replace: str = "", bad_words: list[str] | None = None,
                 gemini_model_names: list[str] | None = None,
                 gemini_response_timeout: float = 0.0):
        self._monsters_data = monsters_data if monsters_data else []
        self._items_data = items_data if items_data else []
        self._bad_words = bad_words if bad_words else []
        self._badword_replace = badword_replace if badword_replace else ""
        
        # Gemini model names
        model_names = [
            "gemini-3.7-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash"
        ]

        self.gemini_model_names = gemini_model_names if gemini_model_names else model_names
        
        # Gemini response timeout
        self.gemini_response_timeout = gemini_response_timeout if gemini_response_timeout else self.gemini_response_timeout
    
    @property
    def monsters(self) -> list[Monster]:
        return self._monsters_data
    
    @property
    def items(self) -> list[Item]:
        return self._items_data
    
    @property
    def bad_words(self) -> list[str]:
        return self._bad_words
    
    @property
    def badword_replace(self) -> str:
        return self._badword_replace
    
    def find_monster(self, index: int) -> Monster | None:
        for monster in self.monsters:
            if monster["index"] == index:
                return monster.copy()
        return None
    
    def find_item(self, index: int) -> Item | None:
        for item in self.items:
            if item["index"] == index:
                return item.copy()
        return None
    
    @classmethod
    def load(cls, path: str = "") -> "Info | None":
        #path = SAVES_DIR / path
        path = loader.INFO_JSON_PATH
        if not os.path.exists(path):
            Logger.error(f"No file found: {path}, ignoring load function")
            return None

        with open(path, "r") as f:
            data = json.load(f)
        return cls.from_dict(data)
    
    @classmethod
    def from_dict(cls, data: dict[str, object]) -> "Info":
        monsters = data.get("monsters") or []
        items = data.get("items") or []
        badword_replace = data.get("badword_replace") or ""
        badwords = data.get("badwords") or []

        # Gemini model names
        gemini_model_names = data.get("gemini_model_names") or []
        
        # Gemini response timeout
        gemini_response_timeout = data.get("gemini_response_timeout") or 0.0

        game_info = cls(monsters, items, badword_replace, badwords, gemini_model_names, gemini_response_timeout)

        return game_info

    def to_dict(self) -> dict[str, object]:
        data = {}
        # Gemini model names
        data["gemini_model_names"] = self.gemini_model_names
        
        # Gemini response timeout
        data["gemini_response_timeout"] = self.gemini_response_timeout
        
        # Monsters and Items data
        data["monsters"] = list(self._monsters_data)
        data["items"] = list(self._items_data)
        
        # Profanity
        data["badword_replace"] = self._badword_replace
        data["badwords"] = list(self._bad_words)
        
        return data

    def save(self):
        try:
            path = loader.INFO_JSON_PATH
            with open(path, "w") as f:
                json.dump(self.to_dict(), f, indent=2)
            Logger.info(f"Info saved to {path}")
        except Exception as e:
            Logger.warning(f"Failed to save info: {e}")


BotInfo = Info.load()
if not IS_CLOUD: 
    Logger.info("ON LOCAL, SAVE BOTINFO")
    BotInfo.save()
