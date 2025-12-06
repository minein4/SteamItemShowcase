from flask import Flask
from dotenv import load_dotenv
import os
from .database import init_db
from .api_key_manager import get_api_key_manager

load_dotenv()


def create_app():
    """Application factory for creating Flask app instances"""
    app = Flask(__name__, 
                template_folder='../templates',
                static_folder='../static')
    
    app.config['STEAM_API_KEY'] = os.getenv('STEAM_API_KEY', '')
    
    # Initialize API Key Manager with support for multiple keys
    app.config['API_KEY_MANAGER'] = get_api_key_manager()
    
    # Initialize database
    init_db()
    
    # Register blueprints
    from app.routes import main_bp
    app.register_blueprint(main_bp)
    
    return app
