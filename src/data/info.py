import discord as dc
import json, os
from src.utils import loader
from src.utils import Logger, Monster, Item

class Info:
    _monsters_data: list[Monster]
    _items_data: list[Item]
    _bad_words: list[str]
    _badword_replace: str
    
    def __init__(self, monsters_data: list[Monster] | None = None, items_data: list[Item] | None = None, badword_replace: str = "", bad_words: list[str] | None = None):
        self._monsters_data = monsters_data if monsters_data else []
        self._items_data = items_data if items_data else []
        self._bad_words = bad_words if bad_words else []
        self._badword_replace = badword_replace if badword_replace else ""
    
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
        game_info = cls(monsters, items, badword_replace, badwords)
        return game_info


MonsterInfo = Info.load()
