from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash, verify_password
from app.models.user import User, UserRole


class AuthService:
    @staticmethod
    async def ensure_default_admin(db: AsyncSession) -> None:
        admin_email = "admin@qq.com"
        admin_username = "admin"
        admin_password = "abcd1234"

        result = await db.execute(select(User).where(User.email == admin_email))
        user = result.scalar_one_or_none()
        if user is None:
            user = User(
                email=admin_email,
                hashed_password=get_password_hash(admin_password),
                full_name=admin_username,
                role=UserRole.admin,
            )
            db.add(user)
            await db.commit()
            return

        changed = False
        if user.role != UserRole.admin:
            user.role = UserRole.admin
            changed = True
        if not verify_password(admin_password, user.hashed_password):
            user.hashed_password = get_password_hash(admin_password)
            changed = True
        if changed:
            await db.commit()
