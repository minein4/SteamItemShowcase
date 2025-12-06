import requests
from typing import Dict, List, Any, Optional
import logging
import time

logger = logging.getLogger(__name__)


class SteamAPIClient:
    """Client for interacting with the Steam API"""
    
    BASE_URL = "https://api.steampowered.com"
    MAX_RETRIES = 3
    RETRY_DELAY = 1  # seconds
    
    def __init__(self, api_key: Optional[str] = None, api_key_manager=None):
        """
        Initialize Steam API client.
        
        Args:
            api_key: Single API key (optional if api_key_manager provided)
            api_key_manager: APIKeyManager instance for multiple keys
        """
        self.api_key = api_key
        self.api_key_manager = api_key_manager
        self.session = requests.Session()
        self.current_retry = 0
    
    def _get_api_key(self) -> Optional[str]:
        """Get API key from manager or use single key"""
        if self.api_key_manager:
            key = self.api_key_manager.get_key()
            if key:
                logger.debug(f"Using API key from manager")
            return key
        return self.api_key
    
    def _handle_request_error(self, key: str, error: str):
        """Handle request error and mark key if using manager"""
        if self.api_key_manager:
            self.api_key_manager.mark_key_error(key)
    
    def _make_request(self, endpoint: str, params: Dict) -> Optional[Dict[str, Any]]:
        """Make request with retry logic and key rotation"""
        for attempt in range(self.MAX_RETRIES):
            try:
                api_key = self._get_api_key()
                if not api_key:
                    logger.error("No API key available")
                    return None
                
                params_copy = params.copy()
                params_copy['key'] = api_key
                response = self.session.get(endpoint, params=params_copy, timeout=10)
                
                if response.status_code == 403:
                    # Rate limited or invalid key - try next key
                    self._handle_request_error(api_key, "403 Forbidden")
                    if attempt < self.MAX_RETRIES - 1:
                        logger.warning(f"API key rate limited, trying next key (attempt {attempt + 1}/{self.MAX_RETRIES})")
                        time.sleep(self.RETRY_DELAY)
                        continue
                    return None
                
                response.raise_for_status()
                data = response.json()
                
                # Reset retry counter on success
                self.current_retry = 0
                return data
                
            except requests.RequestException as e:
                logger.warning(f"Request error on attempt {attempt + 1}: {str(e)}")
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(self.RETRY_DELAY)
                    continue
                return None
        
        return None
    
    def get_asset_prices(self, app_id: int) -> Optional[Dict[str, Any]]:
        """
        Get asset prices for a game using GetAssetPrices endpoint.
        
        Args:
            app_id: The Steam app ID of the game
            
        Returns:
            Dictionary containing the API response or None if request failed
        """
        try:
            endpoint = f"{self.BASE_URL}/ISteamEconomy/GetAssetPrices/v0001/"
            params = {
                'key': self.api_key,
                'appid': app_id
            }
            response = self.session.get(endpoint, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('result', {}).get('success'):
                return data['result']
            else:
                logger.warning(f"API returned unsuccessful status for app {app_id}")
                return None
                
        except requests.RequestException as e:
            logger.error(f"Error fetching asset prices for app {app_id}: {str(e)}")
            return None
    
    def get_asset_class_info(self, app_id: int, class_ids: List[str]) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about asset classes.
        Checks cache first, then fetches missing items from API.
        
        Args:
            app_id: The Steam app ID of the game
            class_ids: List of class IDs to fetch information for
            
        Returns:
            Dictionary containing the API response or None if request failed
        """
        from .database import get_cached_class_info, cache_multiple_class_info
        
        # Check cache for all requested class IDs
        cached_data = get_cached_class_info(app_id, class_ids)
        
        # Determine which IDs need to be fetched from API
        missing_ids = [cid for cid in class_ids if cid not in cached_data]
        
        if not missing_ids:
            # All data was in cache
            logger.info(f"All {len(class_ids)} class info items served from cache")
            return cached_data
        
        # Fetch missing IDs from API
        logger.info(f"Fetching {len(missing_ids)} class info items from API")
        try:
            endpoint = f"{self.BASE_URL}/ISteamEconomy/GetAssetClassInfo/v1/"
            params = {
                'key': self.api_key,
                'appid': app_id,
                'class_count': len(missing_ids)
            }
            
            # Add classid parameters
            for idx, class_id in enumerate(missing_ids):
                params[f'classid{idx}'] = class_id
            
            response = self.session.get(endpoint, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            if data.get('result', {}).get('success'):
                api_data = data['result']
                # Cache the newly fetched data
                cache_multiple_class_info(app_id, api_data)
                # Merge with cached data
                cached_data.update(api_data)
                return cached_data
            else:
                logger.warning(f"API returned unsuccessful status for app {app_id}")
                # Return cached data even if API fails
                return cached_data if cached_data else None
                
        except requests.RequestException as e:
            logger.error(f"Error fetching asset class info for app {app_id}: {str(e)}")
            # Return cached data even if API fails
            return cached_data if cached_data else None
    
    def get_game_items(self, app_id: int, page: int = 1, items_per_page: int = 10) -> Optional[Dict[str, Any]]:
        """
        Get paginated items for a game with their detailed information.
        Only fetches class info for items on the current page to optimize API calls.
        
        Args:
            app_id: The Steam app ID of the game
            page: Page number (1-indexed)
            items_per_page: Number of items per page
            
        Returns:
            Dict with 'items', 'total_count', 'page', 'total_pages'
        """
        # Get asset prices (contains all items)
        prices_data = self.get_asset_prices(app_id)
        if not prices_data or 'assets' not in prices_data:
            return None
        
        all_assets = prices_data['assets']
        if not all_assets:
            return None
        
        total_count = len(all_assets)
        total_pages = (total_count + items_per_page - 1) // items_per_page
        
        # Calculate pagination
        start_index = (page - 1) * items_per_page
        end_index = start_index + items_per_page
        page_assets = all_assets[start_index:end_index]
        
        # Extract unique class IDs for current page only
        class_ids = list(set(asset.get('classid') for asset in page_assets if asset.get('classid')))
        
        # Fetch class info only for current page items
        class_info_data = self.get_asset_class_info(app_id, class_ids[:10])
        if not class_info_data:
            return None
        
        # Combine data for current page
        items = []
        # Known fields that we handle explicitly
        known_fields = {
            'classid', 'name', 'market_name', 'market_hash_name', 'type',
            'icon_url', 'icon_url_large', 'name_color', 'background_color',
            'tradable', 'marketable', 'commodity', 'descriptions', 'actions',
            'tags', 'fraudwarnings', 'market_tradable_restriction',
            'market_marketable_restriction', 'appid', 'instanceid'
        }
        
        for asset in page_assets:
            class_id = asset.get('classid')
            class_info = class_info_data.get(class_id, {})
            
            # Start with explicitly handled fields
            item = {
                'classid': class_id,
                'name': class_info.get('market_name', asset.get('name', 'Unknown')),
                'market_hash_name': class_info.get('market_hash_name', ''),
                'type': class_info.get('type', ''),
                'prices': asset.get('prices', {}),
                'original_prices': asset.get('original_prices', {}),
                'icon_url': class_info.get('icon_url', ''),
                'icon_url_large': class_info.get('icon_url_large', ''),
                'name_color': class_info.get('name_color', ''),
                'background_color': class_info.get('background_color', ''),
                'tradable': class_info.get('tradable', '0'),
                'marketable': class_info.get('marketable', '0'),
                'commodity': class_info.get('commodity', '0'),
                'descriptions': class_info.get('descriptions', {}),
                'actions': class_info.get('actions', {}),
                'tags': class_info.get('tags', {}),
                'fraudwarnings': class_info.get('fraudwarnings', ''),
                'market_tradable_restriction': class_info.get('market_tradable_restriction', '0'),
                'market_marketable_restriction': class_info.get('market_marketable_restriction', '0'),
            }
            
            # Capture any additional fields not in our known list
            extra_fields = {}
            for key, value in class_info.items():
                if key not in known_fields and not isinstance(value, (dict, list)):
                    extra_fields[key] = value
            
            if extra_fields:
                item['extra_fields'] = extra_fields
            
            items.append(item)
        
        return {
            'items': items,
            'total_count': total_count,
            'page': page,
            'total_pages': total_pages,
            'items_per_page': items_per_page
        }
