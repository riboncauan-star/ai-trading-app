"""全モデルを import し、Base.metadata と Alembic の autogenerate に登録する。"""

from app.db.base import Base
from app.models.adjustment_history import AdjustmentHistory, AdjustmentMode
from app.models.allocation_result import AllocationResult
from app.models.allocation_rule import DEFAULT_RULE_NAME, AllocationRule
from app.models.allocation_rule_item import AllocationRuleItem
from app.models.api_client import ApiClient, ApiClientStatus
from app.models.api_key import ApiKey
from app.models.auth_session import AuthSession
from app.models.category import Category
from app.models.password_reset_token import PasswordResetToken
from app.models.salary_entry import SalaryEntry
from app.models.user import User, UserStatus

__all__ = [
    "Base",
    "AdjustmentHistory",
    "AdjustmentMode",
    "AllocationResult",
    "AllocationRule",
    "AllocationRuleItem",
    "ApiClient",
    "ApiClientStatus",
    "ApiKey",
    "AuthSession",
    "Category",
    "DEFAULT_RULE_NAME",
    "PasswordResetToken",
    "SalaryEntry",
    "User",
    "UserStatus",
]
