"""
Multi-Application Codebase Analyzer with Cross-Application Dependencies
Includes graph querying and visualization capabilities
"""

import os
import json
from typing import Dict, List, Any, Optional, Set
from pathlib import Path
import networkx as nx
from collections import defaultdict
import re

# Import the main analyzer from the previous file
from codebase_analyzer import (
    CodebaseAnalyzer, ModuleInfo, ClassInfo, 
    FunctionInfo, ApplicationInfo
)


class MultiApplicationAnalyzer:
    """Analyzer for multiple interconnected applications"""
    
    def __init__(self, model_name: str = "llama3.2:latest",
                 base_url: str = "http://localhost:11434"):
        self.analyzer = CodebaseAnalyzer(model_name=model_name, base_url=base_url)
        self.applications: Dict[str, ApplicationInfo] = {}
        self.global_graph = nx.DiGraph()
        self.inter_app_dependencies = defaultdict(list)
        
    def analyze_application(self, app_name: str, app_path: str) -> ApplicationInfo:
        """Analyze a single application"""
        print(f"\n🎯 Analyzing application: {app_name}")
        print("=" * 60)
        
        # Analyze the codebase
        results = self.analyzer.analyze_codebase(
            app_path, 
            output_dir=f"./analysis_output/{app_name}"
        )
        
        # Create ApplicationInfo
        app_info = ApplicationInfo(
            name=app_name,
            root_path=app_path,
            modules=results.get("modules", {})
        )
        
        # Find entry points (main files, app.py, index.js, etc.)
        entry_patterns = ['main.', 'app.', 'index.', 'server.', '__main__']
        for module_name in app_info.modules.keys():
            if any(pattern in module_name.lower() for pattern in entry_patterns):
                app_info.entry_points.append(module_name)
        
        # Extract external services
        for module in app_info.modules.values():
            app_info.external_services.extend(module.external_dependencies)
        app_info.external_services = list(set(app_info.external_services))
        
        self.applications[app_name] = app_info
        return app_info
    
    def analyze_multiple_applications(self, applications: Dict[str, str]) -> Dict[str, Any]:
        """
        Analyze multiple applications and their interconnections
        
        Args:
            applications: Dict of {app_name: app_path}
        """
        print("🚀 Starting multi-application analysis")
        print("=" * 80)
        
        # Analyze each application
        for app_name, app_path in applications.items():
            self.analyze_application(app_name, app_path)
        
        # Find inter-application dependencies
        self.detect_inter_app_dependencies()
        
        # Build global knowledge graph
        self.build_global_graph()
        
        # Generate comprehensive report
        self.generate_enterprise_report()
        
        return {
            "applications": self.applications,
            "inter_dependencies": dict(self.inter_app_dependencies),
            "global_graph": self.global_graph
        }
    
    def detect_inter_app_dependencies(self):
        """Detect dependencies between applications"""
        print("\n🔍 Detecting inter-application dependencies...")
        
        for app1_name, app1 in self.applications.items():
            for app2_name, app2 in self.applications.items():
                if app1_name == app2_name:
                    continue
                
                dependencies = []
                
                # Check for shared external services
                shared_services = set(app1.external_services) & set(app2.external_services)
                if shared_services:
                    dependencies.append({
                        "type": "shared_services",
                        "services": list(shared_services),
                        "description": f"Both apps use: {', '.join(shared_services)}"
                    })
                
                # Check for API calls between apps
                for module in app1.modules.values():
                    for endpoint in module.api_endpoints:
                        # Check if app2 might call this endpoint
                        endpoint_path = endpoint.get('path', '')
                        for module2 in app2.modules.values():
                            for func in module2.functions:
                                if endpoint_path in ' '.join(func.external_apis):
                                    dependencies.append({
                                        "type": "api_call",
                                        "from": f"{app2_name}.{module2.name}.{func.name}",
                                        "to": f"{app1_name}.{endpoint_path}",
                                        "description": f"API call from {app2_name} to {app1_name}"
                                    })
                
                # Check for shared database tables
                app1_tables = self.extract_db_tables(app1)
                app2_tables = self.extract_db_tables(app2)
                shared_tables = app1_tables & app2_tables
                
                if shared_tables:
                    dependencies.append({
                        "type": "shared_database",
                        "tables": list(shared_tables),
                        "description": f"Shared DB tables: {', '.join(shared_tables)}"
                    })
                
                if dependencies:
                    self.inter_app_dependencies[f"{app1_name}->{app2_name}"] = dependencies
    
    def extract_db_tables(self, app: ApplicationInfo) -> Set[str]:
        """Extract database table names from an application"""
        tables = set()
        for module in app.modules.values():
            for interaction in module.database_interactions:
                found_tables = re.findall(
                    r'(?:from|into|update|join|table)\s+(\w+)', 
                    interaction.lower()
                )
                tables.update(found_tables)
        return tables
    
    def build_global_graph(self):
        """Build a global knowledge graph across all applications"""
        print("\n🌍 Building global knowledge graph...")
        
        G = nx.DiGraph()
        
        # Add application nodes
        for app_name, app in self.applications.items():
            G.add_node(f"app:{app_name}",
                      type='application',
                      root_path=app.root_path,
                      entry_points=app.entry_points,
                      external_services=app.external_services)
            
            # Add module nodes for each app
            for module_name, module in app.modules.items():
                module_id = f"module:{app_name}/{module_name}"
                G.add_node(module_id,
                          type='module',
                          app=app_name,
                          summary=module.summary,
                          business_context=module.business_context)
                
                # Link module to app
                G.add_edge(f"app:{app_name}", module_id,
                          relationship='contains')
                
                # Add class nodes
                for cls in module.classes:
                    class_id = f"class:{app_name}/{module_name}/{cls.name}"
                    G.add_node(class_id,
                              type='class',
                              app=app_name,
                              module=module_name,
                              description=cls.description)
                    
                    G.add_edge(module_id, class_id,
                              relationship='defines')
        
        # Add inter-application dependencies
        for dep_key, dependencies in self.inter_app_dependencies.items():
            apps = dep_key.split('->')
            if len(apps) == 2:
                for dep in dependencies:
                    G.add_edge(f"app:{apps[0]}", f"app:{apps[1]}",
                              relationship=dep['type'],
                              details=dep.get('description', ''))
        
        self.global_graph = G
        print(f"✅ Global graph created with {G.number_of_nodes()} nodes and {G.number_of_edges()} edges")
    
    def generate_enterprise_report(self, output_dir: str = "./analysis_output"):
        """Generate an enterprise-level report for all applications"""
        report_path = os.path.join(output_dir, "enterprise_analysis_report.md")
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("# Enterprise Codebase Analysis Report\n\n")
            f.write(f"Total Applications Analyzed: {len(self.applications)}\n\n")
            
            # Application Overview
            f.write("## Applications Overview\n\n")
            for app_name, app in self.applications.items():
                f.write(f"### 🚀 {app_name}\n")
                f.write(f"- **Path**: `{app.root_path}`\n")
                f.write(f"- **Modules**: {len(app.modules)}\n")
                f.write(f"- **Entry Points**: {', '.join(app.entry_points) or 'Not detected'}\n")
                f.write(f"- **External Services**: {', '.join(app.external_services[:5])}")
                if len(app.external_services) > 5:
                    f.write(f" ... and {len(app.external_services) - 5} more")
                f.write("\n\n")
            
            # Inter-Application Dependencies
            f.write("## Inter-Application Dependencies\n\n")
            if self.inter_app_dependencies:
                for dep_key, dependencies in self.inter_app_dependencies.items():
                    f.write(f"### {dep_key}\n")
                    for dep in dependencies:
                        f.write(f"- **{dep['type']}**: {dep['description']}\n")
                    f.write("\n")
            else:
                f.write("No inter-application dependencies detected.\n\n")
            
            # Shared Resources
            f.write("## Shared Resources\n\n")
            
            # Shared databases
            all_db_tables = defaultdict(list)
            for app_name, app in self.applications.items():
                tables = self.extract_db_tables(app)
                for table in tables:
                    all_db_tables[table].append(app_name)
            
            shared_tables = {k: v for k, v in all_db_tables.items() if len(v) > 1}
            if shared_tables:
                f.write("### Shared Database Tables\n\n")
                f.write("| Table | Used By Applications |\n")
                f.write("|-------|--------------------|\n")
                for table, apps in shared_tables.items():
                    f.write(f"| {table} | {', '.join(apps)} |\n")
                f.write("\n")
            
            # Shared external services
            all_services = defaultdict(list)
            for app_name, app in self.applications.items():
                for service in app.external_services:
                    all_services[service].append(app_name)
            
            shared_services = {k: v for k, v in all_services.items() if len(v) > 1}
            if shared_services:
                f.write("### Shared External Services\n\n")
                f.write("| Service | Used By Applications |\n")
                f.write("|---------|--------------------|\n")
                for service, apps in shared_services.items():
                    f.write(f"| {service} | {', '.join(apps)} |\n")
                f.write("\n")
        
        print(f"📊 Generated enterprise report: {report_path}")
        
        # Save the global graph
        self.save_global_graph(output_dir)
    
    def save_global_graph(self, output_dir: str):
        """Save the global graph in multiple formats"""
        # JSON format
        json_path = os.path.join(output_dir, "global_knowledge_graph.json")
        graph_data = {
            "applications": {},
            "global_dependencies": dict(self.inter_app_dependencies),
            "graph": {
                "nodes": [
                    {"id": node, **data} 
                    for node, data in self.global_graph.nodes(data=True)
                ],
                "edges": [
                    {"source": src, "target": dst, **data}
                    for src, dst, data in self.global_graph.edges(data=True)
                ]
            }
        }
        
        for app_name, app in self.applications.items():
            graph_data["applications"][app_name] = {
                "root_path": app.root_path,
                "module_count": len(app.modules),
                "entry_points": app.entry_points,
                "external_services": app.external_services
            }
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(graph_data, f, indent=2)
        
        print(f"💾 Saved global knowledge graph: {json_path}")


