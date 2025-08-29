"""
Codebase Analysis and Knowledge Graph Generation System
Using LangChain, Ollama, and LangGraph for comprehensive code understanding
"""

import os
import json
import hashlib
from pathlib import Path
from typing import Dict, List, Any, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
import re

from langchain_community.llms import Ollama
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
from langchain.callbacks import CallbackManager, StreamingStdOutCallbackHandler
from langchain.schema import Document
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field
import networkx as nx
from tqdm import tqdm


# ================== Data Models ==================

@dataclass
class FunctionInfo:
    """Represents a function with all its metadata"""
    name: str
    module: str
    description: str
    parameters: List[Dict[str, str]] = field(default_factory=list)
    return_type: str = ""
    calls: List[str] = field(default_factory=list)
    called_by: List[str] = field(default_factory=list)
    external_apis: List[str] = field(default_factory=list)
    business_logic: str = ""
    complexity: str = "low"  # low, medium, high
    line_numbers: Dict[str, int] = field(default_factory=dict)

@dataclass
class ClassInfo:
    """Represents a class with all its metadata"""
    name: str
    module: str
    description: str
    methods: List[FunctionInfo] = field(default_factory=list)
    attributes: List[Dict[str, str]] = field(default_factory=list)
    inherits_from: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    used_by_modules: List[str] = field(default_factory=list)
    instantiated_in: List[str] = field(default_factory=list)

@dataclass
class ModuleInfo:
    """Represents a module/file with comprehensive metadata"""
    name: str
    file_path: str
    summary: str
    classes: List[ClassInfo] = field(default_factory=list)
    functions: List[FunctionInfo] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)
    external_dependencies: List[str] = field(default_factory=list)
    database_interactions: List[str] = field(default_factory=list)
    api_endpoints: List[Dict[str, str]] = field(default_factory=list)
    module_dependencies: List[str] = field(default_factory=list)
    dependent_modules: List[str] = field(default_factory=list)
    constants: Dict[str, Any] = field(default_factory=dict)
    business_context: str = ""
    
@dataclass
class ApplicationInfo:
    """Represents an entire application"""
    name: str
    root_path: str
    modules: Dict[str, ModuleInfo] = field(default_factory=dict)
    entry_points: List[str] = field(default_factory=list)
    external_services: List[str] = field(default_factory=list)
    database_schemas: Dict[str, Any] = field(default_factory=dict)
    api_documentation: Dict[str, Any] = field(default_factory=dict)
    inter_app_dependencies: List[str] = field(default_factory=list)


# ================== Prompt Templates ==================

MODULE_ANALYSIS_PROMPT = PromptTemplate(
    input_variables=["code", "file_path"],
    template="""Analyze this code file and extract comprehensive information. Be thorough and precise.

File Path: {file_path}

Code:
```
{code}
```

Extract and return a JSON object with the following structure:
{{
    "summary": "Brief description of what this module does",
    "business_context": "Business purpose and domain context",
    "classes": [
        {{
            "name": "ClassName",
            "description": "What this class does",
            "inherits_from": ["BaseClass1", "BaseClass2"],
            "attributes": [
                {{"name": "attr_name", "type": "str", "description": "purpose"}}
            ],
            "methods": [
                {{
                    "name": "method_name",
                    "description": "What this method does",
                    "parameters": [
                        {{"name": "param", "type": "type", "description": "purpose"}}
                    ],
                    "return_type": "return type",
                    "calls": ["function1", "module.function2", "self.method3"],
                    "external_apis": ["API names if any"],
                    "business_logic": "Core business logic this implements",
                    "complexity": "low/medium/high"
                }}
            ]
        }}
    ],
    "functions": [
        {{
            "name": "function_name",
            "description": "What this function does",
            "parameters": [
                {{"name": "param", "type": "type", "description": "purpose"}}
            ],
            "return_type": "return type",
            "calls": ["other_function", "module.function"],
            "external_apis": ["API names if any"],
            "business_logic": "Core business logic"
        }}
    ],
    "imports": ["list of all imports"],
    "external_dependencies": ["third-party libraries"],
    "database_interactions": [
        "Detailed DB operations like 'INSERT into users table', 'SELECT from orders with JOIN on customers'"
    ],
    "api_endpoints": [
        {{
            "path": "/api/endpoint",
            "method": "GET/POST/etc",
            "description": "What this endpoint does",
            "handler": "function_name"
        }}
    ],
    "constants": {{
        "CONSTANT_NAME": "value and purpose"
    }},
    "module_dependencies": ["other modules this depends on"],
    "potential_issues": ["any code smells or potential problems"]
}}

Be extremely thorough. Identify ALL function calls, class usages, and cross-module dependencies.
"""
)

