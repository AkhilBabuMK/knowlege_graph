#!/usr/bin/env python3
"""
Enterprise Codebase Analysis System with Knowledge Graph Generation
Analyzes codebases using Ollama LLM and creates structured knowledge graphs
"""

import os
import json
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
import hashlib
import fnmatch

from langchain_community.llms import Ollama
from langchain.prompts import PromptTemplate
from langchain.schema import BaseOutputParser
import networkx as nx


# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@dataclass
class FunctionInfo:
    """Information about a function"""
    name: str
    parameters: List[str]
    return_type: str
    description: str
    calls_functions: List[str]
    called_by: List[str]
    complexity_level: str
    business_logic: str


@dataclass
class ClassInfo:
    """Information about a class"""
    name: str
    inheritance: List[str]
    methods: List[FunctionInfo]
    attributes: List[str]
    description: str
    design_pattern: str
    business_purpose: str


@dataclass
class ModuleInfo:
    """Information about a module/file"""
    file_path: str
    file_name: str
    file_hash: str
    language: str
    size_lines: int
    functions: List[FunctionInfo]
    classes: List[ClassInfo]
    imports: List[str]
    external_dependencies: List[str]
    database_connections: List[str]
    api_endpoints: List[str]
    business_domain: str
    description: str
    key_responsibilities: List[str]
    interconnections: List[str]


@dataclass
class ApplicationInfo:
    """Information about an application"""
    name: str
    modules: List[ModuleInfo]
    external_dependencies: List[str]
    inter_app_dependencies: List[str]
    architecture_pattern: str
    business_domain: str
    description: str


