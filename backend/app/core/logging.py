import logging


class _HideOperationalQueryStrings(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5:
            client, method, target, protocol, status = args
            if isinstance(target, str):
                path, _, _ = target.partition("?")
                segments = path.split("/")
                if segments[:3] == ["", "api", "v1"] and len(segments) > 3:
                    if segments[3] in {"contacts", "conversations", "leads"}:
                        record.args = client, method, path, protocol, status
        return True


_operational_filter = _HideOperationalQueryStrings()


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logging.getLogger("app").setLevel(level)
    logging.getLogger("uvicorn.access").addFilter(_operational_filter)
