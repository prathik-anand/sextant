"""Receipt creation, storage, and re-derivation."""
from __future__ import annotations

import hashlib
import secrets
from typing import Optional

from .schema import Receipt, ReceiptVerification, utcnow_iso


def make_receipt(
    *,
    cell_id: str,
    value: object,
    source_url: str,
    page_html: str,
    quoted_span: str,
    extraction_method: str,
    provider: str,
) -> Receipt:
    rid = "rcpt_" + secrets.token_hex(6)
    return Receipt(
        id=rid,
        cell_id=cell_id,
        value=value,
        source_url=source_url,
        page_hash="sha256:" + hashlib.sha256(page_html.encode("utf-8")).hexdigest(),
        extraction_method=extraction_method,
        quoted_span=quoted_span,
        provider=provider,
    )


def hash_page(page_html: str) -> str:
    return "sha256:" + hashlib.sha256(page_html.encode("utf-8")).hexdigest()


class ReceiptStore:
    """In-memory store. Persistent across requests but rebuilt on restart."""

    def __init__(self) -> None:
        self._by_id: dict[str, Receipt] = {}

    def add(self, receipt: Receipt) -> None:
        self._by_id[receipt.id] = receipt

    def add_many(self, receipts: list[Receipt]) -> None:
        for r in receipts:
            self.add(r)

    def get(self, receipt_id: str) -> Optional[Receipt]:
        return self._by_id.get(receipt_id)

    def all(self) -> list[Receipt]:
        return list(self._by_id.values())

    def __len__(self) -> int:
        return len(self._by_id)


def diff_summary(
    original_html: str,
    current_html: str,
    quoted_span: str,
    *,
    hashes_match: bool = False,
) -> str:
    """Human-readable diff for the demo. Reports drift in three cases:

    - hashes match → "no change" (preferred when caller can verify hashes)
    - quoted span still present but bytes differ → page changed, value intact
    - quoted span gone → value no longer derivable from this URL
    """
    if hashes_match:
        return "no change"
    span_present = bool(quoted_span) and quoted_span in current_html
    if span_present:
        return "page changed since first fetch, quoted span still intact"
    return "quoted span no longer present in current page"


def verify(
    receipt: Receipt,
    *,
    current_html: str,
    current_extracted_value: object,
    original_html: Optional[str] = None,
) -> ReceiptVerification:
    """Re-derive a receipt: re-fetched HTML + freshly-extracted value.

    Drift is detected when either (a) the page hash changed, or (b) the
    extracted value changed.
    """
    current_hash = hash_page(current_html)
    drift = (current_hash != receipt.page_hash) or (
        current_extracted_value != receipt.value
    )
    return ReceiptVerification(
        receipt_id=receipt.id,
        original_value=receipt.value,
        current_value=current_extracted_value,
        drift_detected=drift,
        page_hash_original=receipt.page_hash,
        page_hash_current=current_hash,
        diff_summary=diff_summary(
            original_html or "",
            current_html,
            receipt.quoted_span,
            hashes_match=(current_hash == receipt.page_hash),
        ),
        re_fetched_at=utcnow_iso(),
    )
