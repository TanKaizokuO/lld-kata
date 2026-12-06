"""Strategy pattern: interchangeable eviction policies for a bounded cache."""

from .cache import Cache, InvalidCapacityError
from .policies import EvictionPolicy, LFUPolicy, LRUPolicy

__all__ = ["Cache", "EvictionPolicy", "InvalidCapacityError", "LFUPolicy", "LRUPolicy"]
