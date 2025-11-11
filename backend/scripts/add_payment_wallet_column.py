"""
Migration script: Add payment_wallet column to agents_cache table

This adds a column to store the wallet address where payments should be sent
when users interact with the agent via x402 protected endpoints.

Run with: python scripts/add_payment_wallet_column.py
"""

import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from app.db.session import get_db_connection, init_db_pool
from loguru import logger


def add_payment_wallet_column():
    """Add payment_wallet column to agents_cache table"""

    init_db_pool()

    with get_db_connection() as conn:
        cursor = conn.cursor()

    try:
        # Check if column already exists
        cursor.execute(
            """
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'agents_cache' 
            AND column_name = 'payment_wallet'
        """
        )

        if cursor.fetchone():
            logger.info("✅ payment_wallet column already exists in agents_cache table")
            return

        # Add the column
        logger.info("Adding payment_wallet column to agents_cache table...")
        cursor.execute(
            """
            ALTER TABLE agents_cache 
            ADD COLUMN payment_wallet VARCHAR(100);
        """
        )

        conn.commit()
        logger.success("✅ Successfully added payment_wallet column to agents_cache table")

        # Show table structure
        cursor.execute(
            """
            SELECT column_name, data_type, character_maximum_length 
            FROM information_schema.columns 
            WHERE table_name = 'agents_cache'
            ORDER BY ordinal_position
        """
        )

        logger.info("Current agents_cache table structure:")
        for row in cursor.fetchall():
            col_name, data_type, max_length = row
            length_info = f"({max_length})" if max_length else ""
            logger.info(f"  - {col_name}: {data_type}{length_info}")

    except Exception as e:
        conn.rollback()
        logger.error(f"❌ Failed to add payment_wallet column: {e}")
        raise
    finally:
        cursor.close()


if __name__ == "__main__":
    logger.info("🔄 Starting migration: Add payment_wallet column")
    add_payment_wallet_column()
    logger.info("✅ Migration complete!")
