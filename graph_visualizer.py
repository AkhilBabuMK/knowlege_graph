#!/usr/bin/env python3
"""
Knowledge Graph Visualizer
Converts JSON knowledge graph to visual formats for presentation
"""

import json
import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.patches import FancyBboxPatch
import plotly.graph_objects as go
import plotly.offline as pyo
from typing import Dict, List, Any
import numpy as np
from datetime import datetime
import argparse


class GraphVisualizer:
    """Visualize knowledge graphs from JSON format"""
    
    def __init__(self):
        self.color_scheme = {
            'application': '#FF6B6B',  # Red
            'module': '#4ECDC4',       # Teal
            'function': '#45B7D1',     # Blue
            'class': '#96CEB4',        # Green
            'dependency': '#FECA57',   # Yellow
            'unknown': '#DDA0DD'       # Plum
        }
        
        self.node_sizes = {
            'application': 3000,
            'module': 2000,
            'function': 800,
            'class': 1200,
            'dependency': 600,
            'unknown': 400
        }

    def load_graph_from_json(self, json_file: str) -> nx.DiGraph:
        """Load NetworkX graph from JSON file"""
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        G = nx.DiGraph()
        
        # Add nodes
        for node in data['nodes']:
            node_id = node['id']
            node_type = node['type']
            properties = node['properties']
            
            G.add_node(node_id, type=node_type, **properties)
        
        # Add edges
        for edge in data['edges']:
            source = edge['source']
            target = edge['target']
            relationship = edge['relationship']
            properties = edge.get('properties', {})
            
            G.add_edge(source, target, relationship=relationship, **properties)
        
        return G

    def create_matplotlib_visualization(self, graph: nx.DiGraph, output_file: str = None):
        """Create matplotlib visualization"""
        plt.figure(figsize=(20, 16))
        
        # Create layout
        pos = nx.spring_layout(graph, k=3, iterations=50, seed=42)
        
        # Group nodes by type
        node_groups = {}
        for node, data in graph.nodes(data=True):
            node_type = data.get('type', 'unknown')
            if node_type not in node_groups:
                node_groups[node_type] = []
            node_groups[node_type].append(node)
        
        # Draw nodes by type
        for node_type, nodes in node_groups.items():
            if nodes:
                nx.draw_networkx_nodes(
                    graph, pos,
                    nodelist=nodes,
                    node_color=self.color_scheme[node_type],
                    node_size=self.node_sizes[node_type],
                    alpha=0.8,
                    label=f'{node_type.title()} ({len(nodes)})'
                )
        
        # Draw edges with different styles for different relationships
        edge_styles = {
            'contains': '-',
            'calls': '--',
            'depends_on': ':',
            'inherits_from': '-.'
        }
        
        edge_colors = {
            'contains': 'gray',
            'calls': 'blue',
            'depends_on': 'orange',
            'inherits_from': 'green'
        }
        
        for relationship in edge_styles:
            edges = [(u, v) for u, v, d in graph.edges(data=True) 
                    if d.get('relationship') == relationship]
            if edges:
                nx.draw_networkx_edges(
                    graph, pos,
                    edgelist=edges,
                    style=edge_styles[relationship],
                    edge_color=edge_colors[relationship],
                    alpha=0.6,
                    width=2,
                    arrows=True,
                    arrowsize=20
                )
        
        # Add labels for important nodes
        important_nodes = {node: node.split('::')[-1] for node, data in graph.nodes(data=True) 
                          if data.get('type') in ['application', 'module']}
        
        nx.draw_networkx_labels(graph, pos, important_nodes, font_size=8, font_weight='bold')
        
        plt.title("Codebase Knowledge Graph", size=16, fontweight='bold')
        plt.legend(loc='upper left', bbox_to_anchor=(0, 1))
        plt.axis('off')
        plt.tight_layout()
        
        if output_file:
            plt.savefig(output_file, dpi=300, bbox_inches='tight', 
                       facecolor='white', edgecolor='none')
            print(f"Matplotlib visualization saved to: {output_file}")
        else:
            plt.show()

    def create_plotly_interactive(self, graph: nx.DiGraph, output_file: str = None):
        """Create interactive Plotly visualization"""
        pos = nx.spring_layout(graph, k=3, iterations=50, seed=42)
        
        # Prepare node traces
        node_traces = {}
        
        for node_type in self.color_scheme:
            node_traces[node_type] = {
                'x': [], 'y': [], 'text': [], 'ids': [],
                'customdata': []
            }
        
        for node, data in graph.nodes(data=True):
            if node in pos:
                node_type = data.get('type', 'unknown')
                x, y = pos[node]
                
                node_traces[node_type]['x'].append(x)
                node_traces[node_type]['y'].append(y)
                node_traces[node_type]['ids'].append(node)
                
                # Create hover text
                hover_text = f"<b>{node.split('::')[-1]}</b><br>"
                hover_text += f"Type: {node_type}<br>"
                
                if 'description' in data:
                    hover_text += f"Description: {data['description'][:100]}...<br>"
                if 'language' in data:
                    hover_text += f"Language: {data['language']}<br>"
                if 'size_lines' in data:
                    hover_text += f"Lines: {data['size_lines']}<br>"
                
                node_traces[node_type]['text'].append(hover_text)
                node_traces[node_type]['customdata'].append(data)
        
        # Create edge traces
        edge_traces = []
        
        for edge in graph.edges(data=True):
            source, target, data = edge
            if source in pos and target in pos:
                x0, y0 = pos[source]
                x1, y1 = pos[target]
                
                relationship = data.get('relationship', 'connected')
                
                edge_trace = go.Scatter(
                    x=[x0, x1, None],
                    y=[y0, y1, None],
                    mode='lines',
                    line=dict(width=2, color='rgba(125,125,125,0.3)'),
                    hoverinfo='none',
                    showlegend=False
                )
                edge_traces.append(edge_trace)
        
        # Create figure
        fig = go.Figure()
        
        # Add edge traces
        for trace in edge_traces:
            fig.add_trace(trace)
        
        # Add node traces
        for node_type, trace_data in node_traces.items():
            if trace_data['x']:  # Only add if there are nodes of this type
                fig.add_trace(go.Scatter(
                    x=trace_data['x'],
                    y=trace_data['y'],
                    mode='markers+text',
                    marker=dict(
                        size=[self.node_sizes[node_type]/100 for _ in trace_data['x']],
                        color=self.color_scheme[node_type],
                        opacity=0.8,
                        line=dict(width=2, color='white')
                    ),
                    text=[id.split('::')[-1] for id in trace_data['ids']],
                    textposition="middle center",
                    textfont=dict(size=10, color='white'),
                    hoverinfo='text',
                    hovertext=trace_data['text'],
                    name=f"{node_type.title()} ({len(trace_data['x'])})",
                    showlegend=True
                ))
        
        # Update layout
        fig.update_layout(
            title=dict(
                text="Interactive Codebase Knowledge Graph",
                x=0.5,
                font=dict(size=20)
            ),
            showlegend=True,
            hovermode='closest',
            margin=dict(b=20,l=5,r=5,t=40),
            annotations=[
                dict(
                    text="Hover over nodes for details. Drag to pan, scroll to zoom.",
                    showarrow=False,
                    xref="paper", yref="paper",
                    x=0.005, y=-0.002,
                    xanchor='left', yanchor='bottom',
                    font=dict(color='gray', size=12)
                )
            ],
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            plot_bgcolor='white',
            height=800
        )
        
        if output_file:
            pyo.plot(fig, filename=output_file, auto_open=False)
            print(f"Interactive visualization saved to: {output_file}")
        else:
            fig.show()
        
        return fig

    def generate_summary_stats(self, graph: nx.DiGraph) -> Dict[str, Any]:
        """Generate summary statistics"""
        stats = {
            "total_nodes": graph.number_of_nodes(),
            "total_edges": graph.number_of_edges(),
            "node_types": {},
            "relationship_types": {},
            "connectivity": {
                "density": nx.density(graph),
                "average_clustering": nx.average_clustering(graph.to_undirected()),
            },
            "top_connected_nodes": [],
            "isolated_nodes": list(nx.isolates(graph))
        }
        
        # Count node types
        for node, data in graph.nodes(data=True):
            node_type = data.get('type', 'unknown')
            stats["node_types"][node_type] = stats["node_types"].get(node_type, 0) + 1
        
        # Count relationship types
        for u, v, data in graph.edges(data=True):
            rel_type = data.get('relationship', 'unknown')
            stats["relationship_types"][rel_type] = stats["relationship_types"].get(rel_type, 0) + 1
        
        # Find most connected nodes
        degree_centrality = nx.degree_centrality(graph)
        top_nodes = sorted(degree_centrality.items(), key=lambda x: x[1], reverse=True)[:10]
        stats["top_connected_nodes"] = [{"node": node, "centrality": centrality} 
                                       for node, centrality in top_nodes]
        
        return stats

    def create_summary_report(self, stats: Dict[str, Any], output_file: str = None):
        """Create a summary report visualization"""
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(16, 12))
        
        # Node types pie chart
        if stats["node_types"]:
            colors = [self.color_scheme.get(node_type, '#DDA0DD') 
                     for node_type in stats["node_types"].keys()]
            ax1.pie(stats["node_types"].values(), 
                   labels=stats["node_types"].keys(), 
                   autopct='%1.1f%%',
                   colors=colors)
            ax1.set_title("Distribution of Node Types")
        
        # Relationship types bar chart
        if stats["relationship_types"]:
            ax2.bar(stats["relationship_types"].keys(), 
                   stats["relationship_types"].values(),
                   color='skyblue')
            ax2.set_title("Relationship Types")
            ax2.set_xlabel("Relationship Type")
            ax2.set_ylabel("Count")
            plt.setp(ax2.get_xticklabels(), rotation=45, ha='right')
        
        # Top connected nodes
        if stats["top_connected_nodes"]:
            top_nodes = stats["top_connected_nodes"][:8]  # Show top 8
            node_names = [node["node"].split("::")[-1][:20] for node in top_nodes]
            centralities = [node["centrality"] for node in top_nodes]
            
            ax3.barh(range(len(node_names)), centralities, color='lightcoral')
            ax3.set_yticks(range(len(node_names)))
            ax3.set_yticklabels(node_names)
            ax3.set_title("Top Connected Nodes")
            ax3.set_xlabel("Degree Centrality")
        
        # Summary statistics text
        summary_text = f"""
        Total Nodes: {stats['total_nodes']}
        Total Edges: {stats['total_edges']}
        Graph Density: {stats['connectivity']['density']:.3f}
        Average Clustering: {stats['connectivity']['average_clustering']:.3f}
        Isolated Nodes: {len(stats['isolated_nodes'])}
        
        Node Type Distribution:
        """
        
        for node_type, count in stats["node_types"].items():
            percentage = (count / stats['total_nodes']) * 100
            summary_text += f"• {node_type.title()}: {count} ({percentage:.1f}%)\n        "
        
        ax4.text(0.1, 0.9, summary_text, transform=ax4.transAxes, 
                fontsize=11, verticalalignment='top', fontfamily='monospace',
                bbox=dict(boxstyle="round,pad=0.3", facecolor="lightgray", alpha=0.5))
        ax4.set_xlim(0, 1)
        ax4.set_ylim(0, 1)
        ax4.axis('off')
        ax4.set_title("Summary Statistics")
        
        plt.suptitle("Codebase Analysis Summary", fontsize=16, fontweight='bold')
        plt.tight_layout()
        
        if output_file:
            plt.savefig(output_file, dpi=300, bbox_inches='tight')
            print(f"Summary report saved to: {output_file}")
        else:
            plt.show()

    def create_dependency_graph(self, graph: nx.DiGraph, output_file: str = None):
        """Create focused dependency visualization"""
        # Filter for dependency relationships
        dependency_graph = nx.DiGraph()
        
        for node, data in graph.nodes(data=True):
            if data.get('type') in ['application', 'module', 'dependency']:
                dependency_graph.add_node(node, **data)
        
        for u, v, data in graph.edges(data=True):
            if data.get('relationship') in ['depends_on', 'contains'] and \
               u in dependency_graph and v in dependency_graph:
                dependency_graph.add_edge(u, v, **data)
        
        plt.figure(figsize=(16, 12))
        
        # Use hierarchical layout
        pos = nx.spring_layout(dependency_graph, k=2, iterations=50)
        
        # Draw nodes
        for node_type in ['application', 'module', 'dependency']:
            nodes = [n for n, d in dependency_graph.nodes(data=True) 
                    if d.get('type') == node_type]
            if nodes:
                nx.draw_networkx_nodes(
                    dependency_graph, pos,
                    nodelist=nodes,
                    node_color=self.color_scheme[node_type],
                    node_size=self.node_sizes[node_type],
                    alpha=0.8,
                    label=f'{node_type.title()} ({len(nodes)})'
                )
        
        # Draw edges
        nx.draw_networkx_edges(dependency_graph, pos, alpha=0.6, arrows=True, arrowsize=20)
        
        # Add labels
        labels = {node: node.split('::')[-1] for node in dependency_graph.nodes()}
        nx.draw_networkx_labels(dependency_graph, pos, labels, font_size=8)
        
        plt.title("Dependency Graph", size=16, fontweight='bold')
        plt.legend()
        plt.axis('off')
        plt.tight_layout()
        
        if output_file:
            plt.savefig(output_file, dpi=300, bbox_inches='tight')
            print(f"Dependency graph saved to: {output_file}")
        else:
            plt.show()