class GraphQueryEngine:
    """Query engine for the knowledge graph"""
    
    def __init__(self, graph: nx.DiGraph):
        self.graph = graph
    
    def find_module_dependencies(self, module_name: str) -> Dict[str, List[str]]:
        """Find all dependencies of a module"""
        dependencies = {
            "depends_on": [],
            "depended_by": [],
            "calls": [],
            "called_by": []
        }
        
        module_nodes = [n for n in self.graph.nodes() 
                       if n.startswith(f"module:") and module_name in n]
        
        for node in module_nodes:
            # Find what this module depends on
            for successor in self.graph.successors(node):
                edge_data = self.graph.get_edge_data(node, successor)
                if edge_data.get('relationship') == 'depends_on':
                    dependencies["depends_on"].append(successor)
            
            # Find what depends on this module
            for predecessor in self.graph.predecessors(node):
                edge_data = self.graph.get_edge_data(predecessor, node)
                if edge_data.get('relationship') == 'depends_on':
                    dependencies["depended_by"].append(predecessor)
        
        return dependencies
    
    def find_class_usage(self, class_name: str) -> Dict[str, Any]:
        """Find all usages of a class across the codebase"""
        usage = {
            "defined_in": None,
            "inherited_by": [],
            "instantiated_in": [],
            "methods_called_from": []
        }
        
        class_nodes = [n for n in self.graph.nodes() 
                      if n.startswith(f"class:") and class_name in n]
        
        for node in class_nodes:
            node_data = self.graph.nodes[node]
            usage["defined_in"] = node_data.get('module', 'Unknown')
            
            # Find inheritance
            for other_node in self.graph.nodes():
                if other_node.startswith("class:"):
                    other_data = self.graph.nodes[other_node]
                    if class_name in other_data.get('inherits_from', []):
                        usage["inherited_by"].append(other_node)
        
        return usage
    
    def find_database_operations(self, table_name: str) -> List[Dict[str, str]]:
        """Find all database operations on a specific table"""
        operations = []
        
        db_node = f"db_table:{table_name}"
        if db_node in self.graph:
            for predecessor in self.graph.predecessors(db_node):
                if predecessor.startswith("module:"):
                    module_data = self.graph.nodes[predecessor]
                    for interaction in module_data.get('database_interactions', []):
                        if table_name in interaction.lower():
                            operations.append({
                                "module": predecessor.split(":")[-1],
                                "operation": interaction
                            })
        
        return operations
    
    def find_api_endpoints(self) -> Dict[str, List[Dict[str, str]]]:
        """Find all API endpoints in the codebase"""
        endpoints = defaultdict(list)
        
        for node, data in self.graph.nodes(data=True):
            if node.startswith("module:"):
                module_name = node.split(":")[-1]
                # This would need to be enhanced based on actual data structure
                # For now, returning a placeholder
                pass
        
        return dict(endpoints)
    
    def find_circular_dependencies(self) -> List[List[str]]:
        """Find circular dependencies in the codebase"""
        try:
            cycles = list(nx.simple_cycles(self.graph))
            # Filter only module-level cycles
            module_cycles = []
            for cycle in cycles:
                if all(node.startswith("module:") for node in cycle):
                    module_cycles.append(cycle)
            return module_cycles
        except:
            return []
    
    def get_module_complexity(self, module_name: str) -> Dict[str, Any]:
        """Calculate complexity metrics for a module"""
        complexity = {
            "cyclomatic_complexity": 0,
            "coupling": 0,
            "cohesion": 0,
            "total_functions": 0,
            "total_classes": 0,
            "external_dependencies": 0
        }
        
        module_nodes = [n for n in self.graph.nodes() 
                       if n.startswith(f"module:") and module_name in n]
        
        for node in module_nodes:
            # Count connections
            complexity["coupling"] = len(list(self.graph.successors(node)))
            
            # Count contained elements
            for successor in self.graph.successors(node):
                edge_data = self.graph.get_edge_data(node, successor)
                if edge_data.get('relationship') == 'contains_function':
                    complexity["total_functions"] += 1
                elif edge_data.get('relationship') == 'contains_class':
                    complexity["total_classes"] += 1
            
            node_data = self.graph.nodes[node]
            complexity["external_dependencies"] = len(
                node_data.get('external_dependencies', [])
            )
        
        return complexity


