import smtplib
from email.mime.text import MIMEText
from order_processing import OrderProcessor
from typing import Optional

class NotificationService:
    """Sends order-related notifications"""
    
    def __init__(self, smtp_server: str = "smtp.example.com", smtp_port: int = 587):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
    
    def send_order_confirmation(self, order_id: str, customer_email: str, order_processor: OrderProcessor) -> bool:
        """Send order confirmation email"""
        order = order_processor.get_order_status(order_id)
        if not order:
            return False
            
        try:
            msg = MIMEText(f"Your order {order_id} is {order}. Thank you for shopping with us!")
            msg['Subject'] = f"Order Confirmation: {order_id}"
            msg['From'] = "no-reply@ecommerce.example.com"
            msg['To'] = customer_email
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login("username", "password")
                server.send_message(msg)
            return True
        except smtplib.SMTPException:
            return False
    
    def send_payment_failure(self, customer_email: str, transaction_id: str) -> bool:
        """Notify customer of payment failure"""
        try:
            msg = MIMEText(f"Payment {transaction_id} failed. Please try again.")
            msg['Subject'] = "Payment Failure Notification"
            msg['From'] = "no-reply@ecommerce.example.com"
            msg['To'] = customer_email
            
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login("username", "password")
                server.send_message(msg)
            return True
        except smtplib.SMTPException:
            return False