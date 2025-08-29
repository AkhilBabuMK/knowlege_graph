# import os
# import json
# from langchain.llms import Ollama
# from langchain.prompts import PromptTemplate
# from langchain.chains import LLMChain

# # Step 1: Load code files
# def load_codebase(root_dir):
#     code_files = []
#     for subdir, _, files in os.walk(root_dir):
#         for file in files:
#             if file.endswith((".py", ".js", ".java", ".ts")):  # add more as needed
#                 with open(os.path.join(subdir, file), "r", encoding="utf-8") as f:
#                     code_files.append({
#                         "path": os.path.join(subdir, file),
#                         "name": file,
#                         "content": f.read()
#                     })
#     return code_files

# # Step 2: Prompt for extracting insights
# prompt_template = """
# You are analyzing a software module.

# Extract key structured information from this code in JSON format:
# - module_name
# - short summary of purpose
# - classes: name, description (technical), methods (with description, dependencies, calls, external APIs, business logic)
# - functions: name, description, dependencies, external APIs, business logic
# - external_dependencies (libraries, APIs)
# - database_interactions (queries, tables, ORM models)

# Code:
# {code}

# Output ONLY valid JSON.
# """

# llm = Ollama(model="llama3.2:latest")  # or codellama, llama2

# prompt = PromptTemplate(input_variables=["code"], template=prompt_template)
# chain = LLMChain(llm=llm, prompt=prompt)

# # Step 3: Run analysis
# def analyze_codebase(root_dir):
#     results = []
#     code_files = load_codebase(root_dir)

#     for file in code_files:
#         result = chain.run({"code": file["content"]})
#         try:
#             parsed = json.loads(result)
#             results.append(parsed)
#         except:
#             print(f"Error parsing {file['name']} output, got:", result[:200])
#     return results

# # Step 4: Save knowledge graph JSON
# def build_knowledge_graph(results, out_file="knowledge_graph.json"):
#     graph = {"modules": results, "relationships": []}
#     with open(out_file, "w", encoding="utf-8") as f:
#         json.dump(graph, f, indent=2)

# if __name__ == "__main__":
#     results = analyze_codebase("D:\\knowledge_graph\\hotelhub")
#     build_knowledge_graph(results)


import os
import json
import re
from langchain_community.llms import Ollama
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain

# Step 1: Load code files with better error handling
def load_codebase(root_dir):
    code_files = []
    supported_extensions = [".py", ".js", ".java", ".ts", ".jsx", ".tsx", ".cpp", ".c", ".cs", ".php", ".rb"]
    
    for subdir, _, files in os.walk(root_dir):
        for file in files:
            if any(file.endswith(ext) for ext in supported_extensions):
                file_path = os.path.join(subdir, file)
                try:
                    with open(file_path, "r", encoding="utf-8", errors='ignore') as f:
                        content = f.read()
                        if content.strip():  # Only add non-empty files
                            code_files.append({
                                "path": file_path,
                                "name": file,
                                "content": content[:8000]  # Limit content size
                            })
                except Exception as e:
                    print(f"Error reading {file_path}: {e}")
    return code_files

# Step 2: Improved prompt for better JSON extraction
prompt_template = """
Analyze the following code file and extract structured information.

Return ONLY a JSON object with this exact structure (no additional text):

{{
    "module_name": "file_name_here",
    "purpose": "explain what this module does and include its key informations",
    "classes": [
        {{
            "name": "ClassName",
            "description": "explain what this class represents with key details",
            "methods": [
                {{
                    "name": "method_name",
                    "description": "expalain what this method does without losing the key information",
                    "dependencies": ["list", "of", "dependencies", whehter this function call another functions or class that also need to mentioned],
                    "external_apis": ["external", "services", "called"],
                    "business_logic": "key business rules implemented"
                }}
            ]
        }}
    ],
    "functions": [
        {{
            "name": "function_name",
            "description": expalain what this function does without losing the key information",
            "dependencies": ["dependencies"],
            "external_apis": ["apis", "called"],
            "business_logic": "business rules explained "
        }}
    ],
    "external_dependencies": ["library1", "library2"],
    "database_interactions": [
        {{
            "type": "query/insert/update/delete",
            "table": "table_name",
            "description": "what data operation is being performed on the database detailed "
        }}
    ],
    "api_endpoints": [
        {{
            "path": "/api/endpoint",
            "method": "GET/POST/etc",
            "description": "what this endpoint does in detail"
        }}
    ]
}}

Code to analyze:
{code}

JSON:"""

