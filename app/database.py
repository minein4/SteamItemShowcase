import sqlite3
import json
import os
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any, List
import logging

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'steam_cache.db')


def _hash_data(data: Dict[str, Any]) -> str:
    """Generate SHA256 hash of data for versioning"""
    json_str = json.dumps(data, sort_keys=True)
    return hashlib.sha256(json_str.encode()).hexdigest()


def init_db():
    """Initialize the database with required tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if we need to migrate existing tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='asset_prices'")
    old_table_exists = cursor.fetchone() is not None
    
    if old_table_exists:
        # Check if old schema (needs migration)
        cursor.execute("PRAGMA table_info(asset_prices)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'data_hash' not in columns:
            logger.info("Migrating old database schema...")
            # Backup and recreate tables
            cursor.execute('DROP TABLE IF EXISTS asset_prices')
            cursor.execute('DROP TABLE IF EXISTS asset_class_info')
    
    # Table for caching asset prices (list of all items)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS asset_prices (
            app_id INTEGER NOT NULL,
            data_hash TEXT NOT NULL,
            raw_json TEXT NOT NULL,
            cached_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_current INTEGER DEFAULT 1,
            PRIMARY KEY (app_id, data_hash)
        )
    ''')
    
    # Table for caching individual item class info with versioning
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS asset_class_info (
            app_id INTEGER NOT NULL,
            class_id TEXT NOT NULL,
            data_hash TEXT NOT NULL,
            raw_json TEXT NOT NULL,
            cached_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_current INTEGER DEFAULT 1,
            PRIMARY KEY (app_id, class_id, data_hash)
        )
    ''')
    
    # Create indexes for faster lookups
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_asset_prices_current 
        ON asset_prices(app_id, is_current, cached_at)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_class_info_current 
        ON asset_class_info(app_id, class_id, is_current, cached_at)
    ''')
    
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_class_info_hash 
        ON asset_class_info(app_id, class_id, data_hash)
    ''')
    
    conn.commit()
    conn.close()
    logger.info(f"Database initialized at {DB_PATH}")


def get_cached_asset_prices(app_id: int) -> Optional[Dict[str, Any]]:
    """Get cached asset prices for an app (most recent version)"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT raw_json FROM asset_prices 
        WHERE app_id = ? AND is_current = 1
        ORDER BY cached_at DESC LIMIT 1
    ''', (app_id,))
    
    row = cursor.fetchone()
    conn.close()
    
    if row:
        logger.info(f"Cache HIT for asset prices - App {app_id}")
        return json.loads(row[0])
    
    logger.info(f"Cache MISS for asset prices - App {app_id}")
    return None


def cache_asset_prices(app_id: int, data: Dict[str, Any]):
    """Cache asset prices for an app with versioning"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    data_hash = _hash_data(data)
    raw_json = json.dumps(data)
    
    # Check if this exact version already exists
    cursor.execute('''
        SELECT 1 FROM asset_prices WHERE app_id = ? AND data_hash = ?
    ''', (app_id, data_hash))
    
    if cursor.fetchone():
        logger.info(f"Asset prices for App {app_id} already cached (hash: {data_hash[:8]}...)")
        conn.close()
        return
    
    # Mark all previous versions as not current
    cursor.execute('''
        UPDATE asset_prices SET is_current = 0 WHERE app_id = ?
    ''', (app_id,))
    
    # Insert new version
    cursor.execute('''
        INSERT INTO asset_prices (app_id, data_hash, raw_json, cached_at, is_current)
        VALUES (?, ?, ?, ?, 1)
    ''', (app_id, data_hash, raw_json, datetime.now().isoformat()))
    
    conn.commit()
    conn.close()
    logger.info(f"Cached new version of asset prices for App {app_id} (hash: {data_hash[:8]}...)")


def get_cached_class_info(app_id: int, class_ids: list) -> Dict[str, Any]:
    """Get cached class info for multiple class IDs (most recent versions). Returns dict with available cached data."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cached_data = {}
    
    for class_id in class_ids:
        cursor.execute('''
            SELECT raw_json FROM asset_class_info 
            WHERE app_id = ? AND class_id = ? AND is_current = 1
            ORDER BY cached_at DESC LIMIT 1
        ''', (app_id, class_id))
        
        row = cursor.fetchone()
        if row:
            cached_data[class_id] = json.loads(row[0])
    
    conn.close()
    
    if cached_data:
        logger.info(f"Cache HIT for {len(cached_data)}/{len(class_ids)} class info items - App {app_id}")
    
    return cached_data


def cache_multiple_class_info(app_id: int, class_data: Dict[str, Dict[str, Any]]):
    """Cache multiple class info entries at once with versioning"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    now = datetime.now().isoformat()
    new_versions = 0
    
    for class_id, info in class_data.items():
        data_hash = _hash_data(info)
        raw_json = json.dumps(info)
        
        # Check if this exact version already exists
        cursor.execute('''
            SELECT 1 FROM asset_class_info 
            WHERE app_id = ? AND class_id = ? AND data_hash = ?
        ''', (app_id, class_id, data_hash))
        
        if cursor.fetchone():
            # Version already exists, just mark it as current
            cursor.execute('''
                UPDATE asset_class_info SET is_current = 0 
                WHERE app_id = ? AND class_id = ?
            ''', (app_id, class_id))
            cursor.execute('''
                UPDATE asset_class_info SET is_current = 1 
                WHERE app_id = ? AND class_id = ? AND data_hash = ?
            ''', (app_id, class_id, data_hash))
        else:
            # New version - mark old as not current and insert new
            cursor.execute('''
                UPDATE asset_class_info SET is_current = 0 
                WHERE app_id = ? AND class_id = ?
            ''', (app_id, class_id))
            
            cursor.execute('''
                INSERT INTO asset_class_info (app_id, class_id, data_hash, raw_json, cached_at, is_current)
                VALUES (?, ?, ?, ?, ?, 1)
            ''', (app_id, class_id, data_hash, raw_json, now))
            new_versions += 1
    
    conn.commit()
    conn.close()
    logger.info(f"Cached {len(class_data)} class info entries for App {app_id} ({new_versions} new versions)")


def get_item_versions(app_id: int, class_id: str) -> List[Dict[str, Any]]:
    """Get all cached versions of an item"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT data_hash, raw_json, cached_at, is_current 
        FROM asset_class_info 
        WHERE app_id = ? AND class_id = ?
        ORDER BY cached_at DESC
    ''', (app_id, class_id))
    
    rows = cursor.fetchall()
    conn.close()
    
    versions = []
    for row in rows:
        versions.append({
            'hash': row[0],
            'data': json.loads(row[1]),
            'cached_at': row[2],
            'is_current': bool(row[3])
        })
    
    return versions


