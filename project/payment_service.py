class PaymentService:
    """Manages payment processing and refunds"""
    
    def __init__(self):
        self.payment_gateway = "https://api.paymentgateway.example.com/v1"
        self.transactions: Dict[str, Dict] = {}
    
    def process_payment(self, customer_id: str, amount: float) -> bool:
        """Process payment through external gateway"""
        try:
            payload = {
                'customer_id': customer_id,
                'amount': amount,
                'transaction_id': str(uuid.uuid4())
            }
            response = requests.post(f"{self.payment_gateway}/pay", json=payload, timeout=5)
            response.raise_for_status()
            
            transaction_id = payload['transaction_id']
            self.transactions[transaction_id] = {
                'customer_id': customer_id,
                'amount': amount,
                'status': 'completed'
            }
            return True
        except requests.RequestException:
            return False
    
    def refund_payment(self, transaction_id: str) -> bool:
        """Process refund for a transaction"""
        if transaction_id not in self.transactions:
            return False
        try:
            response = requests.post(
                f"{self.payment_gateway}/refund",
                json={'transaction_id': transaction_id},
                timeout=5
            )
            response.raise_for_status()
            self.transactions[transaction_id]['status'] = 'refunded'
            return True
        except requests.RequestException:
            return False
    
    def get_transaction_details(self, transaction_id: str) -> Optional[Dict]:
        """Retrieve transaction information"""
        return self.transactions.get(transaction_id)