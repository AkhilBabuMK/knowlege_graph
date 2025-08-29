#!/usr/bin/env python3
"""
Demo Script for Client Presentation
Run this to demonstrate the codebase analysis system
"""

import asyncio
import json
import os
import tempfile
from pathlib import Path
from datetime import datetime

# Import our analyzer
from setup1 import CodebaseAnalyzer
from graph_visualizer import GraphVisualizer


def create_sample_codebase():
    """Create a sample codebase for demonstration"""
    
    # Create temporary directory
    temp_dir = tempfile.mkdtemp(prefix="demo_codebase_")
    
    # Sample Python files to demonstrate analysis
    sample_files = {
        "main.py": '''
import flask
from database import UserDB
from auth import authenticate_user
from utils import log_activity

app = flask.Flask(__name__)
db = UserDB()

class UserManager:
    """Manages user operations and business logic"""
    
    def __init__(self, database):
        self.db = database
        self.active_users = {}
    
    def create_user(self, username, email, password):
        """Create a new user account"""
        if self.db.user_exists(username):
            raise ValueError("User already exists")
        
        user_id = self.db.insert_user(username, email, password)
        log_activity(f"User created: {username}")
        return user_id
    
    def get_user_profile(self, user_id):
        """Retrieve user profile information"""
        return self.db.get_user(user_id)

@app.route('/login', methods=['POST'])
def login():
    """Handle user authentication"""
    data = flask.request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if authenticate_user(username, password):
        return flask.jsonify({'success': True})
    return flask.jsonify({'success': False}), 401

@app.route('/users/<int:user_id>')
def get_user(user_id):
    """Get user profile endpoint"""
    manager = UserManager(db)
    profile = manager.get_user_profile(user_id)
    return flask.jsonify(profile)

if __name__ == '__main__':
    app.run(debug=True)
''',

        "database.py": '''
import sqlite3
import hashlib
from typing import Optional, Dict, Any

class UserDB:
    """Database operations for user management"""
    
    def __init__(self, db_path: str = "users.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize database tables"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    username TEXT UNIQUE,
                    email TEXT,
                    password_hash TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
    
    def user_exists(self, username: str) -> bool:
        """Check if user exists in database"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT 1 FROM users WHERE username = ?", (username,)
            )
            return cursor.fetchone() is not None
    
    def insert_user(self, username: str, email: str, password: str) -> int:
        """Insert new user into database"""
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, password_hash)
            )
            return cursor.lastrowid
    
    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve user by ID"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT id, username, email, created_at FROM users WHERE id = ?",
                (user_id,)
            )
            row = cursor.fetchone()
            return dict(row) if row else None
    
    def authenticate(self, username: str, password: str) -> bool:
        """Authenticate user credentials"""
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                "SELECT 1 FROM users WHERE username = ? AND password_hash = ?",
                (username, password_hash)
            )
            return cursor.fetchone() is not None
''',

        "auth.py": '''
import jwt
import hashlib
from datetime import datetime, timedelta
from database import UserDB

SECRET_KEY = "your-secret-key"
db = UserDB()

class AuthenticationError(Exception):
    """Custom authentication exception"""
    pass

def hash_password(password: str) -> str:
    """Hash password using SHA256"""
    return hashlib.sha256(password.encode()).hexdigest()

def generate_token(username: str) -> str:
    """Generate JWT token for authenticated user"""
    payload = {
        'username': username,
        'exp': datetime.utcnow() + timedelta(hours=24)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

def authenticate_user(username: str, password: str) -> bool:
    """Authenticate user credentials and return token"""
    try:
        if db.authenticate(username, password):
            return True
        return False
    except Exception as e:
        raise AuthenticationError(f"Authentication failed: {str(e)}")

def verify_token(token: str) -> dict:
    """Verify JWT token and return payload"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        raise AuthenticationError("Token has expired")
    except jwt.InvalidTokenError:
        raise AuthenticationError("Invalid token")

class SessionManager:
    """Manages user sessions"""
    
    def __init__(self):
        self.active_sessions = {}
    
    def create_session(self, username: str) -> str:
        """Create new user session"""
        token = generate_token(username)
        self.active_sessions[token] = {
            'username': username,
            'created_at': datetime.utcnow()
        }
        return token
    
    def validate_session(self, token: str) -> bool:
        """Validate active session"""
        if token in self.active_sessions:
            try:
                verify_token(token)
                return True
            except AuthenticationError:
                del self.active_sessions[token]
                return False
        return False
''',

        "utils.py": '''
import logging
import json
from datetime import datetime
from typing import Any, Dict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

def log_activity(message: str, level: str = "info", extra_data: Dict[str, Any] = None):
    """Log application activity"""
    log_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'message': message,
        'extra_data': extra_data or {}
    }
    
    if level == "error":
        logger.error(json.dumps(log_entry))
    elif level == "warning":
        logger.warning(json.dumps(log_entry))
    else:
        logger.info(json.dumps(log_entry))

def validate_email(email: str) -> bool:
    """Validate email format"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def sanitize_input(input_string: str) -> str:
    """Sanitize user input to prevent SQL injection"""
    if not isinstance(input_string, str):
        return str(input_string)
    
    # Basic sanitization - replace potentially dangerous characters
    dangerous_chars = ["'", '"', ';', '--', '/*', '*/']
    sanitized = input_string
    
    for char in dangerous_chars:
        sanitized = sanitized.replace(char, '')
    
    return sanitized.strip()

class ConfigManager:
    """Manages application configuration"""
    
    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        try:
            with open(self.config_file, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning(f"Config file {self.config_file} not found, using defaults")
            return self.get_default_config()
    
    def get_default_config(self) -> Dict[str, Any]:
        """Return default configuration"""
        return {
            'database': {
                'path': 'users.db',
                'timeout': 30
            },
            'security': {
                'secret_key': 'default-secret-key',
                'token_expiry_hours': 24
            },
            'logging': {
                'level': 'INFO',
                'file': 'app.log'
            }
        }
    
    def get(self, key: str, default=None):
        """Get configuration value"""
        keys = key.split('.')
        value = self.config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
'''
    }
    
    # Write sample files
    for filename, content in sample_files.items():
        file_path = os.path.join(temp_dir, filename)
        with open(file_path, 'w') as f:
            f.write(content.strip())
    
    print(f"Sample codebase created at: {temp_dir}")
    return temp_dir