def extract_json_from_response(response_text):
    """Extract JSON from LLM response, handling various formats"""
    response_text = response_text.strip()
    
    # Try to find JSON block
    json_patterns = [
        r'```json\s*(\{.*?\})\s*```',
        r'```\s*(\{.*?\})\s*```',
        r'(\{.*\})',
    ]
    
    for pattern in json_patterns:
        match = re.search(pattern, response_text, re.DOTALL)
        if match:
            json_text = match.group(1)
            try:
                return json.loads(json_text)
            except json.JSONDecodeError:
                continue
    
    # If no JSON found, try parsing the entire response
    try:
        return json.loads(response_text)
    except json.JSONDecodeError:
        # Return a fallback structure
        return {
            "module_name": "unknown",
            "purpose": "Unable to parse",
            "classes": [],
            "functions": [],
            "external_dependencies": [],
            "database_interactions": [],
            "api_endpoints": [],
            "raw_response": response_text[:500]  # Keep sample for debugging
        }

llm = Ollama(model="llama3.2:latest")
prompt = PromptTemplate(input_variables=["code"], template=prompt_template)
chain = LLMChain(llm=llm, prompt=prompt)

# Step 3: Enhanced analysis with better error handling
def analyze_codebase(root_dir):
    results = []
    code_files = load_codebase(root_dir)
    
    print(f"Found {len(code_files)} code files to analyze")
    
    for i, file in enumerate(code_files, 1):
        print(f"Analyzing {i}/{len(code_files)}: {file['name']}")
        
        try:
            # Get LLM response
            response = chain.run({"code": file["content"]})
            
            # Extract and parse JSON
            parsed = extract_json_from_response(response)
            
            # Add file metadata
            parsed["file_path"] = file["path"]
            parsed["file_size"] = len(file["content"])
            
            # Ensure module_name is set
            if not parsed.get("module_name") or parsed["module_name"] == "unknown":
                parsed["module_name"] = file["name"]
            
            results.append(parsed)
            
        except Exception as e:
            print(f"Error analyzing {file['name']}: {e}")
            # Add fallback entry
            results.append({
                "module_name": file["name"],
                "file_path": file["path"],
                "purpose": f"Analysis failed: {str(e)}",
                "classes": [],
                "functions": [],
                "external_dependencies": [],
                "database_interactions": [],
                "api_endpoints": [],
                "error": str(e)
            })
    
    return results

# Step 4: Enhanced knowledge graph with relationships
def build_knowledge_graph(results, out_file="knowledge_graph.json"):
    """Build comprehensive knowledge graph with relationships"""
    
    # Extract relationships
    relationships = []
    module_names = {result["module_name"] for result in results}
    
    for result in results:
        module_name = result["module_name"]
        
        # Dependencies relationships
        for dep in result.get("external_dependencies", []):
            relationships.append({
                "from": module_name,
                "to": dep,
                "type": "depends_on",
                "description": f"{module_name} depends on {dep}"
            })
        
        # Database relationships
        for db_interaction in result.get("database_interactions", []):
            if isinstance(db_interaction, dict):
                table_name = db_interaction.get("table", "unknown_table")
                relationships.append({
                    "from": module_name,
                    "to": table_name,
                    "type": "database_interaction",
                    "description": f"{module_name} interacts with {table_name}"
                })
        
        # API relationships
        for api_endpoint in result.get("api_endpoints", []):
            if isinstance(api_endpoint, dict):
                endpoint_path = api_endpoint.get("path", "unknown_endpoint")
                relationships.append({
                    "from": module_name,
                    "to": endpoint_path,
                    "type": "provides_api",
                    "description": f"{module_name} provides API {endpoint_path}"
                })
    
    # Build final graph structure
    graph = {
        "metadata": {
            "total_modules": len(results),
            "total_relationships": len(relationships),
            "generated_at": str(json.dumps({"timestamp": "2024-01-01"}))
        },
        "modules": results,
        "relationships": relationships,
        "summary": generate_summary(results)
    }
    
    # Save to file
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(graph, f, indent=2, ensure_ascii=False)
    
    print(f"Knowledge graph saved to {out_file}")
    return graph

