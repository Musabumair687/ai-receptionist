from fastapi import HTTPException


def missing(resource: str) -> HTTPException:
    return HTTPException(404, detail=f"{resource} not found")


def conflict(code: str, message: str, **details) -> HTTPException:
    return HTTPException(409, detail={"code": code, "message": message, **details})