async def run_demo():
    """Run the complete demonstration"""
    
    print("="*60)
    print("CODEBASE ANALYSIS SYSTEM DEMONSTRATION")
    print("="*60)
    
    # Step 1: Create sample codebase
    print("\n1. Creating sample codebase...")
    codebase_path = create_sample_codebase()
    
    # List files in sample codebase
    print("\nSample codebase files:")
    for file in os.listdir(codebase_path):
        if file.endswith('.py'):
            file_path = os.path.join(codebase_path, file)
            with open(file_path, 'r') as f:
                lines = len(f.readlines())
            print(f"  • {file} ({lines} lines)")
    
    # Step 2: Initialize analyzer
    print("\n2. Initializing CodebaseAnalyzer...")
    try:
        analyzer = CodebaseAnalyzer(ollama_model="llama3.2:latest")  # Use fastest model for demo
        print("   ✓ Analyzer initialized successfully")
    except Exception as e:
        print(f"   ✗ Error initializing analyzer: {e}")
        print("   Please ensure Ollama is running and llama3.2:latest model is installed:")
        print("   ollama serve")
        print("   ollama pull llama3.2:latest")
        return

    # Step 3: Analyze codebase
    print("\n3. Analyzing codebase...")
    try:
        app_info = await analyzer.analyze_codebase(codebase_path, "DemoWebApp")
        print(f"   ✓ Analysis complete!")
        print(f"   • Modules analyzed: {len(app_info.modules)}")
        print(f"   • Total functions: {sum(len(m.functions) for m in app_info.modules)}")
        print(f"   • Total classes: {sum(len(m.classes) for m in app_info.modules)}")
        print(f"   • External dependencies: {len(app_info.external_dependencies)}")
    except Exception as e:
        print(f"   ✗ Analysis failed: {e}")
        return
    
    # Step 4: Generate report
    print("\n4. Generating analysis report...")
    report = analyzer.generate_analysis_report(app_info)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    report_file = f"demo_analysis_report_{timestamp}.json"
    
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"   ✓ Report saved to: {report_file}")
    
    # Step 5: Export knowledge graph
    print("\n5. Exporting knowledge graph...")
    graph_data = analyzer.export_knowledge_graph(f"demo_knowledge_graph_{timestamp}.json")
    
    print(f"   ✓ Knowledge graph exported")
    print(f"   • Total nodes: {graph_data['metadata']['total_nodes']}")
    print(f"   • Total edges: {graph_data['metadata']['total_edges']}")
    print(f"   • Node types: {graph_data['metadata']['node_types']}")
    
    # Step 6: Create visualizations
    print("\n6. Creating visualizations...")
    try:
        visualizer = GraphVisualizer()
        graph = visualizer.load_graph_from_json(f"demo_knowledge_graph_{timestamp}.json")
        
        # Generate stats
        stats = visualizer.generate_summary_stats(graph)
        
        # Create matplotlib visualization
        visualizer.create_matplotlib_visualization(
            graph, f"demo_graph_visualization_{timestamp}.png"
        )
        
        # Create interactive visualization
        visualizer.create_plotly_interactive(
            graph, f"demo_interactive_graph_{timestamp}.html"
        )
        
        # Create summary report
        visualizer.create_summary_report(
            stats, f"demo_summary_report_{timestamp}.png"
        )
        
        print("   ✓ All visualizations created successfully")
        
    except ImportError as e:
        print(f"   ! Visualization libraries not available: {e}")
        print("   Install with: pip install matplotlib plotly")
    except Exception as e:
        print(f"   ✗ Visualization error: {e}")
    
    # Step 7: Display key insights
    print("\n" + "="*60)
    print("KEY INSIGHTS FROM ANALYSIS")
    print("="*60)
    
    print(f"\n📊 Application Overview:")
    print(f"   • Application Name: {app_info.name}")
    print(f"   • Total Modules: {len(app_info.modules)}")
    print(f"   • Total Functions: {sum(len(m.functions) for m in app_info.modules)}")
    print(f"   • Total Classes: {sum(len(m.classes) for m in app_info.modules)}")
    print(f"   • Lines of Code: {sum(m.size_lines for m in app_info.modules):,}")
    
    print(f"\n🔧 Technical Stack:")
    languages = set(m.language for m in app_info.modules)
    print(f"   • Languages: {', '.join(languages)}")
    print(f"   • External Dependencies: {len(app_info.external_dependencies)}")
    if app_info.external_dependencies:
        print(f"     - {', '.join(app_info.external_dependencies[:5])}")
        if len(app_info.external_dependencies) > 5:
            print(f"     - ... and {len(app_info.external_dependencies) - 5} more")
    
    print(f"\n📁 Module Breakdown:")
    for module in app_info.modules:
        print(f"   • {module.file_name}")
        print(f"     - Functions: {len(module.functions)}")
        print(f"     - Classes: {len(module.classes)}")
        print(f"     - Business Domain: {module.business_domain or 'General'}")
        if module.key_responsibilities:
            print(f"     - Key Role: {module.key_responsibilities[0]}")
    
    print(f"\n🔗 Interconnections:")
    total_connections = analyzer.knowledge_graph.number_of_edges()
    print(f"   • Total Relationships: {total_connections}")
    
    # Show function call relationships
    function_calls = 0
    for u, v, data in analyzer.knowledge_graph.edges(data=True):
        if data.get('relationship') == 'calls':
            function_calls += 1
    
    print(f"   • Function Calls: {function_calls}")
    print(f"   • Dependencies: {len(app_info.external_dependencies)}")
    
    print(f"\n🎯 Business Logic Identification:")
    business_domains = set()
    for module in app_info.modules:
        if module.business_domain:
            business_domains.add(module.business_domain)
    
    if business_domains:
        print(f"   • Identified Domains: {', '.join(business_domains)}")
    else:
        print("   • No specific business domains identified in this sample")
    
    # Step 8: Show generated files
    print("\n" + "="*60)
    print("GENERATED FILES FOR CLIENT PRESENTATION")
    print("="*60)
    
    generated_files = [
        f"demo_analysis_report_{timestamp}.json",
        f"demo_knowledge_graph_{timestamp}.json",
        f"demo_graph_visualization_{timestamp}.png",
        f"demo_interactive_graph_{timestamp}.html",
        f"demo_summary_report_{timestamp}.png"
    ]
    
    existing_files = [f for f in generated_files if os.path.exists(f)]
    
    print("\n📄 Files ready for presentation:")
    for i, file in enumerate(existing_files, 1):
        size = os.path.getsize(file) / 1024  # Size in KB
        print(f"   {i}. {file} ({size:.1f} KB)")
    
    print(f"\n🚀 DEMO COMPLETE!")
    print(f"   Total time: Analysis of {len(app_info.modules)} modules")
    print(f"   Knowledge graph with {analyzer.knowledge_graph.number_of_nodes()} nodes")
    print(f"   Ready for client presentation!")
    
    # Clean up sample codebase
    import shutil
    shutil.rmtree(codebase_path)
    print(f"\n🧹 Cleaned up temporary files")
    
    return {
        'app_info': app_info,
        'report': report,
        'graph_data': graph_data,
        'generated_files': existing_files
    }