def get_item_by_hash(app_id: int, class_id: str, data_hash: str) -> Optional[Dict[str, Any]]:
    """Get a specific version of an item by hash"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT raw_json FROM asset_class_info 
        WHERE app_id = ? AND class_id = ? AND data_hash = ?
    ''', (app_id, class_id, data_hash))
    
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return json.loads(row[0])
    return None


def get_cache_stats() -> Dict[str, Any]:
    """Get statistics about the cache"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(DISTINCT app_id) FROM asset_prices')
    prices_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM asset_prices')
    total_price_versions = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM asset_class_info WHERE is_current = 1')
    current_items = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM asset_class_info')
    total_versions = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(DISTINCT app_id) FROM asset_class_info')
    apps_count = cursor.fetchone()[0]
    
    cursor.execute('''
        SELECT COUNT(*) FROM (
            SELECT app_id, class_id FROM asset_class_info 
            GROUP BY app_id, class_id HAVING COUNT(*) > 1
        )
    ''')
    items_with_versions = cursor.fetchone()[0]
    
    conn.close()
    
    return {
        'cached_apps': prices_count,
        'total_price_versions': total_price_versions,
        'current_items': current_items,
        'total_item_versions': total_versions,
        'unique_apps': apps_count,
        'items_with_multiple_versions': items_with_versions,
        'note': 'Cache never expires - all versions preserved'
    }
