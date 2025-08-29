#!/usr/bin/env python3
"""
Focused Codebase Analysis System
Extracts key insights without information overload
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
import networkx as nx

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class FunctionInsight:
    """Key insights about a function"""
    name: str
    purpose: str  # What does it do
    key_operations: List[str]  # Main operations performed
    external_calls: List[str]  # API calls, database ops, etc.
    complexity: str  # simple/medium/complex
    business_impact: str  # Business value/purpose

@dataclass
class ClassInsight:
    """Key insights about a class"""
    name: str
    purpose: str  # What is this class for
    key_methods: List[str]  # Important methods
    data_handled: str  # What type of data it manages
    design_role: str  # Controller, Model, Service, etc.

@dataclass
class ModuleInsight:
    """Essential module information"""
    file_path: str
    file_name: str
    primary_purpose: str  # Main responsibility of this module
    key_functions: List[FunctionInsight]
    key_classes: List[ClassInsight]
    dependencies: List[str]  # External libraries/modules
    integrations: List[str]  # APIs, databases, services
    business_domain: str  # What business area it serves
    technical_notes: List[str]  # Important technical details

@dataclass
class RepositoryInsight:
    """Overall repository understanding"""
    name: str
    description: str
    architecture_type: str  # MVC, Microservices, etc.
    business_domains: List[str]  # Different business areas
    modules: List[ModuleInsight]
    key_dependencies: List[str]  # Critical external dependencies
    integration_points: List[str]  # External system connections
    technical_stack: List[str]  # Technologies used

class FocusedCodebaseAnalyzer:
    """Streamlined analyzer focused on key insights"""
    
    def __init__(self, ollama_model: str = "llama3.2:latest", base_url: str = "http://localhost:11434"):
        self.llm = Ollama(model=ollama_model, base_url=base_url)
        self.knowledge_graph = nx.DiGraph()
        
        self.supported_extensions = {
            '.py': 'python', '.js': 'javascript', '.ts': 'typescript',
            '.java': 'java', '.cpp': 'cpp', '.c': 'c', '.cs': 'csharp',
            '.php': 'php', '.rb': 'ruby', '.go': 'go', '.rs': 'rust'
        }
        
        self.ignore_patterns = [
            '*.pyc', '__pycache__', '.git', '.svn', 'node_modules',
            '.env', '*.log', '*.tmp', 'venv', '.venv', 'dist', 'build',
            '*.min.js', '*.min.css'
        ]

    def _should_ignore_file(self, file_path: str) -> bool:
        """Check if file should be ignored"""
        for pattern in self.ignore_patterns:
            if fnmatch.fnmatch(file_path, pattern) or fnmatch.fnmatch(os.path.basename(file_path), pattern):
                return True
        return False

    def _create_focused_analysis_prompt(self) -> PromptTemplate:
        """Create focused analysis prompt"""
        template = """
        Analyze this code file and provide ONLY key insights. Be concise and focus on essential information.

        File: {file_path}
        Language: {language}
        Code:
        {code_content}

        Respond with valid JSON in this EXACT format:

        {{
            "primary_purpose": "Brief description of what this file does",
            "functions": [
                {{
                    "name": "function_name",
                    "purpose": "What this function does",
                    "key_operations": ["operation1", "operation2"],
                    "external_calls": ["API endpoints", "database operations", "external services"],
                    "complexity": "simple|medium|complex",
                    "business_impact": "Business value or purpose"
                }}
            ],
            "classes": [
                {{
                    "name": "class_name",
                    "purpose": "What this class represents",
                    "key_methods": ["important_method1", "important_method2"],
                    "data_handled": "Type of data managed",
                    "design_role": "Model|Controller|Service|Utility|etc"
                }}
            ],
            "dependencies": ["external_library1", "external_library2"],
            "integrations": ["database_type", "API_services", "external_systems"],
            "business_domain": "Business area this serves",
            "technical_notes": ["Important technical detail1", "Important technical detail2"]
        }}

        Rules:
        - Be concise but informative
        - Focus on business value and technical significance
        - Only include important functions/classes, not trivial ones
        - Use empty arrays [] for missing items
        - Keep descriptions under 30 words
        - Identify actual integrations (databases, APIs, services)
        """
        
        return PromptTemplate(
            input_variables=["file_path", "language", "code_content"],
            template=template
        )

    def _parse_response_safely(self, response: str, file_path: str) -> Dict[str, Any]:
        """Safely parse LLM response with fallback"""
        try:
            # Try direct JSON parsing
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        try:
            # Extract JSON from response
            start = response.find('{')
            end = response.rfind('}') + 1
            if start >= 0 and end > start:
                json_str = response[start:end]
                # Clean common issues
                json_str = json_str.replace("'", '"').replace('\n', '\\n')
                return json.loads(json_str)
        except (json.JSONDecodeError, ValueError):
            pass
        
        # Fallback response
        logger.warning(f"Using fallback analysis for {file_path}")
        return self._create_minimal_analysis(file_path)

    def _create_minimal_analysis(self, file_path: str) -> Dict[str, Any]:
        """Create minimal analysis using basic pattern matching"""
        file_name = os.path.basename(file_path)
        file_ext = Path(file_path).suffix.lower()
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            # Basic pattern extraction
            functions = []
            classes = []
            dependencies = []
            
            if file_ext == '.py':
                functions = self._extract_python_functions(content)
                classes = self._extract_python_classes(content)
                dependencies = self._extract_python_imports(content)
            elif file_ext in ['.js', '.ts']:
                functions = self._extract_js_functions(content)
                classes = self._extract_js_classes(content)
            elif file_ext == '.java':
                functions = self._extract_java_methods(content)
                classes = self._extract_java_classes(content)
            
            return {
                "primary_purpose": f"Module: {file_name}",
                "functions": [{"name": f, "purpose": f"Function {f}", "key_operations": [], 
                             "external_calls": [], "complexity": "medium", "business_impact": ""} 
                            for f in functions[:5]],  # Limit to 5 most important
                "classes": [{"name": c, "purpose": f"Class {c}", "key_methods": [], 
                           "data_handled": "", "design_role": ""} for c in classes[:3]],
                "dependencies": dependencies[:10],  # Limit dependencies
                "integrations": [],
                "business_domain": "",
                "technical_notes": [f"File contains {len(functions)} functions and {len(classes)} classes"]
            }
        except Exception:
            return {
                "primary_purpose": f"Module: {file_name}",
                "functions": [], "classes": [], "dependencies": [],
                "integrations": [], "business_domain": "", "technical_notes": []
            }

    def _extract_python_functions(self, content: str) -> List[str]:
        """Extract Python function names"""
        import re
        pattern = r'^\s*def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\('
        matches = re.findall(pattern, content, re.MULTILINE)
        return [m for m in matches if not m.startswith('_')][:10]  # Skip private, limit to 10

    def _extract_python_classes(self, content: str) -> List[str]:
        """Extract Python class names"""
        import re
        pattern = r'^\s*class\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        matches = re.findall(pattern, content, re.MULTILINE)
        return matches[:5]  # Limit to 5

    def _extract_python_imports(self, content: str) -> List[str]:
        """Extract Python imports"""
        import re
        patterns = [
            r'^\s*import\s+([a-zA-Z_][a-zA-Z0-9_]*)',
            r'^\s*from\s+([a-zA-Z_][a-zA-Z0-9_]*)\s+import'
        ]
        imports = []
        for pattern in patterns:
            matches = re.findall(pattern, content, re.MULTILINE)
            imports.extend(matches)
        return list(set(imports))[:15]  # Unique, limit to 15

    def _extract_js_functions(self, content: str) -> List[str]:
        """Extract JavaScript function names"""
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
        return list(set(functions))[:10]

    def _extract_js_classes(self, content: str) -> List[str]:
        """Extract JavaScript class names"""
        import re
        pattern = r'class\s+([a-zA-Z_$][a-zA-Z0-9_$]*)'
        matches = re.findall(pattern, content)
        return list(set(matches))[:5]

    def _extract_java_methods(self, content: str) -> List[str]:
        """Extract Java method names"""
        import re
        pattern = r'(public|private|protected)?\s*(static)?\s*\w+\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\('
        matches = re.findall(pattern, content)
        return [match[2] for match in matches if match[2] not in ['class', 'interface']][:10]

    def _extract_java_classes(self, content: str) -> List[str]:
        """Extract Java class names"""
        import re
        pattern = r'(public\s+)?(class|interface)\s+([a-zA-Z_][a-zA-Z0-9_]*)'
        matches = re.findall(pattern, content)
        return [match[2] for match in matches][:5]

    async def analyze_file(self, file_path: str) -> Optional[ModuleInsight]:
        """Analyze single file with focused approach"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read().strip()
            
            if not content:
                return None
            
            file_ext = Path(file_path).suffix.lower()
            language = self.supported_extensions.get(file_ext, 'unknown')
            
            if language == 'unknown':
                return None
            
            logger.info(f"Analyzing: {file_path}")
            
            # Truncate very large files
            if len(content) > 15000:
                content = content[:15000] + "\n... [truncated for analysis]"
            
            prompt_template = self._create_focused_analysis_prompt()
            prompt = prompt_template.format(
                file_path=file_path,
                language=language,
                code_content=content
            )
            
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(self.llm.invoke, prompt),
                    timeout=45.0
                )
                analysis_data = self._parse_response_safely(response, file_path)
            except asyncio.TimeoutError:
                logger.warning(f"Timeout for {file_path}, using fallback")
                analysis_data = self._create_minimal_analysis(file_path)
            
            # Create structured objects
            functions = [
                FunctionInsight(
                    name=f.get('name', ''),
                    purpose=f.get('purpose', ''),
                    key_operations=f.get('key_operations', []),
                    external_calls=f.get('external_calls', []),
                    complexity=f.get('complexity', 'medium'),
                    business_impact=f.get('business_impact', '')
                )
                for f in analysis_data.get('functions', [])
            ]
            
            classes = [
                ClassInsight(
                    name=c.get('name', ''),
                    purpose=c.get('purpose', ''),
                    key_methods=c.get('key_methods', []),
                    data_handled=c.get('data_handled', ''),
                    design_role=c.get('design_role', '')
                )
                for c in analysis_data.get('classes', [])
            ]
            
            return ModuleInsight(
                file_path=file_path,
                file_name=os.path.basename(file_path),
                primary_purpose=analysis_data.get('primary_purpose', ''),
                key_functions=functions,
                key_classes=classes,
                dependencies=analysis_data.get('dependencies', []),
                integrations=analysis_data.get('integrations', []),
                business_domain=analysis_data.get('business_domain', ''),
                technical_notes=analysis_data.get('technical_notes', [])
            )
            
        except Exception as e:
            logger.error(f"Error analyzing {file_path}: {str(e)}")
            return None

    def _find_code_files(self, directory: str) -> List[str]:
        """Find relevant code files"""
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
                    # Skip very small files (likely not important)
                    try:
                        if os.path.getsize(file_path) > 100:  # At least 100 bytes
                            code_files.append(file_path)
                    except OSError:
                        continue
        
        return code_files

    async def analyze_repository(self, repo_path: str, repo_name: str = None) -> RepositoryInsight:
        """Analyze entire repository with focus on key insights"""
        if not repo_name:
            repo_name = os.path.basename(os.path.abspath(repo_path))
        
        logger.info(f"Starting focused analysis of: {repo_path}")
        
        code_files = self._find_code_files(repo_path)
        logger.info(f"Found {len(code_files)} files to analyze")
        
        # Analyze in batches
        modules = []
        batch_size = 3  # Smaller batches for better handling
        
        for i in range(0, len(code_files), batch_size):
            batch = code_files[i:i + batch_size]
            batch_num = i//batch_size + 1
            total_batches = (len(code_files) + batch_size - 1)//batch_size
            
            logger.info(f"Processing batch {batch_num}/{total_batches}")
            
            tasks = [self.analyze_file(file_path) for file_path in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in batch_results:
                if isinstance(result, ModuleInsight):
                    modules.append(result)
                elif isinstance(result, Exception):
                    logger.error(f"Batch processing error: {result}")
        
        # Aggregate insights - FIX THE ISSUE HERE
        all_dependencies = []  # Changed from set to list
        all_integrations = []  # Changed from set to list
        all_business_domains = []  # Changed from set to list
        tech_stack = set()  # Keep as set since these are strings
        
        for module in modules:
            # Safely extend lists
            if isinstance(module.dependencies, list):
                all_dependencies.extend(module.dependencies)
            
            if isinstance(module.integrations, list):
                all_integrations.extend(module.integrations)
            
            if module.business_domain and isinstance(module.business_domain, str):
                all_business_domains.append(module.business_domain)
            
            # Infer tech stack from file extensions and dependencies
            file_ext = Path(module.file_path).suffix.lower()
            if file_ext == '.py':
                tech_stack.add('Python')
            elif file_ext in ['.js', '.ts']:
                tech_stack.add('JavaScript/TypeScript')
            elif file_ext == '.java':
                tech_stack.add('Java')
            elif file_ext == '.php':
                tech_stack.add('PHP')
            elif file_ext in ['.cpp', '.c']:
                tech_stack.add('C/C++')
            elif file_ext == '.cs':
                tech_stack.add('C#')
            elif file_ext == '.rb':
                tech_stack.add('Ruby')
            elif file_ext == '.go':
                tech_stack.add('Go')
            elif file_ext == '.rs':
                tech_stack.add('Rust')
        
        # Remove duplicates and limit
        unique_dependencies = list(set(dep for dep in all_dependencies if isinstance(dep, str)))[:20]
        unique_integrations = list(set(integ for integ in all_integrations if isinstance(integ, str)))[:15]
        unique_business_domains = list(set(domain for domain in all_business_domains if domain.strip()))
        
        # Determine architecture type
        architecture_type = self._infer_architecture_type(modules)
        
        repo_insight = RepositoryInsight(
            name=repo_name,
            description=f"Repository with {len(modules)} analyzed modules",
            architecture_type=architecture_type,
            business_domains=unique_business_domains,
            modules=modules,
            key_dependencies=unique_dependencies,
            integration_points=unique_integrations,
            technical_stack=list(tech_stack)
        )
        
        # Build knowledge graph
        try:
            self._build_focused_knowledge_graph(repo_insight)
        except Exception as e:
            logger.warning(f"Knowledge graph building failed: {e}")
        
        return repo_insight

    def _infer_architecture_type(self, modules: List[ModuleInsight]) -> str:
        """Infer architecture pattern from modules"""
        file_names = [m.file_name.lower() for m in modules]
        
        if any('model' in name for name in file_names) and any('view' in name for name in file_names):
            return "MVC (Model-View-Controller)"
        elif any('controller' in name for name in file_names):
            return "MVC-based"
        elif any('service' in name for name in file_names):
            return "Service-oriented"
        elif len([m for m in modules if 'api' in m.file_name.lower() or 'rest' in m.file_name.lower()]) > 1:
            return "REST API"
        else:
            return "Modular"

    def _build_focused_knowledge_graph(self, repo_insight: RepositoryInsight):
        """Build focused knowledge graph"""
        logger.info("Building knowledge graph...")
        
        # Add repository node
        self.knowledge_graph.add_node(
            repo_insight.name,
            type="repository",
            description=repo_insight.description,
            architecture=repo_insight.architecture_type,
            business_domains=repo_insight.business_domains
        )
        
        # Add module nodes
        for module in repo_insight.modules:
            module_id = f"{repo_insight.name}::{module.file_name}"
            
            self.knowledge_graph.add_node(
                module_id,
                type="module",
                purpose=module.primary_purpose,
                business_domain=module.business_domain,
                dependencies=module.dependencies[:5],  # Top 5 deps
                integrations=module.integrations
            )
            
            self.knowledge_graph.add_edge(repo_insight.name, module_id, relationship="contains")
            
            # Add function nodes (only key functions)
            for func in module.key_functions[:3]:  # Top 3 functions per module
                if func.name and func.purpose:  # Only if meaningful
                    func_id = f"{module_id}::{func.name}"
                    
                    self.knowledge_graph.add_node(
                        func_id,
                        type="function",
                        purpose=func.purpose,
                        complexity=func.complexity,
                        business_impact=func.business_impact,
                        external_calls=func.external_calls
                    )
                    
                    self.knowledge_graph.add_edge(module_id, func_id, relationship="contains")
            
            # Add class nodes (only key classes)
            for cls in module.key_classes[:2]:  # Top 2 classes per module
                if cls.name and cls.purpose:
                    cls_id = f"{module_id}::{cls.name}"
                    
                    self.knowledge_graph.add_node(
                        cls_id,
                        type="class",
                        purpose=cls.purpose,
                        design_role=cls.design_role,
                        data_handled=cls.data_handled
                    )
                    
                    self.knowledge_graph.add_edge(module_id, cls_id, relationship="contains")

    def export_insights(self, repo_insight: RepositoryInsight, output_dir: str = ".") -> Dict[str, str]:
        """Export insights to files"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 1. Repository Overview
        overview = {
            "repository_name": repo_insight.name,
            "description": repo_insight.description,
            "architecture_type": repo_insight.architecture_type,
            "technical_stack": repo_insight.technical_stack,
            "business_domains": repo_insight.business_domains,
            "total_modules": len(repo_insight.modules),
            "key_dependencies": repo_insight.key_dependencies,
            "integration_points": repo_insight.integration_points,
            "analysis_timestamp": timestamp
        }
        
        overview_path = os.path.join(output_dir, f"repository_overview_{timestamp}.json")
        with open(overview_path, 'w', encoding='utf-8') as f:
            json.dump(overview, f, indent=2, ensure_ascii=False)
        
        # 2. Module Details
        modules_data = [asdict(module) for module in repo_insight.modules]
        modules_path = os.path.join(output_dir, f"module_details_{timestamp}.json")
        with open(modules_path, 'w', encoding='utf-8') as f:
            json.dump(modules_data, f, indent=2, ensure_ascii=False)
        
        # 3. Knowledge Graph
        graph_data = {
            "metadata": {
                "repository": repo_insight.name,
                "generated_at": datetime.now().isoformat(),
                "total_nodes": self.knowledge_graph.number_of_nodes(),
                "total_edges": self.knowledge_graph.number_of_edges()
            },
            "nodes": [
                {
                    "id": node_id,
                    "type": node_data.get('type', 'unknown'),
                    "properties": node_data
                }
                for node_id, node_data in self.knowledge_graph.nodes(data=True)
            ],
            "edges": [
                {
                    "source": source,
                    "target": target,
                    "relationship": edge_data.get('relationship', 'connected')
                }
                for source, target, edge_data in self.knowledge_graph.edges(data=True)
            ]
        }
        
        graph_path = os.path.join(output_dir, f"knowledge_graph_{timestamp}.json")
        with open(graph_path, 'w', encoding='utf-8') as f:
            json.dump(graph_data, f, indent=2, ensure_ascii=False)
        
        # 4. Executive Summary
        summary = self._generate_executive_summary(repo_insight)
        summary_path = os.path.join(output_dir, f"executive_summary_{timestamp}.json")
        with open(summary_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Analysis complete. Files generated:")
        logger.info(f"- Repository Overview: {overview_path}")
        logger.info(f"- Module Details: {modules_path}")
        logger.info(f"- Knowledge Graph: {graph_path}")
        logger.info(f"- Executive Summary: {summary_path}")
        
        return {
            "overview": overview_path,
            "modules": modules_path,
            "knowledge_graph": graph_path,
            "summary": summary_path
        }

    def _generate_executive_summary(self, repo_insight: RepositoryInsight) -> Dict[str, Any]:
        """Generate executive summary for stakeholders"""
        
        # Analyze complexity distribution
        complexity_count = {"simple": 0, "medium": 0, "complex": 0}
        high_business_impact_functions = []
        
        for module in repo_insight.modules:
            for func in module.key_functions:
                complexity_count[func.complexity] += 1
                if func.business_impact and len(func.business_impact) > 10:
                    high_business_impact_functions.append(f"{module.file_name}::{func.name}")
        
        # Identify integration complexity
        unique_integrations = set()
        for module in repo_insight.modules:
            unique_integrations.update(module.integrations)
        
        return {
            "repository_name": repo_insight.name,
            "architecture_assessment": repo_insight.architecture_type,
            "business_coverage": {
                "domains_identified": len(repo_insight.business_domains),
                "domain_list": repo_insight.business_domains
            },
            "technical_overview": {
                "primary_technologies": repo_insight.technical_stack,
                "external_dependencies_count": len(repo_insight.key_dependencies),
                "integration_points_count": len(unique_integrations)
            },
            "code_complexity": {
                "total_functions_analyzed": sum(complexity_count.values()),
                "simple_functions": complexity_count["simple"],
                "medium_functions": complexity_count["medium"],
                "complex_functions": complexity_count["complex"]
            },
            "business_value_functions": high_business_impact_functions[:10],
            "key_dependencies": repo_insight.key_dependencies[:10],
            "integration_points": list(unique_integrations)[:10],
            "recommendations": self._generate_recommendations(repo_insight)
        }

    def _generate_recommendations(self, repo_insight: RepositoryInsight) -> List[str]:
        """Generate recommendations based on analysis"""
        recommendations = []
        
        # Dependency analysis
        if len(repo_insight.key_dependencies) > 30:
            recommendations.append("Consider dependency consolidation - high number of external dependencies detected")
        
        # Business domain coverage
        if len(repo_insight.business_domains) < 2:
            recommendations.append("Consider clearer business domain separation for better maintainability")
        
        # Integration complexity
        integration_count = sum(len(m.integrations) for m in repo_insight.modules)
        if integration_count > 15:
            recommendations.append("High integration complexity - consider implementing integration patterns")
        
        # Code organization
        if len(repo_insight.modules) > 50:
            recommendations.append("Large codebase - consider modularization strategies")
        
        return recommendations


async def main():
    """Main execution function"""
    analyzer = FocusedCodebaseAnalyzer()
    
    # Replace with your codebase path
    codebase_path = input("Enter the path to your codebase: ").strip()
    
    if not os.path.exists(codebase_path):
        print(f"Error: Path {codebase_path} does not exist")
        return
    
    try:
        repo_name = input("Enter repository name (or press Enter for auto-detection): ").strip()
        if not repo_name:
            repo_name = os.path.basename(os.path.abspath(codebase_path))
        
        print(f"\nAnalyzing repository: {repo_name}")
        print("This may take a few minutes depending on codebase size...\n")
        
        # Analyze repository
        repo_insight = await analyzer.analyze_repository(codebase_path, repo_name)
        
        # Export results
        output_files = analyzer.export_insights(repo_insight)
        
        print(f"\n{'='*60}")
        print(f"ANALYSIS COMPLETE: {repo_insight.name}")
        print(f"{'='*60}")
        print(f"Architecture Type: {repo_insight.architecture_type}")
        print(f"Modules Analyzed: {len(repo_insight.modules)}")
        print(f"Business Domains: {', '.join(repo_insight.business_domains) if repo_insight.business_domains else 'Not clearly defined'}")
        print(f"Technical Stack: {', '.join(repo_insight.technical_stack)}")
        print(f"Key Dependencies: {len(repo_insight.key_dependencies)}")
        print(f"Integration Points: {len(repo_insight.integration_points)}")
        print(f"Knowledge Graph: {analyzer.knowledge_graph.number_of_nodes()} nodes, {analyzer.knowledge_graph.number_of_edges()} relationships")
        
        print(f"\nGenerated Files:")
        for file_type, file_path in output_files.items():
            print(f"- {file_type.title()}: {file_path}")
        
    except Exception as e:
        logger.error(f"Analysis failed: {str(e)}")
        print(f"Error: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())