def print_usage_instructions():
    """Print instructions for using the system with real codebases"""
    
    print("\n" + "="*60)
    print("USING WITH YOUR REAL CODEBASE")
    print("="*60)
    
    print("""
📋 PREPARATION STEPS:

1. Install Requirements:
   pip install -r requirements.txt

2. Setup Ollama:
   # Install Ollama from ollama.ai
   ollama serve
   ollama pull codellama:13b  # or codellama:7b for faster analysis

3. Prepare Your Codebase:
   • Ensure code files are accessible
   • Remove sensitive information if needed
   • Note any special file structures

🔧 ANALYSIS COMMANDS:

For Single Application:
   from codebase_analyzer import CodebaseAnalyzer
   
   analyzer = CodebaseAnalyzer()
   app_info = await analyzer.analyze_codebase("/path/to/your/code", "AppName")

For Multiple Applications:
   apps = []
   for path in ["/app1", "/app2", "/app3"]:
       app_info = await analyzer.analyze_codebase(path)
       apps.append(app_info)

🎨 VISUALIZATION:
   
   python graph_visualizer.py knowledge_graph.json --format=all

📊 ENTERPRISE FEATURES:

• Supports 10+ programming languages
• Handles codebases with 1000+ files
• Identifies inter-application dependencies
• Extracts business logic and domain information
• Creates interactive knowledge graphs
• Generates comprehensive reports

🚀 PRODUCTION DEPLOYMENT:

• Docker containers for scalability
• REST API for integration
• Web dashboard for visualization
• CI/CD pipeline integration
• Multi-tenant support

""")


if __name__ == "__main__":
    print("Starting Codebase Analysis Demo...")
    
    # Check if this is just a help request
    import sys
    if len(sys.argv) > 1 and sys.argv[1] in ['--help', '-h', 'help']:
        print_usage_instructions()
        exit(0)
    
    # Run the demo
    try:
        result = asyncio.run(run_demo())
        print_usage_instructions()
        
    except KeyboardInterrupt:
        print("\n\nDemo interrupted by user")
    except Exception as e:
        print(f"\nDemo failed with error: {e}")
        print("\nTroubleshooting:")
        print("1. Ensure Ollama is running: ollama serve")
        print("2. Install required model: ollama pull codellama:code")
        print("3. Check Python dependencies: pip install -r requirements.txt")
        print("4. Run with --help for more information")