"""Entidades do projeto: uma classe por tabela do banco, com os mesmos campos das migrações."""

from .admin_password_resets import AdminPasswordReset
from .admin_sessions import AdminSession
from .admins import Admin
from .audit_logs import AuditLog
from .banners import Banner
from .card_payments import CardPayment
from .categories import Category
from .customer_accounts import CustomerAccount
from .customer_email_verifications import CustomerEmailVerification
from .customer_password_resets import CustomerPasswordReset
from .customer_sessions import CustomerSession
from .customers import Customer
from .news import News
from .order_events import OrderEvent
from .orders import Order
from .pages import Page
from .policies import Policy
from .policy_versions import PolicyVersion
from .products import Product
from .quote_requests import QuoteRequest
from .review_helpful_votes import ReviewHelpfulVote
from .reviews import Review
from .store_settings import StoreSetting

ALL_ENTITIES = (
    Admin,
    AdminSession,
    AdminPasswordReset,
    AuditLog,
    Banner,
    CardPayment,
    Category,
    CustomerAccount,
    CustomerEmailVerification,
    CustomerPasswordReset,
    CustomerSession,
    Customer,
    News,
    OrderEvent,
    Order,
    Page,
    Policy,
    PolicyVersion,
    Product,
    QuoteRequest,
    ReviewHelpfulVote,
    Review,
    StoreSetting,
)

__all__ = [
    "ALL_ENTITIES",
    "Admin",
    "AdminPasswordReset",
    "AdminSession",
    "AuditLog",
    "Banner",
    "CardPayment",
    "Category",
    "Customer",
    "CustomerAccount",
    "CustomerEmailVerification",
    "CustomerPasswordReset",
    "CustomerSession",
    "News",
    "Order",
    "OrderEvent",
    "Page",
    "Policy",
    "PolicyVersion",
    "Product",
    "QuoteRequest",
    "Review",
    "ReviewHelpfulVote",
    "StoreSetting",
]