class CodebaseAnalyzer:
    """Main analyzer class for processing codebases"""
    
    def __init__(self, ollama_model: str = "llama3.2:latest", base_url: str = "http://localhost:11434"):
        """Initialize the analyzer with Ollama model"""
        self.llm = Ollama(model=ollama_model, base_url=base_url)
        self.knowledge_graph = nx.DiGraph()
        self.analysis_results = {}
        
        # File extensions to analyze
        self.supported_extensions = {
            '.py': 'python',
            '.js': 'javascript',
            '.ts': 'typescript',
            '.java': 'java',
            '.cpp': 'cpp',
            '.c': 'c',
            '.cs': 'csharp',
            '.php': 'php',
            '.rb': 'ruby',
            '.go': 'go',
            '.rs': 'rust'
        }
        
        # Files to ignore
        self.ignore_patterns = [
            '*.pyc', '__pycache__', '.git', '.svn', 'node_modules',
            '.env', '*.log', '*.tmp', 'venv', '.venv', 'dist', 'build'
        ]

    def _should_ignore_file(self, file_path: str) -> bool:
        """Check if file should be ignored"""
        for pattern in self.ignore_patterns:
            if fnmatch.fnmatch(file_path, pattern) or fnmatch.fnmatch(os.path.basename(file_path), pattern):
                return True
        return False

    def _get_file_hash(self, content: str) -> str:
        """Generate hash for file content"""
        return hashlib.md5(content.encode()).hexdigest()

    def _parse_llm_response(self, response: str, file_path: str) -> Optional[Dict[str, Any]]:
        """Parse LLM response with robust error handling and fallback methods"""
        
        # Method 1: Direct JSON parsing
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            logger.debug(f"Direct JSON parsing failed for {file_path}")
        
        # Method 2: Extract JSON block from response
        try:
            # Find JSON block boundaries
            start_markers = ['{', '```json\n{', '```\n{']
            end_markers = ['}', '}\n```', '}```']
            
            for start_marker in start_markers:
                start_idx = response.find(start_marker)
                if start_idx >= 0:
                    if start_marker != '{':
                        start_idx = response.find('{', start_idx)
                    
                    # Find matching closing brace
                    brace_count = 0
                    end_idx = start_idx
                    
                    for i, char in enumerate(response[start_idx:], start_idx):
                        if char == '{':
                            brace_count += 1
                        elif char == '}':
                            brace_count -= 1
                            if brace_count == 0:
                                end_idx = i + 1
                                break
                    
                    if end_idx > start_idx:
                        json_str = response[start_idx:end_idx]
                        try:
                            return json.loads(json_str)
                        except json.JSONDecodeError:
                            continue
            
            logger.debug(f"JSON extraction failed for {file_path}")
        except Exception as e:
            logger.debug(f"JSON extraction error for {file_path}: {e}")
        
        # Method 3: Try to fix common JSON issues
        try:
            # Clean up common issues
            cleaned_response = response.strip()
            
            # Remove markdown code blocks
            if cleaned_response.startswith('```json'):
                cleaned_response = cleaned_response[7:]
            if cleaned_response.startswith('```'):
                cleaned_response = cleaned_response[3:]
            if cleaned_response.endswith('```'):
                cleaned_response = cleaned_response[:-3]
            
            # Find JSON boundaries
            start_idx = cleaned_response.find('{')
            end_idx = cleaned_response.rfind('}') + 1
            
            if start_idx >= 0 and end_idx > start_idx:
                json_str = cleaned_response[start_idx:end_idx]
                
                # Fix common JSON issues
                json_str = self._fix_json_issues(json_str)
                
                return json.loads(json_str)
                
        except Exception as e:
            logger.debug(f"JSON cleanup failed for {file_path}: {e}")
        
        # Method 4: Create fallback response
        logger.warning(f"All JSON parsing methods failed for {file_path}, creating fallback")
        return self._create_fallback_response(file_path)
    
    def _fix_json_issues(self, json_str: str) -> str:
        """Fix common JSON formatting issues"""
        import re
        
        # Fix trailing commas
        json_str = re.sub(r',(\s*[}\]])', r'\1', json_str)
        
        # Fix unquoted keys (simple cases)
        json_str = re.sub(r'(\w+):\s*', r'"\1": ', json_str)
        
        # Fix already quoted keys that got double-quoted
        json_str = re.sub(r'""(\w+)""\s*:', r'"\1":', json_str)
        
        # Fix single quotes
        json_str = json_str.replace("'", '"')
        
        # Fix newlines in strings
        json_str = json_str.replace('\n', '\\n')
        
        return json_str
    
    def _create_fallback_response(self, file_path: str) -> Dict[str, Any]:
        """Create a fallback response when JSON parsing fails completely"""
        
        file_name = os.path.basename(file_path)
        file_ext = Path(file_path).suffix.lower()
        
        # Try to read file and extract basic info
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            # Basic pattern matching for different languages
            functions = []
            classes = []
            imports = []
            
            if file_ext == '.py':
                functions = self._extract_python_functions(content)
                classes = self._extract_python_classes(content)
                imports = self._extract_python_imports(content)
            elif file_ext in ['.js', '.ts']:
                functions = self._extract_js_functions(content)
                classes = self._extract_js_classes(content)
                imports = self._extract_js_imports(content)
            elif file_ext == '.java':
                functions = self._extract_java_methods(content)
                classes = self._extract_java_classes(content)
                imports = self._extract_java_imports(content)
            
            return {
                "functions": [{"name": func, "parameters": [], "return_type": "", 
                             "description": f"Function {func} from {file_name}",
                             "calls_functions": [], "complexity_level": "medium",
                             "business_logic": ""} for func in functions],
                "classes": [{"name": cls, "inheritance": [], "methods": [],
                           "attributes": [], "description": f"Class {cls} from {file_name}",
                           "design_pattern": "", "business_purpose": ""} for cls in classes],
                "imports": imports,
                "external_dependencies": imports,  # Use imports as dependencies
                "database_connections": [],
                "api_endpoints": [],
                "business_domain": "",
                "description": f"Auto-generated fallback analysis for {file_name}",
                "key_responsibilities": [f"Functionality in {file_name}"],
                "interconnections": []
            }
            
        except Exception as e:
            logger.error(f"Fallback analysis failed for {file_path}: {e}")
            
            # Absolute minimal fallback
            return {
                "functions": [],
                "classes": [],
                "imports": [],
                "external_dependencies": [],
                "database_connections": [],
                "api_endpoints": [],
                "business_domain": "",
                "description": f"Minimal analysis for {file_name}",
                "key_responsibilities": [],
                "interconnections": []
            }
    
    def _extract_python_functions(self, content: str) -> List[str]:
        """Extract Python function names using regex"""
        import re
        pattern = r'^\s*def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\('
        matches = re.findall(pattern, content, re.MULTILINE)
        return list(set(matches))
    
    def _extract_python_classes(self, content: str) -> List[str]:
        """Extract Python class names using regex"""
        import re
        pattern = r'^\s*class\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        matches = re.findall(pattern, content, re.MULTILINE)
        return list(set(matches))
    
    def _extract_python_imports(self, content: str) -> List[str]:
        """Extract Python imports using regex"""
        import re
        patterns = [
            r'^\s*import\s+([a-zA-Z_][a-zA-Z0-9_.,\s]*)',
            r'^\s*from\s+([a-zA-Z_][a-zA-Z0-9_.,]*)\s+import'
        ]
        imports = []
        for pattern in patterns:
            matches = re.findall(pattern, content, re.MULTILINE)
            imports.extend(matches)
        return list(set([imp.strip().split('.')[0] for imp in imports]))
    
    def _extract_js_functions(self, content: str) -> List[str]:
        """Extract JavaScript function names using regex"""
        import re
        patterns = [
            r'function\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*\(',
            r'const\s+([a-zA-Z_$][a-zA-Z0-9_$]*)\s*=\s*\(',
            r'([a-zA-Z_$][a-zA-Z0-9_$]*)\s*:\s*function\s*\('
        ]
        functions = []
        for pattern in patterns:
            matches = re.findall(pattern, content)
            functions.extend(matches)
        return list(set(functions))
    
    def _extract_js_classes(self, content: str) -> List[str]:
        """Extract JavaScript class names using regex"""
        import re
        pattern = r'class\s+([a-zA-Z_$][a-zA-Z0-9_$]*)'
        matches = re.findall(pattern, content)
        return list(set(matches))
    
    def _extract_js_imports(self, content: str) -> List[str]:
        """Extract JavaScript imports using regex"""
        import re
        patterns = [
            r'import.*from\s+[\'"]([^\'"]*)[\'"]',
            r'require\s*\(\s*[\'"]([^\'"]*)[\'"]'
        ]
        imports = []
        for pattern in patterns:
            matches = re.findall(pattern, content)
            imports.extend(matches)
        return list(set([imp.split('/')[0] for imp in imports if not imp.startswith('.')]))
    
    def _extract_java_methods(self, content: str) -> List[str]:
        """Extract Java method names using regex"""
        import re
        pattern = r'(public|private|protected)?\s*(static)?\s*\w+\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\('
        matches = re.findall(pattern, content)
        return list(set([match[2] for match in matches if match[2] not in ['class', 'interface']]))
    
    def _extract_java_classes(self, content: str) -> List[str]:
        """Extract Java class names using regex"""
        import re
        pattern = r'(public\s+)?(class|interface)\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        matches = re.findall(pattern, content)
        return list(set([match[2] for match in matches]))
    
    def _extract_java_imports(self, content: str) -> List[str]:
        """Extract Java imports using regex"""
        import re
        pattern = r'import\s+([a-zA-Z_][a-zA-Z0-9_.*]*);'
        matches = re.findall(pattern, content)
        return list(set([imp.split('.')[0] for imp in matches if not imp.startswith('java.lang')]))

    def _validate_analysis_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and clean analysis data to ensure correct types"""
        
        def ensure_list_of_strings(value, default=None):
            """Ensure value is a list of strings"""
            if default is None:
                default = []
            
            if not isinstance(value, list):
                return default
            
            result = []
            for item in value:
                if isinstance(item, str):
                    result.append(item)
                elif isinstance(item, dict) and 'name' in item:
                    result.append(str(item['name']))
                elif item is not None:
                    result.append(str(item))
            return result
        
        def ensure_string(value, default=""):
            """Ensure value is a string"""
            if isinstance(value, str):
                return value
            elif value is None:
                return default
            else:
                return str(value)
        
        # Clean the data
        cleaned_data = {
            "functions": [],
            "classes": [],
            "imports": ensure_list_of_strings(data.get('imports', [])),
            "external_dependencies": ensure_list_of_strings(data.get('external_dependencies', [])),
            "database_connections": ensure_list_of_strings(data.get('database_connections', [])),
            "api_endpoints": ensure_list_of_strings(data.get('api_endpoints', [])),
            "business_domain": ensure_string(data.get('business_domain', '')),
            "description": ensure_string(data.get('description', '')),
            "key_responsibilities": ensure_list_of_strings(data.get('key_responsibilities', [])),
            "interconnections": ensure_list_of_strings(data.get('interconnections', []))
        }
        
        # Clean functions
        if isinstance(data.get('functions'), list):
            for func in data['functions']:
                if isinstance(func, dict):
                    cleaned_func = {
                        "name": ensure_string(func.get('name', '')),
                        "parameters": ensure_list_of_strings(func.get('parameters', [])),
                        "return_type": ensure_string(func.get('return_type', '')),
                        "description": ensure_string(func.get('description', '')),
                        "calls_functions": ensure_list_of_strings(func.get('calls_functions', [])),
                        "complexity_level": ensure_string(func.get('complexity_level', 'medium')),
                        "business_logic": ensure_string(func.get('business_logic', ''))
                    }
                    if cleaned_func["name"]:  # Only add if has name
                        cleaned_data["functions"].append(cleaned_func)
        
        # Clean classes
        if isinstance(data.get('classes'), list):
            for cls in data['classes']:
                if isinstance(cls, dict):
                    cleaned_cls = {
                        "name": ensure_string(cls.get('name', '')),
                        "inheritance": ensure_list_of_strings(cls.get('inheritance', [])),
                        "methods": ensure_list_of_strings(cls.get('methods', [])),
                        "attributes": ensure_list_of_strings(cls.get('attributes', [])),
                        "description": ensure_string(cls.get('description', '')),
                        "design_pattern": ensure_string(cls.get('design_pattern', '')),
                        "business_purpose": ensure_string(cls.get('business_purpose', ''))
                    }
                    if cleaned_cls["name"]:  # Only add if has name
                        cleaned_data["classes"].append(cleaned_cls)
        
        return cleaned_data

    def _create_analysis_prompt(self) -> PromptTemplate:
        """Create the analysis prompt template"""
        template = """
        You are an expert code analyzer. Analyze the following code file and extract detailed information.
        
        IMPORTANT: You MUST respond with valid JSON only. No explanations, no markdown, just JSON.
        
        Code File Path: {file_path}
        Code Language: {language}
        Code Content:
        {code_content}
        
        Respond with this exact JSON structure (ensure all quotes are properly escaped):
        
        {{
            "functions": [
                {{
                    "name": "function_name",
                    "parameters": ["param1", "param2"],
                    "return_type": "return_type",
                    "description": "brief description",
                    "calls_functions": ["function1", "function2"],
                    "complexity_level": "low",
                    "business_logic": "brief business logic description"
                }}
            ],
            "classes": [
                {{
                    "name": "class_name",
                    "inheritance": ["parent_class"],
                    "methods": ["method1", "method2"],
                    "attributes": ["attr1", "attr2"],
                    "description": "brief class description",
                    "design_pattern": "pattern_name",
                    "business_purpose": "brief business purpose"
                }}
            ],
            "imports": ["import1", "import2"],
            "external_dependencies": ["dependency1", "dependency2"],
            "database_connections": ["connection_info"],
            "api_endpoints": ["endpoint1", "endpoint2"],
            "business_domain": "domain_name",
            "description": "overall file purpose",
            "key_responsibilities": ["responsibility1", "responsibility2"],
            "interconnections": ["connection_info"]
        }}
        
        Rules:
        1. Return ONLY valid JSON
        2. Use empty arrays [] for missing items
        3. Use empty strings "" for missing values
        4. Keep descriptions brief (under 50 words)
        5. Ensure all strings are properly quoted
        6. No trailing commas
        """
        
        return PromptTemplate(
            input_variables=["file_path", "language", "code_content"],
            template=template
        )

    async def analyze_file(self, file_path: str, max_retries: int = 2) -> Optional[ModuleInfo]:
        """Analyze a single file with retry logic"""
        for attempt in range(max_retries + 1):
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                
                if not content.strip():
                    return None
                    
                file_ext = Path(file_path).suffix.lower()
                language = self.supported_extensions.get(file_ext, 'unknown')
                
                if language == 'unknown':
                    return None
                
                # Skip very large files to avoid LLM issues
                if len(content) > 50000:  # 50KB limit
                    logger.warning(f"File too large, using fallback analysis: {file_path}")
                    analysis_data = self._create_fallback_response(file_path)
                else:
                    logger.info(f"Analyzing file (attempt {attempt + 1}): {file_path}")
                    
                    # Create prompt and analyze
                    prompt_template = self._create_analysis_prompt()
                    
                    # Truncate content for LLM processing
                    truncated_content = content[:8000] if len(content) > 8000 else content
                    
                    prompt = prompt_template.format(
                        file_path=file_path,
                        language=language,
                        code_content=truncated_content
                    )
                    
                    # Get analysis from LLM with timeout
                    try:
                        response = await asyncio.wait_for(
                            asyncio.to_thread(self.llm.invoke, prompt),
                            timeout=60.0  # 60 second timeout
                        )
                    except asyncio.TimeoutError:
                        logger.warning(f"LLM timeout for {file_path}, using fallback")
                        analysis_data = self._create_fallback_response(file_path)
                    else:
                        # Parse JSON response with robust error handling
                        analysis_data = self._parse_llm_response(response, file_path)
                        if analysis_data is None:
                            if attempt < max_retries:
                                logger.info(f"Retrying analysis for {file_path}")
                                await asyncio.sleep(1)  # Brief delay before retry
                                continue
                            else:
                                logger.warning(f"Using fallback for {file_path} after {max_retries} retries")
                                analysis_data = self._create_fallback_response(file_path)
                
                # Validate and clean analysis data
                analysis_data = self._validate_analysis_data(analysis_data)
                
                # Convert to structured objects
                functions = [
                    FunctionInfo(
                        name=f.get('name', ''),
                        parameters=f.get('parameters', []),
                        return_type=f.get('return_type', ''),
                        description=f.get('description', ''),
                        calls_functions=f.get('calls_functions', []),
                        called_by=[],  # Will be populated later
                        complexity_level=f.get('complexity_level', 'medium'),
                        business_logic=f.get('business_logic', '')
                    )
                    for f in analysis_data.get('functions', [])
                ]
                
                classes = [
                    ClassInfo(
                        name=c.get('name', ''),
                        inheritance=c.get('inheritance', []),
                        methods=[],  # Simplified for now
                        attributes=c.get('attributes', []),
                        description=c.get('description', ''),
                        design_pattern=c.get('design_pattern', ''),
                        business_purpose=c.get('business_purpose', '')
                    )
                    for c in analysis_data.get('classes', [])
                ]
                
                module_info = ModuleInfo(
                    file_path=file_path,
                    file_name=os.path.basename(file_path),
                    file_hash=self._get_file_hash(content),
                    language=language,
                    size_lines=len(content.split('\n')),
                    functions=functions,
                    classes=classes,
                    imports=analysis_data.get('imports', []),
                    external_dependencies=analysis_data.get('external_dependencies', []),
                    database_connections=analysis_data.get('database_connections', []),
                    api_endpoints=analysis_data.get('api_endpoints', []),
                    business_domain=analysis_data.get('business_domain', ''),
                    description=analysis_data.get('description', ''),
                    key_responsibilities=analysis_data.get('key_responsibilities', []),
                    interconnections=analysis_data.get('interconnections', [])
                )
                
                return module_info
                
            except Exception as e:
                logger.error(f"Error analyzing file {file_path} (attempt {attempt + 1}): {str(e)}")
                if attempt < max_retries:
                    await asyncio.sleep(2)  # Wait before retry
                    continue
                else:
                    # Final fallback
                    try:
                        logger.info(f"Creating minimal fallback for {file_path}")
                        analysis_data = self._create_fallback_response(file_path)
                        
                        module_info = ModuleInfo(
                            file_path=file_path,
                            file_name=os.path.basename(file_path),
                            file_hash="",
                            language=self.supported_extensions.get(Path(file_path).suffix.lower(), 'unknown'),
                            size_lines=0,
                            functions=[],
                            classes=[],
                            imports=analysis_data.get('imports', []),
                            external_dependencies=analysis_data.get('external_dependencies', []),
                            database_connections=[],
                            api_endpoints=[],
                            business_domain="",
                            description=analysis_data.get('description', ''),
                            key_responsibilities=[],
                            interconnections=[]
                        )
                        return module_info
                    except Exception as final_error:
                        logger.error(f"Final fallback failed for {file_path}: {final_error}")
                        return None
        
        return None

    def _find_code_files(self, directory: str) -> List[str]:
        """Find all code files in directory"""
        code_files = []
        
        for root, dirs, files in os.walk(directory):
            # Skip ignored directories
            dirs[:] = [d for d in dirs if not self._should_ignore_file(os.path.join(root, d))]
            
            for file in files:
                file_path = os.path.join(root, file)
                
                if self._should_ignore_file(file_path):
                    continue
                    
                file_ext = Path(file).suffix.lower()
                if file_ext in self.supported_extensions:
                    code_files.append(file_path)
        
        return code_files

    async def analyze_codebase(self, codebase_path: str, app_name: str = None) -> ApplicationInfo:
        """Analyze entire codebase"""
        logger.info(f"Starting analysis of codebase: {codebase_path}")
        
        if not app_name:
            app_name = os.path.basename(os.path.abspath(codebase_path))
        
        # Find all code files
        code_files = self._find_code_files(codebase_path)
        logger.info(f"Found {len(code_files)} code files to analyze")
        
        # Analyze files in batches to avoid overwhelming the LLM
        modules = []
        batch_size = 5
        
        for i in range(0, len(code_files), batch_size):
            batch = code_files[i:i + batch_size]
            logger.info(f"Processing batch {i//batch_size + 1}/{(len(code_files) + batch_size - 1)//batch_size}")
            
            # Analyze batch concurrently
            tasks = [self.analyze_file(file_path) for file_path in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in batch_results:
                if isinstance(result, ModuleInfo):
                    modules.append(result)
                elif isinstance(result, Exception):
                    logger.error(f"Error in batch processing: {result}")
        
        # Create application info
        all_dependencies = set()
        for module in modules:
            # Handle both string and dict dependencies
            deps = module.external_dependencies
            if isinstance(deps, list):
                for dep in deps:
                    if isinstance(dep, str):
                        all_dependencies.add(dep)
                    elif isinstance(dep, dict) and 'name' in dep:
                        all_dependencies.add(dep['name'])
                    elif isinstance(dep, dict):
                        # Convert dict to string representation
                        all_dependencies.add(str(dep))
            elif isinstance(deps, str):
                all_dependencies.add(deps)
        
        app_info = ApplicationInfo(
            name=app_name,
            modules=modules,
            external_dependencies=list(all_dependencies),
            inter_app_dependencies=[],  # Will be analyzed separately
            architecture_pattern="",  # Could be inferred from analysis
            business_domain="",  # Could be inferred from modules
            description=f"Application with {len(modules)} modules"
        )
        
        # Build knowledge graph
        self._build_knowledge_graph(app_info)
        
        return app_info

    def _build_knowledge_graph(self, app_info: ApplicationInfo):
        """Build knowledge graph from application info"""
        logger.info("Building knowledge graph...")
        
        # Add application node
        self.knowledge_graph.add_node(
            app_info.name,
            type="application",
            description=app_info.description,
            business_domain=app_info.business_domain
        )
        
        # Add module nodes and relationships
        for module in app_info.modules:
            module_id = f"{app_info.name}::{module.file_name}"
            
            self.knowledge_graph.add_node(
                module_id,
                type="module",
                file_path=module.file_path,
                language=module.language,
                description=module.description,
                business_domain=module.business_domain,
                size_lines=module.size_lines
            )
            
            # Connect module to application
            self.knowledge_graph.add_edge(app_info.name, module_id, relationship="contains")
            
            # Add function nodes
            for func in module.functions:
                func_id = f"{module_id}::{func.name}"
                
                self.knowledge_graph.add_node(
                    func_id,
                    type="function",
                    description=func.description,
                    parameters=func.parameters,
                    return_type=func.return_type,
                    complexity=func.complexity_level,
                    business_logic=func.business_logic
                )
                
                # Connect function to module
                self.knowledge_graph.add_edge(module_id, func_id, relationship="contains")
                
                # Add function call relationships
                for called_func in func.calls_functions:
                    called_func_id = f"{module_id}::{called_func}"
                    if self.knowledge_graph.has_node(called_func_id):
                        self.knowledge_graph.add_edge(func_id, called_func_id, relationship="calls")
            
            # Add class nodes
            for cls in module.classes:
                cls_id = f"{module_id}::{cls.name}"
                
                self.knowledge_graph.add_node(
                    cls_id,
                    type="class",
                    description=cls.description,
                    inheritance=cls.inheritance,
                    business_purpose=cls.business_purpose,
                    design_pattern=cls.design_pattern
                )
                
                # Connect class to module
                self.knowledge_graph.add_edge(module_id, cls_id, relationship="contains")
            
            # Add dependency relationships
            for dep in module.external_dependencies:
                dep_id = f"dependency::{dep}"
                
                if not self.knowledge_graph.has_node(dep_id):
                    self.knowledge_graph.add_node(dep_id, type="dependency", name=dep)
                
                self.knowledge_graph.add_edge(module_id, dep_id, relationship="depends_on")

    def export_knowledge_graph(self, output_path: str = None) -> Dict[str, Any]:
        """Export knowledge graph to JSON format"""
        if not output_path:
            output_path = f"knowledge_graph_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        # Convert networkx graph to JSON-serializable format
        graph_data = {
            "metadata": {
                "generated_at": datetime.now().isoformat(),
                "total_nodes": self.knowledge_graph.number_of_nodes(),
                "total_edges": self.knowledge_graph.number_of_edges(),
                "node_types": {}
            },
            "nodes": [],
            "edges": []
        }
        
        # Count node types
        node_type_counts = {}
        for node_id, node_data in self.knowledge_graph.nodes(data=True):
            node_type = node_data.get('type', 'unknown')
            node_type_counts[node_type] = node_type_counts.get(node_type, 0) + 1
            
            graph_data["nodes"].append({
                "id": node_id,
                "type": node_type,
                "properties": node_data
            })
        
        graph_data["metadata"]["node_types"] = node_type_counts
        
        # Add edges
        for source, target, edge_data in self.knowledge_graph.edges(data=True):
            graph_data["edges"].append({
                "source": source,
                "target": target,
                "relationship": edge_data.get('relationship', 'connected'),
                "properties": edge_data
            })
        
        # Save to file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(graph_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Knowledge graph exported to: {output_path}")
        return graph_data

    def generate_analysis_report(self, app_info: ApplicationInfo) -> Dict[str, Any]:
        """Generate comprehensive analysis report"""
        report = {
            "application_overview": {
                "name": app_info.name,
                "total_modules": len(app_info.modules),
                "total_functions": sum(len(m.functions) for m in app_info.modules),
                "total_classes": sum(len(m.classes) for m in app_info.modules),
                "languages_used": list(set(m.language for m in app_info.modules)),
                "external_dependencies": app_info.external_dependencies,
                "total_lines_of_code": sum(m.size_lines for m in app_info.modules)
            },
            "module_details": [asdict(module) for module in app_info.modules],
            "dependency_analysis": {
                "external_dependencies": app_info.external_dependencies,
                "dependency_count": len(app_info.external_dependencies)
            },
            "business_domains": list(set(m.business_domain for m in app_info.modules if m.business_domain)),
            "complexity_analysis": {
                "high_complexity_functions": [
                    f"{m.file_name}::{f.name}" 
                    for m in app_info.modules 
                    for f in m.functions 
                    if f.complexity_level == 'high'
                ]
            }
        }
        
        return report


async def main():
    """Main execution function"""
    # Initialize analyzer
    analyzer = CodebaseAnalyzer()
    
    # Analyze codebase (replace with your path)
    codebase_path = "D:\knowledge_graph\hotelhub"  # Update this path
    
    try:
        # Analyze the codebase
        app_info = await analyzer.analyze_codebase(codebase_path, "MyApplication")
        
        # Generate report
        report = analyzer.generate_analysis_report(app_info)
        
        # Export knowledge graph
        graph_data = analyzer.export_knowledge_graph()
        
        # Save analysis report
        report_path = f"analysis_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"\n=== Analysis Complete ===")
        print(f"Application: {app_info.name}")
        print(f"Modules analyzed: {len(app_info.modules)}")
        print(f"Total functions: {sum(len(m.functions) for m in app_info.modules)}")
        print(f"Total classes: {sum(len(m.classes) for m in app_info.modules)}")
        print(f"Knowledge graph nodes: {analyzer.knowledge_graph.number_of_nodes()}")
        print(f"Knowledge graph edges: {analyzer.knowledge_graph.number_of_edges()}")
        print(f"\nFiles generated:")
        print(f"- Analysis report: {report_path}")
        print(f"- Knowledge graph: knowledge_graph_*.json")
        
    except Exception as e:
        logger.error(f"Analysis failed: {str(e)}")
        raise


if __name__ == "__main__":
    # Update the codebase path before running
    asyncio.run(main())