RELATIONSHIP_ANALYSIS_PROMPT = PromptTemplate(
    input_variables=["module1", "module2"],
    template="""Analyze the relationship between these two modules:

Module 1: {module1}
Module 2: {module2}

Identify:
1. Direct function calls between modules
2. Shared classes or data structures
3. Common external dependencies
4. Data flow between modules
5. Business process connections

Return a JSON with:
{{
    "relationships": [
        {{
            "type": "function_call/class_usage/data_flow/shared_dependency",
            "from": "module1.function",
            "to": "module2.function",
            "description": "How they're related",
            "data_passed": "what data is exchanged",
            "business_impact": "business significance"
        }}
    ],
    "coupling_level": "tight/moderate/loose",
    "refactoring_suggestions": ["if any"]
}}
"""
)


# ================== Core Analyzer ==================

class CodebaseAnalyzer:
    """Main analyzer class for processing entire codebases"""
    
    def __init__(self, 
                 model_name: str = "codellama",
                 base_url: str = "http://localhost:11434",
                 temperature: float = 0.1,
                 max_workers: int = 4):
        """
        Initialize the analyzer with Ollama LLM
        
        Args:
            model_name: Ollama model to use (codellama, llama2, mistral, etc.)
            base_url: Ollama API URL
            temperature: LLM temperature for consistency
            max_workers: Number of parallel workers
        """
        self.llm = Ollama(
            model=model_name,
            base_url=base_url,
            temperature=temperature,
            callback_manager=CallbackManager([StreamingStdOutCallbackHandler()])
        )
        
        self.module_chain = LLMChain(
            llm=self.llm,
            prompt=MODULE_ANALYSIS_PROMPT,
            verbose=True
        )
        
        self.relationship_chain = LLMChain(
            llm=self.llm,
            prompt=RELATIONSHIP_ANALYSIS_PROMPT,
            verbose=True
        )
        
        self.max_workers = max_workers
        self.knowledge_graph = nx.DiGraph()
        self.applications: Dict[str, ApplicationInfo] = {}
        
    def find_code_files(self, root_path: str, 
                       extensions: List[str] = None) -> List[Path]:
        """Find all code files in the directory"""
        if extensions is None:
            extensions = ['.py', '.js', '.ts', '.java', '.cpp', '.go', '.rs']
            
        code_files = []
        root = Path(root_path)
        
        # Common directories to skip
        skip_dirs = {'.git', 'node_modules', '__pycache__', 'venv', 
                    'env', '.env', 'dist', 'build', '.idea', '.vscode'}
        
        for file_path in root.rglob('*'):
            # Skip if in ignored directory
            if any(skip_dir in file_path.parts for skip_dir in skip_dirs):
                continue
                
            if file_path.is_file() and file_path.suffix in extensions:
                code_files.append(file_path)
                
        return code_files
    
    def analyze_module(self, file_path: Path) -> Optional[ModuleInfo]:
        """Analyze a single code module"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
                
            # Skip empty files
            if not code.strip():
                return None
                
            print(f"\n📄 Analyzing: {file_path}")
            
            # Get LLM analysis
            result = self.module_chain.run(code=code, file_path=str(file_path))
            
            # Parse JSON response
            try:
                analysis = json.loads(result)
            except json.JSONDecodeError:
                # Try to extract JSON from the response
                json_match = re.search(r'\{.*\}', result, re.DOTALL)
                if json_match:
                    analysis = json.loads(json_match.group())
                else:
                    print(f"❌ Failed to parse JSON for {file_path}")
                    return None
            
            # Create ModuleInfo object
            module_info = ModuleInfo(
                name=file_path.name,
                file_path=str(file_path),
                summary=analysis.get('summary', ''),
                business_context=analysis.get('business_context', ''),
                imports=analysis.get('imports', []),
                external_dependencies=analysis.get('external_dependencies', []),
                database_interactions=analysis.get('database_interactions', []),
                api_endpoints=analysis.get('api_endpoints', []),
                module_dependencies=analysis.get('module_dependencies', []),
                constants=analysis.get('constants', {})
            )
            
            # Process classes
            for class_data in analysis.get('classes', []):
                class_info = ClassInfo(
                    name=class_data['name'],
                    module=file_path.name,
                    description=class_data.get('description', ''),
                    inherits_from=class_data.get('inherits_from', []),
                    attributes=class_data.get('attributes', [])
                )
                
                # Process methods
                for method_data in class_data.get('methods', []):
                    method_info = FunctionInfo(
                        name=f"{class_data['name']}.{method_data['name']}",
                        module=file_path.name,
                        description=method_data.get('description', ''),
                        parameters=method_data.get('parameters', []),
                        return_type=method_data.get('return_type', ''),
                        calls=method_data.get('calls', []),
                        external_apis=method_data.get('external_apis', []),
                        business_logic=method_data.get('business_logic', ''),
                        complexity=method_data.get('complexity', 'low')
                    )
                    class_info.methods.append(method_info)
                
                module_info.classes.append(class_info)
            
            # Process standalone functions
            for func_data in analysis.get('functions', []):
                func_info = FunctionInfo(
                    name=func_data['name'],
                    module=file_path.name,
                    description=func_data.get('description', ''),
                    parameters=func_data.get('parameters', []),
                    return_type=func_data.get('return_type', ''),
                    calls=func_data.get('calls', []),
                    external_apis=func_data.get('external_apis', []),
                    business_logic=func_data.get('business_logic', '')
                )
                module_info.functions.append(func_info)
            
            return module_info
            
        except Exception as e:
            print(f"❌ Error analyzing {file_path}: {e}")
            return None
    
    def build_relationships(self, modules: Dict[str, ModuleInfo]):
        """Build cross-module relationships"""
        print("\n🔗 Building cross-module relationships...")
        
        # Create a map of all functions and classes
        function_map = {}  # function_name -> (module_name, function_info)
        class_map = {}     # class_name -> (module_name, class_info)
        
        for module_name, module in modules.items():
            for func in module.functions:
                function_map[func.name] = (module_name, func)
                
            for cls in module.classes:
                class_map[cls.name] = (module_name, cls)
                for method in cls.methods:
                    function_map[method.name] = (module_name, method)
        
        # Analyze relationships
        for module_name, module in modules.items():
            # Check function calls
            for func in module.functions:
                for call in func.calls:
                    if call in function_map:
                        target_module, target_func = function_map[call]
                        if target_module != module_name:
                            module.module_dependencies.append(target_module)
                            modules[target_module].dependent_modules.append(module_name)
                            target_func.called_by.append(f"{module_name}.{func.name}")
            
            # Check class usage
            for cls in module.classes:
                # Check inheritance
                for base_class in cls.inherits_from:
                    if base_class in class_map:
                        base_module, base_cls = class_map[base_class]
                        if base_module != module_name:
                            module.module_dependencies.append(base_module)
                            base_cls.used_by_modules.append(module_name)
                
                # Check method calls
                for method in cls.methods:
                    for call in method.calls:
                        if call in function_map:
                            target_module, target_func = function_map[call]
                            if target_module != module_name:
                                module.module_dependencies.append(target_module)
                                modules[target_module].dependent_modules.append(module_name)
                                target_func.called_by.append(f"{module_name}.{method.name}")
        
        # Remove duplicates
        for module in modules.values():
            module.module_dependencies = list(set(module.module_dependencies))
            module.dependent_modules = list(set(module.dependent_modules))
    
    def create_knowledge_graph(self, modules: Dict[str, ModuleInfo]) -> nx.DiGraph:
        """Create a NetworkX graph from the analyzed modules"""
        G = nx.DiGraph()
        
        # Add module nodes
        for module_name, module in modules.items():
            G.add_node(f"module:{module_name}", 
                      type='module',
                      summary=module.summary,
                      business_context=module.business_context,
                      file_path=module.file_path,
                      database_interactions=module.database_interactions,
                      external_dependencies=module.external_dependencies)
        
        # Add class nodes
        for module_name, module in modules.items():
            for cls in module.classes:
                class_id = f"class:{module_name}.{cls.name}"
                G.add_node(class_id,
                          type='class',
                          description=cls.description,
                          module=module_name,
                          inherits_from=cls.inherits_from)
                
                # Link class to module
                G.add_edge(f"module:{module_name}", class_id, 
                          relationship='contains_class')
                
                # Add method nodes
                for method in cls.methods:
                    method_id = f"method:{module_name}.{cls.name}.{method.name}"
                    G.add_node(method_id,
                              type='method',
                              description=method.description,
                              business_logic=method.business_logic,
                              complexity=method.complexity)
                    
                    # Link method to class
                    G.add_edge(class_id, method_id, 
                              relationship='has_method')
                    
                    # Add call relationships
                    for call in method.calls:
                        G.add_edge(method_id, f"call:{call}",
                                  relationship='calls')
        
        # Add function nodes
        for module_name, module in modules.items():
            for func in module.functions:
                func_id = f"function:{module_name}.{func.name}"
                G.add_node(func_id,
                          type='function',
                          description=func.description,
                          business_logic=func.business_logic,
                          module=module_name)
                
                # Link function to module
                G.add_edge(f"module:{module_name}", func_id,
                          relationship='contains_function')
                
                # Add call relationships
                for call in func.calls:
                    G.add_edge(func_id, f"call:{call}",
                              relationship='calls')
        
        # Add module dependencies
        for module_name, module in modules.items():
            for dep in module.module_dependencies:
                if dep in modules:
                    G.add_edge(f"module:{module_name}", f"module:{dep}",
                              relationship='depends_on')
        
        # Add database nodes
        db_tables = set()
        for module in modules.values():
            for interaction in module.database_interactions:
                # Extract table names (simple regex, adjust as needed)
                tables = re.findall(r'(?:from|into|update|table)\s+(\w+)', 
                                   interaction.lower())
                db_tables.update(tables)
        
        for table in db_tables:
            G.add_node(f"db_table:{table}", type='database_table')
            
            # Link modules that interact with this table
            for module_name, module in modules.items():
                for interaction in module.database_interactions:
                    if table in interaction.lower():
                        G.add_edge(f"module:{module_name}", 
                                  f"db_table:{table}",
                                  relationship='interacts_with_db')
        
        return G
    
    def export_to_json(self, modules: Dict[str, ModuleInfo], 
                       output_path: str = "knowledge_graph.json") -> str:
        """Export the analysis to a structured JSON format"""
        
        # Convert to serializable format
        export_data = {
            "metadata": {
                "analyzed_at": datetime.now().isoformat(),
                "total_modules": len(modules),
                "total_classes": sum(len(m.classes) for m in modules.values()),
                "total_functions": sum(len(m.functions) for m in modules.values()),
            },
            "modules": {},
            "relationships": [],
            "dependency_graph": {},
            "database_schema": {},
            "api_registry": {},
            "business_flows": []
        }
        
        # Process modules
        for module_name, module in modules.items():
            module_dict = {
                "name": module.name,
                "file_path": module.file_path,
                "summary": module.summary,
                "business_context": module.business_context,
                "classes": [],
                "functions": [],
                "imports": module.imports,
                "external_dependencies": module.external_dependencies,
                "database_interactions": module.database_interactions,
                "api_endpoints": module.api_endpoints,
                "module_dependencies": module.module_dependencies,
                "dependent_modules": module.dependent_modules,
                "constants": module.constants
            }
            
            # Add classes
            for cls in module.classes:
                class_dict = {
                    "name": cls.name,
                    "description": cls.description,
                    "inherits_from": cls.inherits_from,
                    "attributes": cls.attributes,
                    "methods": [],
                    "used_by_modules": cls.used_by_modules
                }
                
                for method in cls.methods:
                    method_dict = {
                        "name": method.name,
                        "description": method.description,
                        "parameters": method.parameters,
                        "return_type": method.return_type,
                        "calls": method.calls,
                        "called_by": method.called_by,
                        "external_apis": method.external_apis,
                        "business_logic": method.business_logic,
                        "complexity": method.complexity
                    }
                    class_dict["methods"].append(method_dict)
                
                module_dict["classes"].append(class_dict)
            
            # Add functions
            for func in module.functions:
                func_dict = {
                    "name": func.name,
                    "description": func.description,
                    "parameters": func.parameters,
                    "return_type": func.return_type,
                    "calls": func.calls,
                    "called_by": func.called_by,
                    "external_apis": func.external_apis,
                    "business_logic": func.business_logic
                }
                module_dict["functions"].append(func_dict)
            
            export_data["modules"][module_name] = module_dict
        
        # Build dependency graph
        for module_name, module in modules.items():
            if module.module_dependencies or module.dependent_modules:
                export_data["dependency_graph"][module_name] = {
                    "depends_on": module.module_dependencies,
                    "depended_by": module.dependent_modules
                }
        
        # Extract database schema
        db_operations = {}
        for module in modules.values():
            for interaction in module.database_interactions:
                tables = re.findall(r'(?:from|into|update|table)\s+(\w+)', 
                                   interaction.lower())
                for table in tables:
                    if table not in db_operations:
                        db_operations[table] = []
                    db_operations[table].append({
                        "module": module.name,
                        "operation": interaction
                    })
        export_data["database_schema"] = db_operations
        
        # Extract API registry
        for module in modules.values():
            for endpoint in module.api_endpoints:
                key = f"{endpoint.get('method', 'GET')} {endpoint.get('path', '/')}"
                export_data["api_registry"][key] = {
                    "module": module.name,
                    "handler": endpoint.get('handler', ''),
                    "description": endpoint.get('description', '')
                }
        
        # Save to file
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        return output_path
    
    def analyze_codebase(self, root_path: str, 
                        extensions: List[str] = None,
                        output_dir: str = "./analysis_output") -> Dict[str, Any]:
        """
        Main entry point to analyze an entire codebase
        
        Args:
            root_path: Root directory of the codebase
            extensions: File extensions to analyze
            output_dir: Directory to save analysis results
            
        Returns:
            Dictionary containing analysis results
        """
        print(f"🚀 Starting codebase analysis for: {root_path}")
        print("=" * 60)
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Find all code files
        code_files = self.find_code_files(root_path, extensions)
        print(f"📁 Found {len(code_files)} code files")
        
        if not code_files:
            print("❌ No code files found!")
            return {}
        
        # Analyze modules in parallel
        modules = {}
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_file = {
                executor.submit(self.analyze_module, file_path): file_path 
                for file_path in code_files
            }
            
            with tqdm(total=len(code_files), desc="Analyzing modules") as pbar:
                for future in as_completed(future_to_file):
                    file_path = future_to_file[future]
                    try:
                        module_info = future.result()
                        if module_info:
                            modules[module_info.name] = module_info
                    except Exception as e:
                        print(f"❌ Error processing {file_path}: {e}")
                    pbar.update(1)
        
        print(f"✅ Successfully analyzed {len(modules)} modules")
        
        # Build relationships
        self.build_relationships(modules)
        
        # Create knowledge graph
        print("\n🕸️ Creating knowledge graph...")
        graph = self.create_knowledge_graph(modules)
        self.knowledge_graph = graph
        
        # Export results
        json_path = os.path.join(output_dir, "knowledge_graph.json")
        self.export_to_json(modules, json_path)
        print(f"💾 Saved knowledge graph to: {json_path}")
        
        # Generate summary report
        self.generate_summary_report(modules, output_dir)
        
        # Save graph visualization data
        self.save_graph_visualization(graph, output_dir)
        
        return {
            "modules": modules,
            "graph": graph,
            "json_path": json_path,
            "statistics": self.get_statistics(modules)
        }
    
    def generate_summary_report(self, modules: Dict[str, ModuleInfo], 
                               output_dir: str):
        """Generate a human-readable summary report"""
        report_path = os.path.join(output_dir, "analysis_report.md")
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# Codebase Analysis Report\n\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            # Statistics
            f.write("## Statistics\n\n")
            stats = self.get_statistics(modules)
            for key, value in stats.items():
                f.write(f"- **{key}**: {value}\n")
            f.write("\n")
            
            # Module Overview
            f.write("## Modules Overview\n\n")
            for module_name, module in modules.items():
                f.write(f"### 📄 {module_name}\n")
                f.write(f"**Path**: `{module.file_path}`\n\n")
                f.write(f"**Summary**: {module.summary}\n\n")
                
                if module.business_context:
                    f.write(f"**Business Context**: {module.business_context}\n\n")
                
                if module.classes:
                    f.write("**Classes**:\n")
                    for cls in module.classes:
                        f.write(f"- `{cls.name}`: {cls.description}\n")
                        if cls.methods:
                            f.write(f"  - Methods: {', '.join([m.name.split('.')[-1] for m in cls.methods])}\n")
                    f.write("\n")
                
                if module.functions:
                    f.write("**Functions**:\n")
                    for func in module.functions:
                        f.write(f"- `{func.name}`: {func.description}\n")
                    f.write("\n")
                
                if module.external_dependencies:
                    f.write(f"**External Dependencies**: {', '.join(module.external_dependencies)}\n\n")
                
                if module.database_interactions:
                    f.write("**Database Interactions**:\n")
                    for interaction in module.database_interactions[:3]:  # Show first 3
                        f.write(f"- {interaction}\n")
                    if len(module.database_interactions) > 3:
                        f.write(f"- ... and {len(module.database_interactions) - 3} more\n")
                    f.write("\n")
                
                if module.module_dependencies:
                    f.write(f"**Dependencies**: {', '.join(module.module_dependencies)}\n\n")
                
                f.write("---\n\n")
            
            # Dependency Matrix
            f.write("## Module Dependency Matrix\n\n")
            f.write("| Module | Depends On | Depended By |\n")
            f.write("|--------|------------|-------------|\n")
            for module_name, module in modules.items():
                depends_on = ', '.join(module.module_dependencies) or '-'
                depended_by = ', '.join(module.dependent_modules) or '-'
                f.write(f"| {module_name} | {depends_on} | {depended_by} |\n")
            f.write("\n")
            
            # External Services
            f.write("## External Services & APIs\n\n")
            all_apis = set()
            for module in modules.values():
                for func in module.functions:
                    all_apis.update(func.external_apis)
                for cls in module.classes:
                    for method in cls.methods:
                        all_apis.update(method.external_apis)
            
            if all_apis:
                for api in sorted(all_apis):
                    f.write(f"- {api}\n")
            else:
                f.write("No external APIs detected.\n")
            
        print(f"📊 Generated report: {report_path}")
    
    def save_graph_visualization(self, graph: nx.DiGraph, output_dir: str):
        """Save graph data for visualization tools"""
        viz_data = {
            "nodes": [],
            "edges": []
        }
        
        for node, data in graph.nodes(data=True):
            viz_data["nodes"].append({
                "id": node,
                "label": node.split(":")[-1],
                "type": data.get("type", "unknown"),
                "data": data
            })
        
        for source, target, data in graph.edges(data=True):
            viz_data["edges"].append({
                "source": source,
                "target": target,
                "relationship": data.get("relationship", "related")
            })
        
        viz_path = os.path.join(output_dir, "graph_visualization.json")
        with open(viz_path, 'w', encoding='utf-8') as f:
            json.dump(viz_data, f, indent=2)
        
        print(f"📈 Saved visualization data: {viz_path}")
    
    def get_statistics(self, modules: Dict[str, ModuleInfo]) -> Dict[str, Any]:
        """Calculate statistics about the codebase"""
        total_functions = sum(len(m.functions) for m in modules.values())
        total_classes = sum(len(m.classes) for m in modules.values())
        total_methods = sum(
            sum(len(c.methods) for c in m.classes) 
            for m in modules.values()
        )
        
        all_external_deps = set()
        for module in modules.values():
            all_external_deps.update(module.external_dependencies)
        
        db_tables = set()
        for module in modules.values():
            for interaction in module.database_interactions:
                tables = re.findall(r'(?:from|into|update|table)\s+(\w+)', 
                                   interaction.lower())
                db_tables.update(tables)
        
        return {
            "Total Modules": len(modules),
            "Total Classes": total_classes,
            "Total Functions": total_functions,
            "Total Methods": total_methods,
            "External Dependencies": len(all_external_deps),
            "Database Tables": len(db_tables),
            "Graph Nodes": self.knowledge_graph.number_of_nodes() if self.knowledge_graph else 0,
            "Graph Edges": self.knowledge_graph.number_of_edges() if self.knowledge_graph else 0
        }