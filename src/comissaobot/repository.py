from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

from .models import Offer, OfferLearningStats, RankedOffer, StoredOffer


class OfferRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS offers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    title TEXT NOT NULL,
                    product_url TEXT NOT NULL,
                    affiliate_url TEXT NOT NULL,
                    category TEXT,
                    fingerprint TEXT,
                    short_code TEXT,
                    short_url TEXT,
                    image_url TEXT,
                    current_price REAL NOT NULL,
                    original_price REAL,
                    discount_percent REAL NOT NULL,
                    keyword TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message_text TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    review_message_id INTEGER,
                    decision_at TEXT,
                    historical_score REAL NOT NULL DEFAULT 0,
                    rank_score REAL
                )
                """
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_offers_url ON offers(product_url)"
            )
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(offers)").fetchall()
            }
            if "short_code" not in columns:
                connection.execute("ALTER TABLE offers ADD COLUMN short_code TEXT")
            if "short_url" not in columns:
                connection.execute("ALTER TABLE offers ADD COLUMN short_url TEXT")
            if "category" not in columns:
                connection.execute("ALTER TABLE offers ADD COLUMN category TEXT")
            if "fingerprint" not in columns:
                connection.execute("ALTER TABLE offers ADD COLUMN fingerprint TEXT")
            if "decision_at" not in columns:
                connection.execute("ALTER TABLE offers ADD COLUMN decision_at TEXT")
            if "historical_score" not in columns:
                connection.execute(
                    "ALTER TABLE offers ADD COLUMN historical_score REAL NOT NULL DEFAULT 0"
                )
            if "rank_score" not in columns:
                connection.execute("ALTER TABLE offers ADD COLUMN rank_score REAL")
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_offers_short_code ON offers(short_code)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_offers_fingerprint ON offers(fingerprint)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_offers_status_category ON offers(status, category)"
            )

    def exists_by_url(self, product_url: str) -> bool:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM offers WHERE product_url = ? LIMIT 1",
                (product_url,),
            ).fetchone()
        return row is not None

    def exists_by_fingerprint(self, fingerprint: str | None) -> bool:
        if not fingerprint:
            return False
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM offers WHERE fingerprint = ? LIMIT 1",
                (fingerprint,),
            ).fetchone()
        return row is not None

    def add_pending(
        self,
        offer: Offer,
        affiliate_url: str,
        message_text: str,
    ) -> int:
        created_at = datetime.utcnow().isoformat()
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO offers (
                    source, title, product_url, affiliate_url, image_url,
                    current_price, original_price, discount_percent, keyword,
                    category, fingerprint, historical_score, rank_score,
                    status, message_text, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    offer.source,
                    offer.title,
                    offer.product_url,
                    affiliate_url,
                    offer.image_url,
                    offer.current_price,
                    offer.original_price,
                    offer.discount_percent,
                    offer.keyword,
                    offer.category,
                    offer.fingerprint,
                    offer.historical_score,
                    offer.rank_score,
                    message_text,
                    created_at,
                ),
            )
            return int(cursor.lastrowid)

    def set_short_link(self, offer_id: int, short_code: str, short_url: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE offers SET short_code = ?, short_url = ? WHERE id = ?",
                (short_code, short_url, offer_id),
            )

    def update_affiliate_payload(
        self,
        offer_id: int,
        affiliate_url: str,
        message_text: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE offers SET affiliate_url = ?, message_text = ? WHERE id = ?",
                (affiliate_url, message_text, offer_id),
            )

    def get_by_short_code(self, short_code: str) -> StoredOffer | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM offers WHERE short_code = ?",
                (short_code,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_offer(row)

    def set_review_message_id(self, offer_id: int, review_message_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE offers SET review_message_id = ? WHERE id = ?",
                (review_message_id, offer_id),
            )

    def update_status(self, offer_id: int, status: str) -> None:
        decision_at = datetime.utcnow().isoformat() if status in {"approved", "rejected"} else None
        with self._connect() as connection:
            connection.execute(
                "UPDATE offers SET status = ?, decision_at = COALESCE(?, decision_at) WHERE id = ?",
                (status, decision_at, offer_id),
            )

    def get_learning_stats(
        self,
        fingerprint: str | None,
        category: str | None,
    ) -> OfferLearningStats:
        with self._connect() as connection:
            reviewed_count = 0
            approved_count = 0
            rejected_count = 0

            if fingerprint:
                row = connection.execute(
                    """
                    SELECT
                        COUNT(*) AS reviewed_count,
                        SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved_count,
                        SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected_count
                    FROM offers
                    WHERE fingerprint = ? AND status IN ('approved', 'rejected')
                    """,
                    (fingerprint,),
                ).fetchone()
                if row is not None:
                    reviewed_count += row["reviewed_count"] or 0
                    approved_count += row["approved_count"] or 0
                    rejected_count += row["rejected_count"] or 0

            if category:
                row = connection.execute(
                    """
                    SELECT
                        COUNT(*) AS reviewed_count,
                        SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved_count,
                        SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END) AS rejected_count
                    FROM offers
                    WHERE category = ? AND status IN ('approved', 'rejected')
                    """,
                    (category,),
                ).fetchone()
                if row is not None:
                    reviewed_count += row["reviewed_count"] or 0
                    approved_count += row["approved_count"] or 0
                    rejected_count += row["rejected_count"] or 0

        return OfferLearningStats(
            reviewed_count=reviewed_count,
            approved_count=approved_count,
            rejected_count=rejected_count,
        )

    def top_ranked_offers(self, limit: int = 10) -> list[RankedOffer]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    title,
                    source,
                    category,
                    keyword,
                    AVG(CASE WHEN status = 'approved' THEN 1.0 ELSE 0.0 END) AS approval_rate,
                    SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) AS approved_count,
                    AVG(COALESCE(rank_score, 0)) AS average_score
                FROM offers
                WHERE status IN ('approved', 'rejected')
                GROUP BY fingerprint, title, source, category, keyword
                HAVING COUNT(*) >= 1
                ORDER BY approved_count DESC, approval_rate DESC, average_score DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            RankedOffer(
                title=row["title"],
                source=row["source"],
                category=row["category"],
                keyword=row["keyword"],
                approval_rate=row["approval_rate"] or 0.0,
                approved_count=row["approved_count"] or 0,
                average_score=row["average_score"] or 0.0,
            )
            for row in rows
        ]

    def get_expired_pending(self, older_than_iso: str) -> list[StoredOffer]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT * FROM offers
                WHERE status = 'pending' AND created_at <= ?
                ORDER BY id
                """,
                (older_than_iso,),
            ).fetchall()
        return [self._row_to_offer(row) for row in rows]

    def bulk_update_status(self, offer_ids: list[int], status: str) -> None:
        if not offer_ids:
            return
        placeholders = ",".join("?" for _ in offer_ids)
        with self._connect() as connection:
            connection.execute(
                f"UPDATE offers SET status = ? WHERE id IN ({placeholders})",
                [status, *offer_ids],
            )

    def get(self, offer_id: int) -> StoredOffer | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM offers WHERE id = ?",
                (offer_id,),
            ).fetchone()
        if row is None:
            return None
        return self._row_to_offer(row)

    def _row_to_offer(self, row: sqlite3.Row) -> StoredOffer:
        return StoredOffer(
            id=row["id"],
            source=row["source"],
            title=row["title"],
            product_url=row["product_url"],
            affiliate_url=row["affiliate_url"],
            category=row["category"],
            fingerprint=row["fingerprint"],
            short_code=row["short_code"],
            short_url=row["short_url"],
            image_url=row["image_url"],
            current_price=row["current_price"],
            original_price=row["original_price"],
            discount_percent=row["discount_percent"],
            keyword=row["keyword"],
            status=row["status"],
            message_text=row["message_text"],
            created_at=datetime.fromisoformat(row["created_at"]),
            review_message_id=row["review_message_id"],
            decision_at=datetime.fromisoformat(row["decision_at"]) if row["decision_at"] else None,
            historical_score=row["historical_score"] or 0.0,
            rank_score=row["rank_score"],
        )
