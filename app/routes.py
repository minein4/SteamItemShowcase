from flask import Blueprint, render_template, request, jsonify, current_app, redirect, url_for
from app.steam_api import SteamAPIClient
import logging
import re

logger = logging.getLogger(__name__)

main_bp = Blueprint('main', __name__)


def slugify(text):
    """Convert text to URL-friendly slug"""
    text = str(text).lower()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[-\s]+', '-', text)
    return text.strip('-')


def format_price(price_cents, currency):
    """Format price with currency symbol"""
    currency_symbols = {
        'USD': '$', 'EUR': '€', 'GBP': '£', 'JPY': '¥',
        'RUB': '₽', 'CNY': '¥', 'INR': '₹', 'KRW': '₩',
        'SEK': 'kr', 'NOK': 'kr', 'DKK': 'kr'
    }
    
    symbol = currency_symbols.get(currency, currency)
    
    # Currencies without decimal places
    if currency in ['JPY', 'KRW', 'RUB', 'CLP', 'INR', 'VND', 'IDR', 'THB', 'PHP']:
        return f"{symbol}{price_cents:,.0f}"
    
    # Standard currency with 2 decimal places
    return f"{symbol}{price_cents / 100:.2f}"


@main_bp.route('/')
def index():
    """Home page"""
    return render_template('index.html')


@main_bp.route('/<int:app_id>/')
def search_results(app_id):
    """
    Show search results for a specific app ID with pagination
    """
    api_key_manager = current_app.config.get('API_KEY_MANAGER')
    if not api_key_manager:
        return render_template('index.html', error='Steam API key not configured'), 400
    
    # Get page number from query string (default to 1)
    page = request.args.get('page', 1, type=int)
    if page < 1:
        page = 1
    
    try:
        client = SteamAPIClient(api_key_manager=api_key_manager)
        result = client.get_game_items(app_id, page=page, items_per_page=10)
        
        if result is None:
            return render_template('index.html', error='Failed to fetch items from Steam API'), 500
        
        return render_template('index.html', 
                             items=result['items'], 
                             app_id=app_id,
                             total_count=result['total_count'],
                             current_page=result['page'],
                             total_pages=result['total_pages'])
        
    except Exception as e:
        logger.error(f"Error in search_results: {str(e)}")
        return render_template('index.html', error=str(e)), 500


@main_bp.route('/<int:app_id>/<item_slug>')
def item_detail(app_id, item_slug):
    """
    Item detail page showing full information and all prices
    """
    api_key_manager = current_app.config.get('API_KEY_MANAGER')
    if not api_key_manager:
        return render_template('item_detail.html', item={}, format_price=format_price, app_id=app_id, error='Steam API key not configured'), 400
    
    try:
        client = SteamAPIClient(api_key_manager=api_key_manager)
        # Search through all pages to find the item
        page = 1
        max_pages = 100  # Safety limit
        found_item = None
        class_id = None
        
        while page <= max_pages:
            result = client.get_game_items(app_id, page=page, items_per_page=10)
            
            if result is None:
                return render_template('item_detail.html', item={}, format_price=format_price, app_id=app_id, error='Failed to fetch items'), 500
            
            # Find the specific item by matching slug
            for i in result['items']:
                if slugify(i.get('name', '')) == item_slug or slugify(i.get('market_hash_name', '')) == item_slug:
                    found_item = i
                    class_id = i.get('classid')
                    break
            
            if found_item:
                break
            
            # Check if there are more pages
            if page >= result['total_pages']:
                break
            page += 1
        
        if not found_item:
            return render_template('item_detail.html', item={}, format_price=format_price, app_id=app_id, error='Item not found'), 404
        
        # Check if raw JSON or specific version requested
        from .database import get_item_versions, get_item_by_hash
        show_raw = request.args.get('raw') == '1'
        requested_hash = request.args.get('hash')
        
        # If specific hash requested, get that version
        if requested_hash and class_id:
            version_data = get_item_by_hash(app_id, class_id, requested_hash)
            if version_data:
                if show_raw:
                    return jsonify(version_data)
                found_item.update(version_data)
        
        # If raw view requested, return JSON with versions
        if show_raw:
            versions = get_item_versions(app_id, class_id) if class_id else []
            version_list = []
            for v in versions:
                version_list.append({
                    'hash': v['hash'],
                    'cached_at': v['cached_at'],
                    'is_current': v['is_current'],
                    'url': f'/{app_id}/{item_slug}?hash={v["hash"]}'
                })
            return jsonify({
                'current': found_item,
                'versions': version_list
            })
        
        # Get version history for display
        versions = get_item_versions(app_id, class_id) if class_id else []
        
        return render_template('item_detail.html', item=found_item, format_price=format_price, app_id=app_id, versions=versions)
        
    except Exception as e:
        logger.error(f"Error in item_detail: {str(e)}")
        return render_template('item_detail.html', item={}, format_price=format_price, app_id=app_id, error=str(e)), 500


@main_bp.route('/api/items/<int:app_id>', methods=['GET'])
def get_items(app_id):
    """
    API endpoint to fetch items for a specific Steam app ID.
    
    Returns JSON with items formatted for market display.
    """
    api_key_manager = current_app.config.get('API_KEY_MANAGER')
    if not api_key_manager:
        return jsonify({'error': 'Steam API key not configured'}), 400
    
    # Get page number from query string (default to 1)
    page = request.args.get('page', 1, type=int)
    
    try:
        client = SteamAPIClient(api_key_manager=api_key_manager)
        result = client.get_game_items(app_id, page=page, items_per_page=10)
        
        if result is None:
            return jsonify({'error': 'Failed to fetch items from Steam API'}), 500
        
        return jsonify({
            'success': True,
            'app_id': app_id,
            'items': result['items'],
            'total_count': result['total_count'],
            'page': result['page'],
            'total_pages': result['total_pages']
        })
        
    except Exception as e:
        logger.error(f"Error in get_items: {str(e)}")
        return jsonify({'error': str(e)}), 500


@main_bp.route('/search', methods=['POST'])
def search_items():
    """
    Handle search/fetch request for items by app ID.
    Redirects to the new URL structure.
    """
    data = request.get_json()
    app_id = data.get('app_id')
    
    if not app_id:
        return jsonify({'error': 'app_id is required'}), 400
    
    try:
        app_id = int(app_id)
    except (ValueError, TypeError):
        return jsonify({'error': 'app_id must be a valid integer'}), 400
    
    # Return redirect URL instead of data
    return jsonify({
        'success': True,
        'redirect': f'/{app_id}/'
    })


@main_bp.route('/cache/stats')
def cache_stats():
    """View cache statistics"""
    from .database import get_cache_stats
    
    stats = get_cache_stats()
    return jsonify(stats)