def main():
    """Main execution function"""
    parser = argparse.ArgumentParser(description='Visualize knowledge graph from JSON')
    parser.add_argument('json_file', help='Path to knowledge graph JSON file')
    parser.add_argument('--output-dir', default='.', help='Output directory for visualizations')
    parser.add_argument('--format', choices=['all', 'matplotlib', 'plotly', 'summary'], 
                       default='all', help='Visualization format')
    
    args = parser.parse_args()
    
    # Initialize visualizer
    visualizer = GraphVisualizer()
    
    try:
        # Load graph
        print(f"Loading graph from: {args.json_file}")
        graph = visualizer.load_graph_from_json(args.json_file)
        
        # Generate statistics
        stats = visualizer.generate_summary_stats(graph)
        print(f"Graph loaded: {stats['total_nodes']} nodes, {stats['total_edges']} edges")
        
        # Create timestamp for output files
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        if args.format in ['all', 'matplotlib']:
            # Create matplotlib visualization
            output_file = f"{args.output_dir}/graph_visualization_{timestamp}.png"
            visualizer.create_matplotlib_visualization(graph, output_file)
        
        if args.format in ['all', 'plotly']:
            # Create interactive visualization
            output_file = f"{args.output_dir}/interactive_graph_{timestamp}.html"
            visualizer.create_plotly_interactive(graph, output_file)
        
        if args.format in ['all', 'summary']:
            # Create summary report
            output_file = f"{args.output_dir}/summary_report_{timestamp}.png"
            visualizer.create_summary_report(stats, output_file)
            
            # Create dependency graph
            output_file = f"{args.output_dir}/dependency_graph_{timestamp}.png"
            visualizer.create_dependency_graph(graph, output_file)
        
        print("\n=== Visualization Complete ===")
        print(f"Files saved to: {args.output_dir}")
        
        # Print quick stats
        print(f"\nQuick Statistics:")
        for node_type, count in stats["node_types"].items():
            print(f"• {node_type.title()}: {count}")
        
    except Exception as e:
        print(f"Error creating visualizations: {str(e)}")
        raise


if __name__ == "__main__":
    # For direct execution without command line args
    import sys
    if len(sys.argv) == 1:
        print("Usage: python graph_visualizer.py <knowledge_graph.json>")
        print("Example: python graph_visualizer.py knowledge_graph_20240115_103000.json")
    else:
        main()