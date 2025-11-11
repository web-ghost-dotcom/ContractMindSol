"""
Solana IDL Utilities
Fetch and parse Solana program IDL for agent interaction
"""

from typing import Optional, Dict, Any, List
from solana.rpc.async_api import AsyncClient
from solders.pubkey import Pubkey
import json
import base64
from loguru import logger

from app.config import settings


async def fetch_idl_from_chain(program_id: Pubkey) -> Optional[Dict[str, Any]]:
    """
    Fetch IDL from on-chain IDL account

    The IDL account address is derived from the program ID:
    PDA with seeds: ["anchor:idl", program_id]
    """
    try:
        client = AsyncClient(settings.SOLANA_RPC_URL)

        # Derive IDL account PDA
        idl_account, _ = Pubkey.find_program_address([b"anchor:idl", bytes(program_id)], program_id)

        logger.info(f"Fetching IDL from account: {idl_account}")

        # Fetch account data
        response = await client.get_account_info(idl_account)
        await client.close()

        if not response.value or not response.value.data:
            logger.warning(f"IDL account not found for program {program_id}")
            return None

        # Parse IDL data (Anchor IDL format)
        # First 8 bytes are discriminator, then compressed IDL data
        account_data = bytes(response.value.data)

        if len(account_data) < 8:
            logger.error("IDL account data too short")
            return None

        # Skip discriminator (8 bytes) and decompress
        import zlib

        compressed_idl = account_data[8:]

        try:
            idl_json = zlib.decompress(compressed_idl).decode("utf-8")
            idl = json.loads(idl_json)
            logger.success(f"Successfully fetched IDL for {program_id}")
            return idl
        except Exception as e:
            logger.error(f"Failed to decompress/parse IDL: {e}")
            # Try parsing as raw JSON (uncompressed)
            try:
                idl = json.loads(account_data[8:].decode("utf-8"))
                logger.success(f"Successfully fetched uncompressed IDL for {program_id}")
                return idl
            except:
                return None

    except Exception as e:
        logger.error(f"Error fetching IDL from chain: {e}")
        return None


async def get_contract_mind_idl() -> Dict[str, Any]:
    """
    Get the ContractMind program IDL
    First tries to fetch from chain, falls back to local file
    """
    program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)

    # Try fetching from chain first
    idl = await fetch_idl_from_chain(program_id)

    if idl:
        return idl

    # Fallback to local IDL file (for development)
    logger.warning("Using local IDL file as fallback")
    try:
        import os

        idl_path = os.path.join(
            os.path.dirname(__file__), "../../solana-contracts/target/idl/contract_mind.json"
        )

        if os.path.exists(idl_path):
            with open(idl_path, "r") as f:
                return json.load(f)
        else:
            # Use embedded IDL as last resort
            return get_embedded_contract_mind_idl()

    except Exception as e:
        logger.error(f"Failed to load local IDL: {e}")
        return get_embedded_contract_mind_idl()


