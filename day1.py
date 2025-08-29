import os
import json
import requests
from pathlib import Path
from typing import Dict, List, Any
import re

class OllamaCodebaseAnalyzer:
    """
    Analyzes a complete codebase and generates a structured JSON knowledge graph
    using Ollama local LLM models without external API dependencies.
    """
    
    def __init__(self, model_name: str = "llama3.2:latest", ollama_url: str = "http://localhost:11434"):
        """Initialize the analyzer with Ollama model"""
        self.model_name = model_name
        self.ollama_url = ollama_url
        self.supported_extensions = {
            '.py', '.js', '.ts', '.java', '.cpp', '.c', '.cs', '.php', 
            '.rb', '.go', '.rs', '.kt', '.swift', '.scala', '.r', '.jsx', '.tsx'
        }
        
    def _call_ollama(self, prompt: str, max_tokens: int = 2000) -> str:
        """
        Make a request to Ollama API
        """
        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,
                        "top_p": 0.9,
                        "num_predict": max_tokens
                    }
                },
                timeout=120  # 2 minute timeout for complex analysis
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('response', '')
            else:
                print(f"Ollama API error: {response.status_code}")
                return ""
                
        except Exception as e:
            print(f"Error calling Ollama: {e}")
            return ""
        
    def collect_code_files(self, project_path: str) -> Dict[str, str]:
        """
        Recursively collect all code files from the project directory with proper error handling
        """
        code_files = {}
        project_root = Path(project_path)
        
        # Check if path exists and is accessible
        if not project_root.exists():
            print(f"❌ Path does not exist: {project_path}")
            return {}
        
        if not project_root.is_dir():
            print(f"❌ Path is not a directory: {project_path}")
            return {}
            
        # Test read permissions
        try:
            list(project_root.iterdir())
        except PermissionError:
            print(f"❌ Permission denied: Cannot access {project_path}")
            print("💡 Try running as administrator or check folder permissions")
            return {}
        except Exception as e:
            print(f"❌ Cannot access directory {project_path}: {e}")
            return {}
        
        # Skip common non-code directories
        skip_dirs = {
            'node_modules', '.git', '__pycache__', '.pytest_cache',
            'venv', 'env', '.env', 'dist', 'build', '.idea', '.vscode',
            'target', 'bin', 'obj', 'logs', 'tmp', 'temp', '.next'
        }
        
        print(f"📁 Scanning directory: {project_path}")
        file_count = 0
        
        try:
            for file_path in project_root.rglob('*'):
                try:
                    # Check if it's a file and has supported extension
                    if not file_path.is_file() or file_path.suffix not in self.supported_extensions:
                        continue
                    
                    # Skip files in excluded directories
                    if any(skip_dir in file_path.parts for skip_dir in skip_dirs):
                        continue
                    
                    # Check file permissions before trying to get size
                    try:
                        file_size = file_path.stat().st_size
                    except (PermissionError, OSError):
                        print(f"⚠️  Skipping file (permission denied): {file_path}")
                        continue
                    
                    # Skip very large files (>50KB)
                    if file_size > 50000:
                        print(f"⚠️  Skipping large file ({file_size/1024:.1f}KB): {file_path}")
                        continue
                    
                    # Try to read the file
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            relative_path = str(file_path.relative_to(project_root))
                            code_files[relative_path] = content
                            file_count += 1
                            
                            if file_count % 10 == 0:
                                print(f"📄 Found {file_count} files so far...")
                                
                    except (PermissionError, OSError) as e:
                        print(f"⚠️  Cannot read file {file_path}: {e}")
                        continue
                    except UnicodeDecodeError:
                        print(f"⚠️  Skipping binary file: {file_path}")
                        continue
                        
                except (PermissionError, OSError):
                    # Skip files we can't access
                    continue
                    
        except KeyboardInterrupt:
            print(f"\n⏹️  Scanning interrupted. Found {file_count} files so far.")
        except Exception as e:
            print(f"❌ Error during directory scanning: {e}")
            
        print(f"✅ Collected {len(code_files)} code files")
        return code_files
    
    def analyze_single_file_with_ollama(self, file_path: str, code_content: str) -> Dict[str, Any]:
        """
        Analyze a single code file using Ollama and extract structured information
        """
        
        # Truncate content if too long for the model
        if len(code_content) > 3500:
            code_content = code_content[:3500] + "\n... [truncated]"
        
        analysis_prompt = f"""You are an expert software analyst. Analyze this code file and extract technical information in JSON format.

File: {file_path}
Code:
```
{code_content}
```

Extract information in this EXACT JSON structure (return ONLY valid JSON, no other text):

{{
  "file_info": {{
    "name": "{file_path}",
    "language": "detected_language",
    "file_type": "module/script/config/test"
  }},
  "classes": [
    {{
      "class_name": "ClassName",
      "description": "What this class does in 2-3 sentences with technical context",
      "methods": [
        {{
          "name": "method_name",
          "description": "What this method does in 2 sentences",
          "parameters": ["param1", "param2"],
          "returns": "return_type_or_description",
          "calls_internal": ["other_methods_in_same_class"],
          "calls_external": ["external_functions_with_module"],
          "external_dependencies": ["APIs, libraries, services used"],
          "business_logic": "Brief description if important business logic"
        }}
      ],
      "dependencies": ["Other classes, modules, libraries"],
      "inheritance": ["parent_classes"]
    }}
  ],
  "functions": [
    {{
      "name": "function_name",
      "description": "What this function does in 2 sentences",
      "parameters": ["param1", "param2"],
      "returns": "return_type",
      "calls_internal": ["other_functions_same_file"],
      "calls_external": ["external_functions"],
      "external_dependencies": ["APIs, libraries, services"],
      "business_logic": "Description if important"
    }}
  ],
  "imports": [
    {{
      "module": "module_name",
      "items": ["imported_items"],
      "type": "standard_library/third_party/local"
    }}
  ],
  "database_operations": [
    {{
      "table_or_model": "table_name",
      "operation": "select/insert/update/delete",
      "description": "What data operation happens",
      "location": "function_where_it_happens"
    }}
  ],
  "api_endpoints": [
    {{
      "endpoint": "URL_pattern",
      "method": "GET/POST/PUT/DELETE",
      "description": "What endpoint does",
      "function": "handler_function"
    }}
  ],
  "external_calls": [
    {{
      "type": "http_request/database_query/file_operation",
      "target": "URL_or_service",
      "description": "What external call is made",
      "location": "function_making_call"
    }}
  ],
  "constants_and_configs": [
    {{
      "name": "constant_name",
      "value": "value",
      "description": "What constant is for"
    }}
  ]
}}

RULES:
- Return ONLY valid JSON, no extra text
- Be specific and technical
- Include all function calls and dependencies
- If section doesn't apply, use empty array []
- Focus on actual code, not comments"""

        try:
            response = self._call_ollama(analysis_prompt, max_tokens=2500)
            
            if not response:
                return self._create_empty_analysis(file_path)
            
            # Clean up response to get valid JSON
            response = response.strip()
            
            # Find JSON content between curly braces
            start_idx = response.find('{')
            end_idx = response.rfind('}') + 1
            
            if start_idx != -1 and end_idx > start_idx:
                json_content = response[start_idx:end_idx]
                return json.loads(json_content)
            else:
                print(f"Could not extract JSON from response for {file_path}")
                return self._create_empty_analysis(file_path)
                
        except json.JSONDecodeError as e:
            print(f"JSON decode error for {file_path}: {e}")
            print(f"Response was: {response[:200]}...")
            return self._create_empty_analysis(file_path)
        except Exception as e:
            print(f"Error analyzing {file_path}: {e}")
            return self._create_empty_analysis(file_path)
    
    def _create_empty_analysis(self, file_path: str) -> Dict[str, Any]:
        """Create empty analysis structure for failed analyses"""
        language = "unknown"
        if file_path.endswith('.py'):
            language = "python"
        elif file_path.endswith(('.js', '.jsx')):
            language = "javascript"
        elif file_path.endswith(('.ts', '.tsx')):
            language = "typescript"
        elif file_path.endswith('.java'):
            language = "java"
        elif file_path.endswith(('.cpp', '.c')):
            language = "cpp"
        
        return {
            "file_info": {
                "name": file_path,
                "language": language,
                "file_type": "module"
            },
            "classes": [],
            "functions": [],
            "imports": [],
            "database_operations": [],
            "api_endpoints": [],
            "external_calls": [],
            "constants_and_configs": []
        }
    
    def find_interconnections(self, analyses: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Identify interconnections between modules using Ollama
        """
        
        # Create a summary for interconnection analysis
        module_summary = {}
        for analysis in analyses:
            file_name = analysis['file_info']['name']
            
            classes = [cls['class_name'] for cls in analysis.get('classes', [])]
            functions = [func['name'] for func in analysis.get('functions', [])]
            imports = [imp['module'] for imp in analysis.get('imports', [])]
            
            module_summary[file_name] = {
                'classes': classes,
                'functions': functions,
                'imports': imports
            }
        
        # Limit summary size for the model
        summary_text = json.dumps(module_summary, indent=1)
        if len(summary_text) > 2000:
            # Take only first few modules
            limited_summary = dict(list(module_summary.items())[:10])
            summary_text = json.dumps(limited_summary, indent=1)
        
        interconnection_prompt = f"""Analyze these code modules and find interconnections between them.

Modules:
{summary_text}

Return ONLY valid JSON in this format:

{{
  "interconnections": [
    {{
      "from_module": "source_file.py",
      "to_module": "target_file.py", 
      "from_function": "calling_function",
      "to_function": "called_function",
      "relationship_type": "function_call/import/class_usage",
      "description": "Brief description"
    }}
  ],
  "cross_module_dependencies": [
    {{
      "module": "module_name.py",
      "depends_on": ["dep1.py", "dep2.py"],
      "dependency_type": "imports/calls"
    }}
  ]
}}

Focus on:
- Function calls between modules
- Import relationships  
- Class usage across files
- Direct dependencies

Return ONLY the JSON, no other text."""

        try:
            response = self._call_ollama(interconnection_prompt, max_tokens=1500)
            
            if not response:
                return {"interconnections": [], "cross_module_dependencies": []}
            
            # Extract JSON from response
            response = response.strip()
            start_idx = response.find('{')
            end_idx = response.rfind('}') + 1
            
            if start_idx != -1 and end_idx > start_idx:
                json_content = response[start_idx:end_idx]
                return json.loads(json_content)
            else:
                return {"interconnections": [], "cross_module_dependencies": []}
                
        except Exception as e:
            print(f"Error finding interconnections: {e}")
            return {"interconnections": [], "cross_module_dependencies": []}
    
    def generate_knowledge_graph(self, project_path: str, output_file: str = "knowledge_graph.json") -> Dict[str, Any]:
        """
        Main function to analyze the entire codebase and generate knowledge graph
        """
        print(f"🔍 Collecting code files from: {project_path}")
        code_files = self.collect_code_files(project_path)
        print(f"📁 Found {len(code_files)} code files")
        
        if not code_files:
            print("❌ No code files found!")
            return {}
        
        # Test Ollama connection
        test_response = self._call_ollama("Test connection. Reply with 'OK'")
        if not test_response:
            print("❌ Cannot connect to Ollama. Make sure Ollama is running and the model is available.")
            return {}
        
        print(f"✅ Connected to Ollama with model: {self.model_name}")
        
        # Analyze each file
        print("🧠 Analyzing files with Ollama...")
        analyses = []
        
        for i, (file_path, content) in enumerate(code_files.items()):
            print(f"  📄 Analyzing: {file_path} ({i+1}/{len(code_files)})")
            analysis = self.analyze_single_file_with_ollama(file_path, content)
            analyses.append(analysis)
        
        # Find interconnections
        print("🔗 Finding interconnections...")
        interconnections = self.find_interconnections(analyses)
        
        # Build final knowledge graph
        knowledge_graph = {
            "project_metadata": {
                "total_files": len(code_files),
                "analysis_timestamp": "2024-01-01",
                "model_used": self.model_name,
                "supported_languages": list(set([a['file_info']['language'] for a in analyses if a['file_info']['language'] != 'unknown']))
            },
            "modules": analyses,
            "interconnections": interconnections.get('interconnections', []),
            "cross_module_dependencies": interconnections.get('cross_module_dependencies', []),
            "summary": {
                "total_classes": sum(len(a.get('classes', [])) for a in analyses),
                "total_functions": sum(len(a.get('functions', [])) for a in analyses),
                "total_api_endpoints": sum(len(a.get('api_endpoints', [])) for a in analyses),
                "total_db_operations": sum(len(a.get('database_operations', [])) for a in analyses),
                "total_interconnections": len(interconnections.get('interconnections', []))
            }
        }
        
        # Save to file
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(knowledge_graph, f, indent=2, ensure_ascii=False)
        
        print(f"✅ Knowledge graph saved to: {output_file}")
        return knowledge_graph

# Convenience class using your exact Ollama setup
class LlamaCodeAnalyzer:
    """Simplified interface using your Ollama setup"""
    
    def __init__(self):
        from langchain_ollama import Ollama
        self.llm = Ollama(model="llama3.2:latest")
        self.analyzer = OllamaCodebaseAnalyzer()
    
    def analyze_code_with_langchain(self, file_path: str, code_content: str) -> Dict[str, Any]:
        """Alternative method using your LangChain Ollama setup"""
        
        if len(code_content) > 3500:
            code_content = code_content[:3500] + "\n... [truncated]"
        
        prompt = f"""Analyze this code file and return structured JSON information.

File: {file_path}
Code:
{code_content}

Return a JSON object with these fields:
- file_info: name, language, file_type
- classes: array of class objects with name, description, methods, dependencies
- functions: array of function objects with name, description, parameters, calls
- imports: array of import objects
- database_operations: array if any DB operations
- api_endpoints: array if any API routes
- external_calls: array of external service calls

Return ONLY valid JSON."""

        try:
            response = self.llm.invoke(prompt)
            
            # Parse JSON from response
            response_text = str(response).strip()
            start_idx = response_text.find('{')
            end_idx = response_text.rfind('}') + 1
            
            if start_idx != -1 and end_idx > start_idx:
                json_content = response_text[start_idx:end_idx]
                return json.loads(json_content)
            else:
                return self.analyzer._create_empty_analysis(file_path)
                
        except Exception as e:
            print(f"LangChain analysis error for {file_path}: {e}")
            return self.analyzer._create_empty_analysis(file_path)
    
    def analyze_project(self, project_path: str) -> Dict[str, Any]:
        """Analyze project using LangChain Ollama"""
        return self.analyzer.generate_knowledge_graph(project_path)

# Usage functions
def main():
    """Example usage with better error handling"""
    
    print("🤖 Ollama Codebase Analyzer")
    print("=" * 40)
    
    # Option 1: Direct Ollama API
    print("🚀 Starting codebase analysis with Ollama...")
    
    # Get project path with validation
    while True:
        project_path = input("📁 Enter project directory path: ").strip()
        if not project_path:
            print("❌ Please enter a valid path")
            continue
        
        # Handle different path formats
        project_path = project_path.replace('"', '').replace("'", '')  # Remove quotes
        
        if not os.path.exists(project_path):
            print(f"❌ Path does not exist: {project_path}")
            retry = input("Try again? (y/n): ").strip().lower()
            if retry != 'y':
                return
            continue
        
        if not os.path.isdir(project_path):
            print(f"❌ Path is not a directory: {project_path}")
            retry = input("Try again? (y/n): ").strip().lower()
            if retry != 'y':
                return
            continue
        
        # Test permissions
        try:
            test_list = os.listdir(project_path)
            break  # Success, exit the loop
        except PermissionError:
            print(f"❌ Permission denied: {project_path}")
            print("💡 Solutions:")
            print("   1. Run this script as Administrator")
            print("   2. Check folder permissions")
            print("   3. Try a different folder")
            retry = input("Try a different path? (y/n): ").strip().lower()
            if retry != 'y':
                return
            continue
        except Exception as e:
            print(f"❌ Cannot access directory: {e}")
            retry = input("Try again? (y/n): ").strip().lower()
            if retry != 'y':
                return
            continue
    
    # Get output filename
    output_file = input("💾 Output filename (default: knowledge_graph.json): ").strip()
    if not output_file:
        output_file = "knowledge_graph.json"
    
    # Test write permissions for output file
    try:
        output_dir = os.path.dirname(os.path.abspath(output_file))
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # Test write access
        test_file = os.path.join(output_dir, "test_write.tmp")
        with open(test_file, 'w') as f:
            f.write("test")
        os.remove(test_file)
        
    except PermissionError:
        print(f"❌ Cannot write to output location: {output_file}")
        output_file = "knowledge_graph.json"  # Fallback to current directory
        print(f"📁 Using fallback location: {os.path.abspath(output_file)}")
    except Exception as e:
        print(f"⚠️  Output file warning: {e}")
    
    # Initialize analyzer
    analyzer = OllamaCodebaseAnalyzer(model_name="llama3.2:latest")
    
    try:
        print(f"\n🔍 Testing Ollama connection...")
        test_response = analyzer._call_ollama("Reply with 'Connected'", max_tokens=50)
        if not test_response:
            print("❌ Cannot connect to Ollama!")
            print("💡 Make sure Ollama is running:")
            print("   1. Start Ollama: ollama serve")
            print("   2. Check if model exists: ollama list")
            print("   3. Pull model if needed: ollama pull llama3.2:latest")
            return
        print("✅ Ollama connection successful!")
        
        knowledge_graph = analyzer.generate_knowledge_graph(project_path, output_file)
        
        if knowledge_graph and knowledge_graph.get('modules'):
            print("\n📊 ANALYSIS COMPLETE!")
            print("=" * 50)
            print(f"📁 Files analyzed: {knowledge_graph['project_metadata']['total_files']}")
            print(f"🏗️  Classes found: {knowledge_graph['summary']['total_classes']}")
            print(f"⚙️  Functions found: {knowledge_graph['summary']['total_functions']}")
            print(f"🌐 API endpoints: {knowledge_graph['summary']['total_api_endpoints']}")
            print(f"🗄️  DB operations: {knowledge_graph['summary']['total_db_operations']}")
            print(f"🔗 Interconnections: {knowledge_graph['summary']['total_interconnections']}")
            print(f"📄 Output saved: {os.path.abspath(output_file)}")
            
            # Show quick preview
            print(f"\n🎯 QUICK PREVIEW")
            print("-" * 20)
            for module in knowledge_graph['modules'][:2]:
                if module.get('classes') or module.get('functions'):
                    print(f"📄 {module['file_info']['name']}")
                    if module.get('classes'):
                        print(f"   Classes: {[c['class_name'] for c in module['classes'][:2]]}")
                    if module.get('functions'):
                        print(f"   Functions: {[f['name'] for f in module['functions'][:3]]}")
        else:
            print("❌ No analysis results generated")
        
    except KeyboardInterrupt:
        print("\n⏹️  Analysis interrupted by user")
    except Exception as e:
        print(f"❌ Analysis failed: {e}")
        print("💡 Troubleshooting:")
        print("   1. Check if Ollama is running: ollama serve")
        print("   2. Verify model is available: ollama list") 
        print("   3. Check project path permissions")
        print("   4. Try with a smaller project first")

def analyze_with_langchain_ollama(project_path: str):
    """Use your existing LangChain Ollama setup"""
    analyzer = LlamaCodeAnalyzer()
    return analyzer.analyze_project(project_path)

if __name__ == "__main__":
    main()