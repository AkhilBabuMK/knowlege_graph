from typing import Dict, Optional
from datetime import datetime
from product_catalog import ProductCatalog
from inventory_manager import InventoryManager
from payment_service import PaymentService

class OrderProcessor:
    """Manages order lifecycle and coordination"""
    
    def __init__(self, catalog: ProductCatalog, inventory: InventoryManager, payment: PaymentService):
        self.catalog = catalog
        self.inventory = inventory
        self.payment = payment
        self.orders: Dict[str, Dict] = {}
    
    def create_order(self, product_id: str, quantity: int, customer_id: str) -> Optional[str]:
        """Create new order with inventory and payment validation"""
        product = self.catalog.get_product(product_id)
        if not product:
            return None
            
        if not self.inventory.check_availability(product_id, quantity):
            return None
            
        order_id = f"ORD-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        total_amount = product.price * quantity
        
        if not self.payment.process_payment(customer_id, total_amount):
            return None
            
        self.inventory.reserve_stock(product_id, quantity)
        self.orders[order_id] = {
            'product_id': product_id,
            'quantity': quantity,
            'customer_id': customer_id,
            'total': total_amount,
            'status': 'pending'
        }
        return order_id
    
    def confirm_order(self, order_id: str) -> bool:
        """Confirm order after payment and inventory checks"""
        if order_id not in self.orders:
            return False
        self.orders[order_id]['status'] = 'confirmed'
        return True
    
    def get_order_status(self, order_id: str) -> Optional[str]:
        """Retrieve order status"""
        order = self.orders.get(order_id)
        return order['status'] if order else None