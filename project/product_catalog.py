"""
Manages product catalog and pricing
"""
import json
from typing import Dict, List, Optional
import requests
from dataclasses import dataclass

@dataclass
class Product:
    """Represents a product in the catalog"""
    id: str
    name: str
    price: float
    category: str
    stock: int

class ProductCatalog:
    """Handles product information and external supplier sync"""
    
    def __init__(self):
        self.products: Dict[str, Product] = {}
        self.supplier_api = "https://api.supplier.example.com/v1/products"
    
    def sync_with_supplier(self) -> bool:
        """Sync catalog with external supplier API"""
        try:
            response = requests.get(self.supplier_api, timeout=5)
            response.raise_for_status()
            products_data = response.json().get('products', [])
            
            for item in products_data:
                product = Product(
                    id=item['id'],
                    name=item['name'],
                    price=float(item['price']),
                    category=item['category'],
                    stock=int(item['stock'])
                )
                self.products[product.id] = product
            return True
        except requests.RequestException as e:
            print(f"Supplier sync failed: {e}")
            return False
    
    def get_product(self, product_id: str) -> Optional[Product]:
        """Retrieve product by ID"""
        return self.products.get(product_id)
    
    def update_product_price(self, product_id: str, new_price: float) -> bool:
        """Update product price with validation"""
        if product_id in self.products and new_price > 0:
            self.products[product_id].price = new_price
            return True
        return False
    
    def get_products_by_category(self, category: str) -> List[Product]:
        """Get products filtered by category"""
        return [p for p in self.products.values() if p.category == category]
