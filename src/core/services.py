"""Manager Services"""

from .managers import ResourceManager
from .managers import SpreadManager
from .managers import MonsterManager
from .managers import FamilyManager


resource_manager = ResourceManager()
spread_manager = SpreadManager()
monster_manager = MonsterManager(spread_manager)
family_manager = FamilyManager(spread_manager)