def get_embedded_contract_mind_idl() -> Dict[str, Any]:
    """
    Embedded ContractMind IDL for offline/fallback use
    """
    return {
        "address": settings.SOLANA_PROGRAM_ID,
        "metadata": {
            "name": "contract_mind",
            "version": "0.1.0",
            "spec": "0.1.0",
            "description": "ContractMind Agent Registry and Revenue Distribution on Solana",
        },
        "instructions": [
            {
                "name": "initialize_protocol",
                "discriminator": [188, 233, 252, 106, 134, 146, 202, 91],
                "accounts": [
                    {"name": "protocol_config", "writable": True},
                    {"name": "authority", "writable": True, "signer": True},
                    {"name": "system_program"},
                ],
                "args": [
                    {"name": "platform_wallet", "type": "pubkey"},
                    {"name": "agent_revenue_share", "type": "u8"},
                    {"name": "platform_revenue_share", "type": "u8"},
                    {"name": "llm_provider_revenue_share", "type": "u8"},
                ],
            },
            {
                "name": "register_agent",
                "discriminator": [
                    135,
                    157,
                    66,
                    195,
                    2,
                    113,
                    175,
                    30,
                ],  # Fixed: sha256("global:register_agent")[:8]
                "accounts": [
                    {"name": "agent", "writable": True},
                    {"name": "protocol_config", "writable": True},
                    {"name": "owner", "writable": True, "signer": True},
                    {"name": "system_program"},
                ],
                "args": [
                    {"name": "name", "type": "string"},
                    {"name": "description", "type": "string"},
                    {"name": "price_per_query", "type": "u64"},
                    {"name": "payment_wallet", "type": "pubkey"},
                ],
            },
            {
                "name": "record_query",
                "discriminator": [159, 63, 234, 212, 159, 159, 207, 89],
                "accounts": [
                    {"name": "query_record", "writable": True},
                    {"name": "agent", "writable": True},
                    {"name": "protocol_config", "writable": True},
                    {"name": "user", "writable": True, "signer": True},
                    {"name": "system_program"},
                ],
                "args": [
                    {"name": "query_type", "type": "string"},
                    {"name": "payment_amount", "type": "u64"},
                ],
            },
        ],
    }


def parse_idl_instructions(idl: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Parse IDL instructions into a simplified format
    Returns list of available functions with their signatures
    """
    instructions = []

    for ix in idl.get("instructions", []):
        instruction = {
            "name": ix.get("name"),
            "description": " ".join(ix.get("docs", [])) if ix.get("docs") else "",
            "discriminator": ix.get("discriminator"),
            "accounts": [
                {
                    "name": acc.get("name"),
                    "writable": acc.get("writable", False),
                    "signer": acc.get("signer", False),
                    "optional": acc.get("optional", False),
                }
                for acc in ix.get("accounts", [])
            ],
            "args": [
                {
                    "name": arg.get("name"),
                    "type": arg.get("type"),
                }
                for arg in ix.get("args", [])
            ],
        }
        instructions.append(instruction)

    return instructions


def format_instruction_signature(instruction: Dict[str, Any]) -> str:
    """
    Format an instruction as a function signature string
    Example: "register_agent(name: string, description: string, price_per_query: u64, payment_wallet: pubkey)"
    """
    args = ", ".join([f"{arg['name']}: {arg['type']}" for arg in instruction.get("args", [])])

    return f"{instruction['name']}({args})"


def get_instruction_discriminator(idl: Dict[str, Any], instruction_name: str) -> Optional[bytes]:
    """
    Extract the discriminator for a specific instruction from an IDL.
    Makes ContractMind work with ANY Anchor program!

    Args:
        idl: The program's IDL (Interface Definition Language)
        instruction_name: Name of the instruction (e.g., "register_agent")

    Returns:
        8-byte discriminator as bytes, or None if not found

    Example:
        >>> idl = {"instructions": [{"name": "register_agent", "discriminator": [86, 45, 163, 240, 65, 68, 235, 161]}]}
        >>> get_instruction_discriminator(idl, "register_agent")
        b'V-\\xa3\\xf0ADE\\xa1'
    """
    try:
        for instruction in idl.get("instructions", []):
            if instruction.get("name") == instruction_name:
                discriminator_list = instruction.get("discriminator")
                if discriminator_list and isinstance(discriminator_list, list):
                    if len(discriminator_list) == 8:
                        return bytes(discriminator_list)
                    else:
                        logger.warning(
                            f"Invalid discriminator length for {instruction_name}: "
                            f"expected 8 bytes, got {len(discriminator_list)}"
                        )
                        return None
                else:
                    logger.warning(f"No discriminator found for instruction {instruction_name}")
                    return None

        logger.warning(f"Instruction {instruction_name} not found in IDL")
        return None

    except Exception as e:
        logger.error(f"Error extracting discriminator for {instruction_name}: {e}")
        return None
