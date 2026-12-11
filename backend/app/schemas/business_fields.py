from typing import Annotated

from pydantic import AfterValidator


def _postgres_text(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Text cannot include a null character")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("Text must be valid Unicode") from None
    return value


BusinessText = Annotated[str, AfterValidator(_postgres_text)]
