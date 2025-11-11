"""
Simple migration script to add idl column to agents_cache table
Uses psycopg2 (synchronous) instead of asyncpg
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get database URL and convert to psycopg2 format
database_url = os.getenv("DATABASE_URL")
if database_url.startswith("postgresql+asyncpg://"):
    database_url = database_url.replace("postgresql+asyncpg://", "postgresql://")

print(f"🔍 Connecting to database...")

try:
    import psycopg2
    from psycopg2 import sql

    # Connect to database
    conn = psycopg2.connect(database_url)
    cursor = conn.cursor()

    print("✅ Connected to database")

    # Check if idl column exists
    cursor.execute(
        """
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name='agents_cache' AND column_name='idl'
    """
    )

    result = cursor.fetchone()

    if result:
        print("ℹ️  Column 'idl' already exists in agents_cache table")
    else:
        print("📝 Adding 'idl' column to agents_cache table...")

        # Add idl column
        cursor.execute(
            """
            ALTER TABLE agents_cache 
            ADD COLUMN IF NOT EXISTS idl JSONB
        """
        )

        conn.commit()
        print("✅ Successfully added 'idl' column!")

    # Verify the column exists
    cursor.execute(
        """
        SELECT column_name, data_type 
        FROM information_schema.columns 
        WHERE table_name='agents_cache' AND column_name IN ('abi', 'idl')
        ORDER BY column_name
    """
    )

    columns = cursor.fetchall()
    print("\n📊 Current schema for agents_cache:")
    for col in columns:
        print(f"  - {col[0]}: {col[1]}")

    cursor.close()
    conn.close()

    print("\n🎉 Migration completed successfully!")

except Exception as e:
    print(f"❌ Error: {e}")
    raise
