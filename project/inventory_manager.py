from typing import Dict
from product_catalog import ProductCatalog
import sqlite3

class InventoryManager:
    """Manages stock levels and reservations"""
    
    def __init__(self, catalog: ProductCatalog):
        self.catalog = catalog
        self.conn = sqlite3.connect('inventory.db')
        self._initialize_db()
    
    def _initialize_db(self):
        """Initialize inventory database"""
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS inventory (
                product_id TEXT PRIMARY KEY,
                reserved INTEGER,
                available INTEGER
            )
        ''')
        self.conn.commit()
    
    def check_availability(self, product_id: str, quantity: int) -> bool:
        """Check if requested quantity is available"""
        product = self.catalog.get_product(product_id)
        if not product:
            return False
            
        cursor = self.conn.cursor()
        cursor.execute('SELECT available FROM inventory WHERE product_id = ?', (product_id,))
        result = cursor.fetchone()
        
        available = result[0] if result else product.stock
        return available >= quantity
    
    def reserve_stock(self, product_id: str, quantity: int) -> bool:
        """Reserve stock for an order"""
        if not self.check_availability(product_id, quantity):
            return False
            
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO inventory (product_id, reserved, available)
            VALUES (?, ?, ?)
        ''', (product_id, quantity, self.catalog.get_product(product_id).stock - quantity))
        self.conn.commit()
        return True
    
    def release_stock(self, product_id: str, quantity: int) -> bool:
        """Release reserved stock"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT reserved, available FROM inventory WHERE product_id = ?', (product_id,))
        result = cursor.fetchone()
        
        if not result:
            return False
            
        reserved, available = result
        cursor.execute('''
            UPDATE inventory SET reserved = ?, available = ?
            WHERE product_id = ?
        ''', (reserved - quantity, available + quantity, product_id))
        self.conn.commit()
        return True