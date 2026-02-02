import discord as dc
from src.utils import loader
from src.utils import Logger

class ResourceManager:
    """
    Make sure you are not loading the resource twice
    If the resource is already loaded, you can use the loaded image instead of loading it again.
    """
    def __init__(self) -> None:
        self._images: dict[str, dc.File] = {}
        self._sounds: dict[str, dc.FFmpegPCMAudio] = {}
    
    def get_image(self, path: str) -> dc.File | None:
        if path not in self._images:
            image = loader.load_image(path)
            if image:
                self._images[path] = image
            else:
                return None
        Logger.info(f"Image already loaded: {path}")
        return self._images[path]
    
    def clear(self) -> None:
        """Clear all cached assets (useful when switching levels)."""
        self._images.clear()
        self._sounds.clear()
    