def generate_summary(results):
    """Generate summary statistics"""
    total_classes = sum(len(r.get("classes", [])) for r in results)
    total_functions = sum(len(r.get("functions", [])) for r in results)
    total_dependencies = len(set(
        dep for r in results 
        for dep in r.get("external_dependencies", [])
    ))
    
    # Count modules by type
    module_types = {}
    for result in results:
        purpose = result.get("purpose", "").lower()
        if "model" in purpose or "data" in purpose:
            module_types["data"] = module_types.get("data", 0) + 1
        elif "view" in purpose or "template" in purpose:
            module_types["presentation"] = module_types.get("presentation", 0) + 1
        elif "api" in purpose or "endpoint" in purpose:
            module_types["api"] = module_types.get("api", 0) + 1
        elif "service" in purpose or "business" in purpose:
            module_types["business"] = module_types.get("business", 0) + 1
        else:
            module_types["other"] = module_types.get("other", 0) + 1
    
    return {
        "total_modules": len(results),
        "total_classes": total_classes,
        "total_functions": total_functions,
        "unique_dependencies": total_dependencies,
        "module_types": module_types,
        "successful_analyses": len([r for r in results if "error" not in r]),
        "failed_analyses": len([r for r in results if "error" in r])
    }

# Step 5: Generate readable report
def generate_report(graph, report_file="analysis_report.md"):
    """Generate a human-readable report"""
    with open(report_file, "w", encoding="utf-8") as f:
        f.write("# Codebase Analysis Report\n\n")
        
        # Summary
        summary = graph["summary"]
        f.write("## Summary\n")
        f.write(f"- **Total Modules**: {summary['total_modules']}\n")
        f.write(f"- **Total Classes**: {summary['total_classes']}\n")
        f.write(f"- **Total Functions**: {summary['total_functions']}\n")
        f.write(f"- **Unique Dependencies**: {summary['unique_dependencies']}\n")
        f.write(f"- **Successful Analyses**: {summary['successful_analyses']}\n")
        f.write(f"- **Failed Analyses**: {summary['failed_analyses']}\n\n")
        
        # Module types
        f.write("## Module Distribution\n")
        for module_type, count in summary["module_types"].items():
            f.write(f"- **{module_type.title()}**: {count} modules\n")
        f.write("\n")
        
        # Detailed modules
        f.write("## Detailed Module Analysis\n\n")
        for module in graph["modules"]:
            f.write(f"### {module['module_name']}\n")
            f.write(f"**Purpose**: {module['purpose']}\n\n")
            
            if module.get("classes"):
                f.write("**Classes**:\n")
                for cls in module["classes"]:
                    if isinstance(cls, dict):
                        f.write(f"- `{cls.get('name', 'Unknown')}`: {cls.get('description', 'No description')}\n")
                f.write("\n")
            
            if module.get("functions"):
                f.write("**Functions**:\n")
                for func in module["functions"][:5]:  # Limit to first 5
                    if isinstance(func, dict):
                        f.write(f"- `{func.get('name', 'Unknown')}`: {func.get('description', 'No description')}\n")
                f.write("\n")
            
            if module.get("external_dependencies"):
                f.write(f"**Dependencies**: {', '.join(module['external_dependencies'][:10])}\n\n")
            
            f.write("---\n\n")
    
    print(f"Report generated: {report_file}")

if __name__ == "__main__":
    print("Starting codebase analysis...")
    
    # Analyze the codebase
    results = analyze_codebase("D:\knowledge_graph\project")
    
    # Build knowledge graph
    graph = build_knowledge_graph(results, "hotel_knowledge_graph.json")
    
    # Generate readable report
    generate_report(graph, "hotel_analysis_report.md")
    
    print("\nAnalysis complete!")
    print(f"- Knowledge graph: hotel_knowledge_graph.json")
    print(f"- Report: hotel_analysis_report.md")
    print(f"- Analyzed {len(results)} modules")
    print(f"- Found {len(graph['relationships'])} relationships")