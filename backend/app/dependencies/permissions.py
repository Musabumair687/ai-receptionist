from typing import Annotated

from fastapi import Depends, HTTPException

from app.models import User

from .authentication import CurrentUser


def require_owner(user: CurrentUser) -> User:
    if user.role != "owner":
        raise HTTPException(status_code=403, detail="Owner permission required")
    return user


Owner = Annotated[User, Depends(require_owner)]
