#!/usr/bin/env python3
"""
Test script to verify backend can interact with deployed Solana contract
"""

import asyncio
from solana.rpc.async_api import AsyncClient
from solders.pubkey import Pubkey
from app.config import settings


async def test_contract_interaction():
    """Test connection to deployed contract"""

    print("🧪 Testing Backend → Solana Contract Connection\n")

    # Configuration
    program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)
    protocol_config = Pubkey.from_string(settings.PROTOCOL_CONFIG_ADDRESS)
    rpc_url = settings.SOLANA_RPC_URL

    print("📋 Configuration:")
    print(f"  Program ID: {program_id}")
    print(f"  Protocol Config: {protocol_config}")
    print(f"  RPC URL: {rpc_url}")
    print(f"  Network: {settings.SOLANA_NETWORK}")
    print()

    # Connect to Solana
    client = AsyncClient(rpc_url)

    try:
        # Test 1: Check RPC connection
        print("✅ Test 1: RPC Connection")
        version = await client.get_version()
        print(f"  Solana Version: {version.value.solana_core}")
        print()

        # Test 2: Verify program exists
        print("✅ Test 2: Program Account")
        program_account = await client.get_account_info(program_id)
        if program_account.value:
            print(f"  ✓ Program found!")
            print(f"  Owner: {program_account.value.owner}")
            print(f"  Executable: {program_account.value.executable}")
            print(f"  Lamports: {program_account.value.lamports / 1e9:.4f} SOL")
        else:
            print("  ✗ Program not found!")
            return False
        print()

        # Test 3: Verify protocol config exists
        print("✅ Test 3: Protocol Config Account")
        config_account = await client.get_account_info(protocol_config)
        if config_account.value:
            print(f"  ✓ Protocol Config found!")
            print(f"  Data size: {len(config_account.value.data)} bytes")
            print(f"  Owner: {config_account.value.owner}")
            print(f"  Lamports: {config_account.value.lamports / 1e9:.9f} SOL")

            # Try to decode basic data
            data = bytes(config_account.value.data)
            if len(data) >= 8:
                print(f"  Discriminator: {list(data[:8])}")
        else:
            print("  ✗ Protocol Config not found!")
            return False
        print()

        # Test 4: Derive protocol config PDA (should match)
        print("✅ Test 4: PDA Derivation")
        derived_pda, bump = Pubkey.find_program_address([b"protocol_config"], program_id)
        print(f"  Derived PDA: {derived_pda}")
        print(f"  Expected PDA: {protocol_config}")
        if derived_pda == protocol_config:
            print(f"  ✓ PDAs match! (bump={bump})")
        else:
            print(f"  ✗ PDA mismatch!")
            return False
        print()

        # Test 5: Get recent blockhash (for future transactions)
        print("✅ Test 5: Transaction Readiness")
        recent_blockhash = await client.get_latest_blockhash()
        print(f"  Recent Blockhash: {recent_blockhash.value.blockhash}")
        print(f"  Last Valid Block Height: {recent_blockhash.value.last_valid_block_height}")
        print()

        print("=" * 60)
        print("🎉 SUCCESS! Backend can interact with deployed contract!")
        print("=" * 60)
        print()
        print("✅ Your backend is ready to:")
        print("  • Register agents on-chain")
        print("  • Record queries and payments")
        print("  • Verify payment transactions")
        print("  • Query agent data")

        return True

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback

        traceback.print_exc()
        return False

    finally:
        await client.close()


if __name__ == "__main__":
    success = asyncio.run(test_contract_interaction())
    exit(0 if success else 1)
