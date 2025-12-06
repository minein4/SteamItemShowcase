import os
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class APIKeyManager:
    """Manages multiple Steam API keys with round-robin distribution"""
    
    def __init__(self):
        self.keys = self._load_keys()
        self.current_index = 0
        self.key_errors = {key: 0 for key in self.keys}
        
    def _load_keys(self) -> List[str]:
        """Load API keys from environment variables"""
        keys = []
        
        # Check for STEAM_API_KEY (legacy single key)
        single_key = os.getenv('STEAM_API_KEY', '').strip()
        if single_key:
            keys.append(single_key)
        
        # Check for STEAM_API_KEYS (comma-separated multiple keys)
        multi_keys = os.getenv('STEAM_API_KEYS', '').strip()
        if multi_keys:
            for key in multi_keys.split(','):
                key = key.strip()
                if key and key not in keys:  # Avoid duplicates
                    keys.append(key)
        
        if not keys:
            logger.warning("No Steam API keys configured. Set STEAM_API_KEY or STEAM_API_KEYS environment variable.")
        else:
            logger.info(f"Loaded {len(keys)} Steam API key(s)")
        
        return keys
    
    def get_key(self) -> Optional[str]:
        """Get the next API key in round-robin fashion"""
        if not self.keys:
            return None
        
        key = self.keys[self.current_index]
        self.current_index = (self.current_index + 1) % len(self.keys)
        return key
    
    def get_all_keys(self) -> List[str]:
        """Get all available API keys"""
        return self.keys.copy()
    
    def mark_key_error(self, key: str):
        """Mark that a key had an error (rate limit, etc.)"""
        if key in self.key_errors:
            self.key_errors[key] += 1
            logger.warning(f"API key error count: {self.key_errors[key]}")
    
    def get_error_count(self, key: str) -> int:
        """Get error count for a specific key"""
        return self.key_errors.get(key, 0)
    
    def reset_error_counts(self):
        """Reset error counters"""
        self.key_errors = {key: 0 for key in self.keys}


# Global instance
_api_key_manager = None


def get_api_key_manager() -> APIKeyManager:
    """Get or create the global API key manager instance"""
    global _api_key_manager
    if _api_key_manager is None:
        _api_key_manager = APIKeyManager()
    return _api_key_manager
