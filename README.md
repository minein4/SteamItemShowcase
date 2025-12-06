# Steam Item Showcase

A Python-based web application for looking up Steam game items and displaying their prices in a Steam Community Market-like interface. Features multi-API key support for improved reliability and throughput.

## Features

- ✅ **Steam API Integration**: Fetch item data using the Steam API
- ✅ **Multiple API Key Support**: Automatic failover and load balancing across multiple keys
- ✅ **App ID Lookup**: Search items by Steam App ID with server-side pagination
- ✅ **Market-Style Display**: Beautiful UI matching Steam Community Market design
- ✅ **Multi-Currency Pricing**: View prices in multiple currencies
- ✅ **Item Details**: Display item properties, icons, tradability status, and more
- ✅ **Permanent Caching**: SQLite database with SHA256 versioning - never expires
- ✅ **Version History**: Track all item data versions with timestamps
- ✅ **Raw JSON Export**: View raw JSON data and compare versions
- ✅ **Responsive Design**: Works on desktop and mobile devices

## Quick Start

### Prerequisites

- Python 3.7 or higher
- pip (Python package manager)
- One or more Steam API keys (get from https://steamcommunity.com/dev/apikey)

### Installation

1. **Navigate to the project directory**:
   
   ```bash
   cd e:\SteamItemShowcase
   ```

2. **Create a virtual environment** (recommended):
   
   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows
   source venv/bin/activate  # macOS/Linux
   ```

3. **Install dependencies**:
   
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure API keys** - Copy and edit the environment file:
   
   ```bash
   cp .env.example .env
   ```

5. **Start the application**:
   
   ```bash
   python run.py
   ```

6. **Open in browser**: http://localhost:5000

## API Key Configuration

The app supports both single and multiple API keys. Edit your `.env` file accordingly:

### Single API Key (Legacy)

```env
STEAM_API_KEY=your_api_key_here
```

### Multiple API Keys (Recommended)

```env
STEAM_API_KEYS=key1,key2,key3
```

**Why use multiple keys?**

- Higher rate limits (3x more API calls per minute)
- Automatic failover if one key hits the limit
- Better reliability and uptime
- Load balanced across keys

## How It Works

### API Flow

1. **GetAssetPrices**: Fetches all items and their base prices for a game
2. **GetAssetClassInfo**: Retrieves detailed information about each item (icons, properties, etc.)
3. **Data Caching**: Results stored in SQLite with content hashing
4. **Version History**: All versions preserved with timestamps
5. **Automatic Failover**: If key hits rate limit (403), rotates to next key

### Multi-Key Request Flow

```
HTTP Request
    ↓
Route Handler
    ↓
Get APIKeyManager
    ↓
Create SteamAPIClient with manager
    ↓
_make_request() with key rotation
    ↓
403 Error? → Try next key (max 3 attempts)
    ↓
Success → Cache and return
```

### Caching Strategy

- **Never Expires**: Cache persists indefinitely
- **Content Versioning**: SHA256 hashing tracks content changes
- **History Tracking**: All versions stored with timestamps
- **Fallback Support**: Returns cache if all API keys fail

## Project Structure

```
SteamItemShowcase/
├── app/
│   ├── __init__.py              # Flask app factory & APIKeyManager init
│   ├── api_key_manager.py       # Multiple key management & rotation
│   ├── routes.py                # Route handlers & views
│   ├── steam_api.py             # Steam API client with retry logic
│   ├── database.py              # SQLite caching with versioning
│   └── old/                     # Legacy files archive
├── static/
│   ├── css/style.css            # Steam market-style UI
│   └── js/main.js               # Frontend functionality
├── templates/
│   ├── index.html               # Home & search page
│   └── item_detail.html         # Item detail with version history
├── run.py                       # Application entry point
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment template
└── README.md                    # This file
```

## API Endpoints

### GET `/`

Home page with search interface

### GET `/<app_id>/`

Paginated item list for a Steam app ID

- **Query Parameters**: `?page=1` (default: 1)
- **Returns**: HTML page with 10 items per page

### GET `/<app_id>/<item_slug>`

Item detail page showing all information and versions

- **Query Parameters**: 
  - `?raw=1` - Returns JSON instead of HTML
  - `?hash=<sha256_hash>` - View specific version
- **Returns**: Item details with version history

### GET `/cache/stats`

Cache statistics (JSON)

- **Returns**: Total items, versions, cache size info

### POST `/search`

Search for items by App ID (form submission)

- **Body**: `{ "app_id": 1706000 }`
- **Returns**: Redirect to `/<app_id>/`

### GET `/api/items/<app_id>`

REST API endpoint for item data

- **Query Parameters**: `?page=1` (default: 1)
- **Returns**: JSON with paginated items

## Features in Detail

### Multi-API Key Support

- **Round-Robin Distribution**: Requests distributed across all keys
- **Automatic Failover**: 403 errors trigger key rotation
- **Error Tracking**: Per-key error counters for monitoring
- **Backward Compatible**: Single key setups still work unchanged

### Caching System

- **Permanent Storage**: Items never expire from cache
- **SHA256 Hashing**: Content versioning with hash tracking
- **Version History**: Full audit trail of all changes
- **Fallback Support**: Returns cache if all API calls fail

### Frontend Features

- **Pagination**: 10 items per page, server-side handled
- **Version History**: View all cached versions with timestamps
- **Raw JSON**: Export raw JSON for debugging

## Example Usage

1. **Start the app**:
   
   ```bash
   python run.py
   ```

2. **Search for items** (e.g., TF2):
   
   - App ID: `440`
   - Or any Steam app with market data

3. **View item details**:
   
   - Click any item to see full information
   - Check version history for cached versions
   - Export raw JSON for API analysis

4. **Check cache status**:
   
   - Visit `/cache/stats` for cache statistics

## Example App IDs

| Game                | App ID |
| ------------------- | ------ |
| CS:GO               | 730    |
| Team Fortress 2     | 440    |
| Dota 2              | 570    |
| PUBG: Battlegrounds | 578080 |

## Performance Notes

- **Single Key**: ~60-100 API calls/minute (Steam's rate limit)
- **Multiple Keys**: ~180-300 API calls/minute (N × single key limit)
- **Cache Hit**: <50ms (no API call)
- **Cache Miss**: ~1-5 seconds (full API request)

## Troubleshooting

### "Steam API key not configured"

- **Solution**: Verify `STEAM_API_KEY` or `STEAM_API_KEYS` is set in `.env`
- **Solution**: Restart Flask after updating `.env`

### "Failed to fetch items from Steam API"

- **Verify**: API key is valid and has ISteamEconomy access
- **Verify**: App ID has market data available
- **Check Logs**: Look for 403 (rate limited) or 404 (invalid app)

### Rate limit (403) errors with single key

- **Solution**: Add more keys using `STEAM_API_KEYS=key1,key2,key3`
- **Solution**: Wait ~24 hours for rate limit window to reset

### Port already in use

- **Change port** in `.env` via `PORT=5001`
- **Or kill** existing process on port 5000

### Database errors

- **Clear cache**: Delete `steam_cache.db` (data will be re-fetched)
- **Check disk space**: Ensure disk has space for database

## Environment Variables

| Variable         | Required  | Example          | Notes                                          |
| ---------------- | --------- | ---------------- | ---------------------------------------------- |
| `STEAM_API_KEY`  | Optional* | `XXXXXXX`        | Legacy single key (use STEAM_API_KEYS instead) |
| `STEAM_API_KEYS` | Optional* | `key1,key2,key3` | Multiple keys (preferred)                      |
| `FLASK_ENV`      | No        | `production`     | development or production                      |
| `PORT`           | No        | `5000`           | Server port (default: 5000)                    |

*At least one must be set for the app to work

## Architecture

### Multi-Key Management (`api_key_manager.py`)

- Loads keys from `STEAM_API_KEYS` or `STEAM_API_KEY`
- Round-robin distribution with `get_key()`
- Error tracking per key with `mark_key_error()`
- Global singleton instance via `get_api_key_manager()`

### Steam API Client (`steam_api.py`)

- Accepts optional `api_key_manager` parameter
- Centralized `_make_request()` method with retry logic
- 403 detection triggers automatic key rotation
- Retry mechanism: MAX_RETRIES=3, RETRY_DELAY=1 second
- Fallback to cache if all keys fail

### Database Layer (`database.py`)

- SQLite3 with permanent versioning
- SHA256 content hashing for change detection
- Tables: `asset_prices`, `asset_class_info`
- Functions for cache get/set with versioning
- Statistics API for monitoring cache health

### Routes & Views (`routes.py`)

- Server-side pagination (10 items/page)
- Version history retrieval and display
- Raw JSON export with hash support
- Proper error handling with fallbacks

## Development

### Running Tests

```bash
# Syntax check
python -m py_compile app/*.py

# Run app
python run.py
```

### Debugging

- Enable debug logging in Flask
- Check `/cache/stats` for cache metrics
- View raw JSON via `?raw=1` query param
- Monitor logs for key rotation messages

## License

This project is provided as-is for educational purposes.

## Additional Resources

- [Steam API Documentation](https://developer.valvesoftware.com/wiki/Steam_Web_API)
- [Flask Documentation](https://flask.palletsprojects.com/)
- [Steam Community Market](https://steamcommunity.com/market/)
- [SQLite Documentation](https://www.sqlite.org/docs.html)
