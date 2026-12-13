import hashlib
import json
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from .chunking import split_markdown


@dataclass(frozen=True)
class Chunk:
    id: str
    source_id: str
    version: str
    text: str
    title: str = ""
    heading: str = ""
    synthetic: bool = False
    requires_practitioner_review: bool = False
    approval_status: str = ""
    approved_by_role: str = ""
    clinically_sensitive: bool = False
    related_document_ids: tuple[str, ...] = ()
    related_service_ids: tuple[str, ...] = ()
    related_policy_ids: tuple[str, ...] = ()


def _read(root: Path, locator: str) -> bytes:
    path = (root / locator).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Knowledge source is outside the corpus directory")
    return path.read_bytes()


def _records(root: Path, locator: str, key: str) -> list[dict]:
    records = json.loads(_read(root, locator))[key]
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        raise ValueError(f"Invalid records in {locator}")
    return records


def _chunks(source_id: str, version: str, title: str, text: str) -> list[Chunk]:
    return [
        Chunk(
            hashlib.sha256(json.dumps([source_id, version, n, piece]).encode()).hexdigest(),
            source_id, version, piece, title, heading,
        )
        for n, (heading, piece) in enumerate(split_markdown(title, text))
    ]


def prepare_demo(root: Path, *, synthetic_demo: bool = False) -> tuple[list[Chunk], list[str]]:
    root = root.resolve()
    documents = _records(
        root, "knowledge_documents/document_manifest.json", "documents"
    )
    promotions = _records(root, "promotions/promotions.json", "promotions")
    if synthetic_demo and any(doc.get("synthetic") is not True for doc in documents):
        raise ValueError("Synthetic demo mode requires every document to be marked synthetic")
    chunks: list[Chunk] = []
    held: list[str] = []
    seen: set[str] = set()
    offer_markers = [
        str(p[field]).casefold()
        for p in promotions
        for field in ("promotion_id", "name")
        if p.get(field)
    ]
    blocked_ids = {
        row["document_id"]
        for row in documents
        if row.get("requires_practitioner_review") is not False
        or row.get("approval_status") != "approved"
    }
    for doc in documents:
        identifier = doc["document_id"]
        if not re.fullmatch(r"DOC-[0-9]+", identifier) or identifier in seen:
            raise ValueError("Invalid or duplicate document ID")
        seen.add(identifier)
        body = _read(root, doc["file"])
        # Validate the Markdown artifact and confirm the manifest's content copy agrees.
        text = body.decode("utf-8").replace("\r\n", "\n")
        manifest_content = doc["content"]
        expected = doc["content_sha256"]
        common = manifest_content.strip()
        if hashlib.sha256(text.encode()).hexdigest() != expected:
            raise ValueError(f"Manifest checksum mismatch for {identifier}")
        if common not in text:
            raise ValueError(f"Document does not match manifest for {identifier}")
        lowered = common.casefold()
        references = tuple(sorted(set(re.findall(r"\bDOC-\d+\b", common)) - {identifier}))
        if (
            doc.get("approval_status") != "approved"
            or (not synthetic_demo and (
                identifier in blocked_ids or bool(blocked_ids.intersection(references))
            ))
            or any(marker in lowered for marker in offer_markers)
        ):
            held.append(identifier)
            continue
        if type(doc.get("requires_practitioner_review")) is not bool:
            raise ValueError(f"Invalid practitioner review metadata for {identifier}")
        if not isinstance(doc.get("approved_by_role", ""), str) or type(doc.get("clinically_sensitive", False)) is not bool:
            raise ValueError(f"Invalid approval or sensitivity metadata for {identifier}")
        metadata = {
            "synthetic": doc.get("synthetic") is True,
            "requires_practitioner_review": doc["requires_practitioner_review"],
            "approval_status": doc["approval_status"],
            "approved_by_role": doc.get("approved_by_role", ""),
            "clinically_sensitive": doc.get("clinically_sensitive", False),
            "related_document_ids": references,
        }
        for key in ("related_service_ids", "related_policy_ids"):
            values = doc.get(key, [])
            if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
                raise ValueError(f"Invalid {key} metadata for {identifier}")
            metadata[key] = tuple(values)
        chunks.extend(
            replace(chunk, **metadata)
            for chunk in _chunks(identifier, doc["version"], doc["title"], common)
        )
    return chunks, held


def promotion_records(root: Path, *, as_of: date, history: bool = False) -> list[dict]:
    """Use a clinic-local date. History must be explicitly requested by the caller."""
    items = _records(root.resolve(), "promotions/promotions.json", "promotions")
    result = []
    for item in items:
        start = date.fromisoformat(item["start_date"])
        end = date.fromisoformat(item["end_date"])
        if end < start:
            raise ValueError("Invalid promotion date range")
        if history and end < as_of:
            result.append({**item, "status": "expired"})
        elif not history and start <= as_of <= end:
            result.append({**item, "status": "active"})
    return result