# ================== Main Execution ==================

def main():
    """
    Main function to run the codebase analysis
    """
    import argparse
    
    parser = argparse.ArgumentParser(description='Analyze codebases and generate knowledge graphs')
    parser.add_argument('--path', type=str, required=True,
                       help='Path to the codebase or parent directory of multiple apps')
    parser.add_argument('--multi-app', action='store_true',
                       help='Analyze multiple applications')
    parser.add_argument('--app-dirs', nargs='+',
                       help='List of application directories for multi-app analysis')
    parser.add_argument('--model', type=str, default='codellama',
                       help='Ollama model to use (default: codellama)')
    parser.add_argument('--output', type=str, default='./analysis_output',
                       help='Output directory for analysis results')
    
    args = parser.parse_args()
    
    if args.multi_app:
        # Multi-application analysis
        analyzer = MultiApplicationAnalyzer(model_name=args.model)
        
        if args.app_dirs:
            # Specific app directories provided
            applications = {}
            for app_dir in args.app_dirs:
                app_name = os.path.basename(app_dir)
                app_path = os.path.join(args.path, app_dir)
                applications[app_name] = app_path
        else:
            # Auto-detect applications (subdirectories of the main path)
            applications = {}
            base_path = Path(args.path)
            for subdir in base_path.iterdir():
                if subdir.is_dir() and not subdir.name.startswith('.'):
                    applications[subdir.name] = str(subdir)
        
        print(f"📦 Found {len(applications)} applications to analyze")
        results = analyzer.analyze_multiple_applications(applications)
        
        # Create query engine
        query_engine = GraphQueryEngine(analyzer.global_graph)
        
        # Example queries
        print("\n" + "=" * 80)
        print("📊 ANALYSIS COMPLETE!")
        print("=" * 80)
        print(f"\n✅ Analyzed {len(applications)} applications")
        print(f"📁 Results saved to: {args.output}")
        print("\n🔍 You can now query the knowledge graph using the GraphQueryEngine")
        
    else:
        # Single application analysis
        analyzer = CodebaseAnalyzer(model_name=args.model)
        results = analyzer.analyze_codebase(args.path, output_dir=args.output)
        
        # Create query engine
        query_engine = GraphQueryEngine(analyzer.knowledge_graph)
        
        print("\n" + "=" * 80)
        print("📊 ANALYSIS COMPLETE!")
        print("=" * 80)
        print(f"\n✅ Analyzed {len(results.get('modules', {}))} modules")
        print(f"📁 Results saved to: {args.output}")
        
        # Show some statistics
        stats = results.get('statistics', {})
        print("\n📈 Statistics:")
        for key, value in stats.items():
            print(f"  - {key}: {value}")
        
        # Check for circular dependencies
        cycles = query_engine.find_circular_dependencies()
        if cycles:
            print(f"\n⚠️ Warning: Found {len(cycles)} circular dependencies!")
            for cycle in cycles[:3]:  # Show first 3
                print(f"  - {' -> '.join(cycle)}")
        
    print("\n✨ Analysis complete! Check the output directory for detailed reports.")
    print("💡 Tip: Open 'knowledge_graph.json' to explore the full codebase structure")
    print("🎨 Use the visualization data in 'graph_visualization.json' with D3.js or similar tools")


if __name__ == "__main__":
    main()