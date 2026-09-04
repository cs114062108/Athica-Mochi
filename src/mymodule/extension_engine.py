from __future__ import annotations
from typing import Optional, Any
import types

import sys
import importlib
import importlib.util
import importlib.machinery

from src.mymodule import errors

class ExtensionEngine:
    __extensions: dict[str, object]
    tools: list

    def __init__(self):
        self.__extensions = {}
        self.tools = []
    
    def _resolve_name(self, name: str, package: Optional[str]) -> str:
        try:
            return importlib.util.resolve_name(name, package)
        except ImportError:
            raise errors.ExtensionNotFound(name)
    
    def _load_from_module_spec(self, spec: importlib.machinery.ModuleSpec, key: str) -> None:
        # precondition: key not in self.__extensions
        lib = importlib.util.module_from_spec(spec)
        sys.modules[key] = lib
        try:
            spec.loader.exec_module(lib)  # type: ignore
        except Exception as e:
            del sys.modules[key]
            raise errors.ExtensionFailed(key, e) from e
        
        try:
            #setup = getattr(lib, 'setup')
            tools = getattr(lib, 'tools')
        except AttributeError:
            del sys.modules[key]
            raise errors.NoEntryPointError(key)
        
        try:
            #setup(self)
            self.tools.extend(tools)
        except Exception as e:
            del sys.modules[key]
            raise errors.ExtensionFailed(key, e) from e
        else:
            self.__extensions[key] = lib
    
    def load_extension(self, name: str, *, package: Optional[str] = None) -> None:
        """
        Loads an extension.
        
        An extension is a python module that contains tools or whatever.
        
        Parameters
        ------------
        name: `str`
            The extension name to load. It must be dot separated like
            regular Python imports if accessing a sub-module. e.g.
            ``foo.test`` if you want to import ``foo/test.py``.
        package: Optional[`str`]
            The package name to resolve relative imports with.
            This is required when loading an extension using a relative path, e.g ``.foo.test``.
            Defaults to ``None``.
        
        Raises
        --------
        ExtensionNotFound
            The extension could not be imported.
            This is also raised if the name of the extension could not
            be resolved using the provided ``package`` parameter.
        ExtensionAlreadyLoaded
            The extension is already loaded.
        """
        name = self._resolve_name(name, package)
        if name in self.__extensions:
            raise errors.ExtensionAlreadyLoaded(name)

        spec = importlib.util.find_spec(name)
        if spec is None:
            raise errors.ExtensionNotFound(name)
        
        self._load_from_module_spec(spec, name)
    