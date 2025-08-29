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

    def _create_analysis_prompt(self) -> PromptTemplate:
        """Create the analysis prompt template"""
        template = """
        You are an expert code analyzer. Analyze the following code file and extract detailed information in JSON format.
        
        Code File Path: {file_path}
        Code Language: {language}
        Code Content:
        {code_content}
        
        Please provide a comprehensive analysis in the following JSON structure:
        
        {{
            "functions": [
                {{
                    "name": "function_name",
                    "parameters": ["param1", "param2"],
                    "return_type": "return_type",
                    "description": "detailed description of what this function does",
                    "calls_functions": ["function1", "function2"],
                    "complexity_level": "low/medium/high",
                    "business_logic": "description of business logic implemented"
                }}
            ],
            "classes": [
                {{
                    "name": "class_name",
                    "inheritance": ["parent_class"],
                    "methods": ["method1", "method2"],
                    "attributes": ["attr1", "attr2"],
                    "description": "detailed description of class purpose",
                    "design_pattern": "pattern used (if any)",
                    "business_purpose": "business purpose of this class"
                }}
            ],
            "imports": ["import1", "import2"],
            "external_dependencies": ["dependency1", "dependency2"],
            "database_connections": ["connection_info"],
            "api_endpoints": ["endpoint1", "endpoint2"],
            "business_domain": "domain this file belongs to",
            "description": "overall purpose of this file",
            "key_responsibilities": ["responsibility1", "responsibility2"],
            "interconnections": ["how this file connects to other parts"]
        }}
        
        Focus on:
        1. Function and class relationships
        2. External dependencies and imports
        3. Database interactions
        4. API endpoints
        5. Business logic and domain
        6. Inter-module connections
        
        Provide only valid JSON response.
        """
        
        return PromptTemplate(
            input_variables=["file_path", "language", "code_content"],
            template=template
        )

    async def analyze_file(self, file_path: str) -> Optional[ModuleInfo]:
        """Analyze a single file"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            if not content.strip():
                return None
                
            file_ext = Path(file_path).suffix.lower()
            language = self.supported_extensions.get(file_ext, 'unknown')
            
            if language == 'unknown':
                return None
            
            logger.info(f"Analyzing file: {file_path}")
            
            # Create prompt and analyze
            prompt_template = self._create_analysis_prompt()
            prompt = prompt_template.format(
                file_path=file_path,
                language=language,
                code_content=content[:10000]  # Limit content size for LLM
            )
            
            # Get analysis from LLM
            response = await asyncio.to_thread(self.llm.invoke, prompt)
            
            # Parse JSON response
            try:
                analysis_data = json.loads(response)
            except json.JSONDecodeError:
                # Try to extract JSON from response
                start_idx = response.find('{')
                end_idx = response.rfind('}') + 1
                if start_idx >= 0 and end_idx > start_idx:
                    analysis_data = json.loads(response[start_idx:end_idx])
                else:
                    logger.warning(f"Could not parse JSON response for {file_path}")
                    return None
            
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
            logger.error(f"Error analyzing file {file_path}: {str(e)}")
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
            all_dependencies.update(module.external_dependencies)
        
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
