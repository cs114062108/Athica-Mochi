from __future__ import annotations
import asyncio
from typing import TypedDict, TypeVar, Coroutine, Any
import inspect

_RT = TypeVar('_RT')

class QueueFullError(Exception):
    """Raised when the task waiting queue exceeds max_que capacity."""
    pass

class CountLockInfo(TypedDict):
    max_count: int | None
    max_que: int | None

class CountLock():
    """A custom async context manager to restrict maximum concurrent execution of tasks
    
    and limit the maximum number of waiting tasks in the queue.
    """
    max_count: int | None
    max_que: int | None
    count: int
    waiting_count: int
    _semaphore: asyncio.Semaphore | None
    
    def __init__(self, max_count: int | None = None, max_que: int | None = None):
        self.max_count = max_count
        self.max_que = max_que
        self.count = 0          # Number of actively running tasks
        self.waiting_count = 0  # Number of tasks waiting in queue
        # Initialize semaphore if max_count is specified
        self._semaphore = asyncio.Semaphore(max_count) if max_count is not None and max_count > 0 else None
    
    async def __aenter__(self) -> CountLock:
        # If semaphore is configured, wait until a slot is available
        if self._semaphore is not None:
            # If no execution slots are available right now, this task must wait in queue
            if self._semaphore.locked():
                if self.max_que is not None and self.waiting_count >= self.max_que:
                    print(f"<LOCK REJECTED> Queue full! (Waiting: {self.waiting_count}/{self.max_que})")
                    raise QueueFullError(f"Task rejected: Waiting queue full (max_que={self.max_que})")
                
                # Increment queue counter and wait for semaphore slot
                self.waiting_count += 1
                print(f"<LOCK QUEUED> Task waiting in queue (Waiting: {self.waiting_count}/{self.max_que if self.max_que else '∞'})")
                try:
                    await self._semaphore.acquire()
                finally:
                    # Decrease queue counter once slot is acquired or if wait is cancelled
                    self.waiting_count -= 1
            else:
                await self._semaphore.acquire()
        
        self.count += 1
        print(f"<LOCK> Task entry, current count = {self.count}")
        return self
    
    async def __aexit__(self, exc_type: type | None, exc: Exception | None, tb: object | None) -> None:
        self.count -= 1
        print(f"<LOCK> Task exit, current count = {self.count}")

        # Release the slot so the next waiting task can proceed
        if self._semaphore is not None:
            self._semaphore.release()


def with_lock(lock: CountLock):
    if not isinstance(lock, CountLock):
        raise TypeError("lock must be inherited from CountLock")
    
    def decorator(func: Coroutine[Any, Any, _RT]):
        if not inspect.iscoroutinefunction(func):
            raise TypeError("task function must be a coroutine function")
        
        async def enchanced_func(*args, **kwargs) -> _RT | None:
            try:
                async with lock:
                    result = await func(*args, **kwargs)
                return result
            except QueueFullError as e:
                print(f"[TASK] The task is blocked: {e}!")
        
        return enchanced_func
    
    return decorator
