#!/usr/bin/env python3
"""
Database migration: Add IDL column to agents_cache table
Migrates from EVM (ABI) to Solana (IDL) support
"""

import asyncpg
import asyncio
from loguru import logger
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings


async def migrate():
    """Add idl column to agents_cache table"""

    print("🔄 Starting database migration: Add IDL column\n")

    # Connect to database
    try:
        conn = await asyncpg.connect(settings.database_url)
        print(f"✅ Connected to database: {settings.host}")
    except Exception as e:
        print(f"❌ Failed to connect to database: {e}")
        return False

    try:
        # Check if idl column already exists
        result = await conn.fetchval(
            """
            SELECT EXISTS (
                SELECT FROM information_schema.columns 
                WHERE table_name='agents_cache' 
                AND column_name='idl'
            );
        """
        )

        if result:
            print("⚠️  Column 'idl' already exists in agents_cache table")
            print("✅ Migration already applied\n")
            return True

        # Add the idl column
        print("📝 Adding 'idl' column to agents_cache table...")
        await conn.execute(
            """
            ALTER TABLE agents_cache 
            ADD COLUMN IF NOT EXISTS idl JSONB;
        """
        )
        print("✅ Column added successfully\n")

        # Verify the column was added
        result = await conn.fetchval(
            """
            SELECT EXISTS (
                SELECT FROM information_schema.columns 
                WHERE table_name='agents_cache' 
                AND column_name='idl'
            );
        """
        )

        if result:
            print("✅ Migration completed successfully!")
            print("\n📊 Table structure updated:")
            print("   - agents_cache now has 'idl' column (JSONB)")
            print("   - Compatible with both Solana IDL and EVM ABI formats")
            return True
        else:
            print("❌ Failed to verify column addition")
            return False

    except Exception as e:
        print(f"❌ Migration failed: {e}")
        return False
    finally:
        await conn.close()
        print("\n🔌 Database connection closed")


if __name__ == "__main__":
    success = asyncio.run(migrate())
    sys.exit(0 if success else 1)
