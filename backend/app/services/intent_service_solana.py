"""
Solana Intent Service for mapping user intents to Solana instructions
"""

from typing import Dict, Any, Optional, List
from loguru import logger
import hashlib
import struct

from app.models.schemas import ParsedIntent, TransactionRequest
from app.services.blockchain_service_solana import SolanaBlockchainService
from app.db.session import get_db_connection
from app.db.models import AgentCacheModel
from app.utils.idl_utils import parse_idl_instructions


class SolanaIntentService:
    """Service for processing intents and mapping to Solana instructions"""

    def __init__(self, blockchain_service: SolanaBlockchainService):
        self.blockchain = blockchain_service

    def _get_instruction_discriminator(self, instruction_name: str) -> bytes:
        """
        Calculate Anchor instruction discriminator.
        Discriminator = first 8 bytes of SHA256("global:{instruction_name}")

        Args:
            instruction_name: Name of the instruction (e.g., "transfer", "stake")

        Returns:
            8-byte discriminator
        """
        preimage = f"global:{instruction_name}".encode("utf-8")
        hash_result = hashlib.sha256(preimage).digest()
        return hash_result[:8]

    async def process_intent(self, intent: ParsedIntent, user_address: str) -> TransactionRequest:
        """
        Process parsed intent and create Solana transaction request.

        Steps:
        1. Look up agent/program
        2. Fetch program IDL
        3. Map action to instruction
        4. Encode instruction data
        5. Return transaction request

        Args:
            intent: Parsed user intent
            user_address: Solana address of the user

        Returns:
            TransactionRequest with Solana instruction details
        """
        try:
            # 1. Find agent by protocol name
            agent = await self._find_agent_by_name(intent.protocol)

            if not agent:
                raise ValueError(f"Protocol '{intent.protocol}' not found")

            program_id = agent["target_address"]

            # 2. Fetch program IDL
            idl = await self.blockchain.get_program_idl(program_id)

            if not idl:
                raise ValueError(f"IDL not found for program {program_id}")

            # 3. Map action to instruction
            instruction_info = await self._map_action_to_instruction(intent.action, idl, agent)

            if not instruction_info:
                raise ValueError(f"Instruction '{intent.action}' not found in program IDL")

            # 4. Encode instruction data
            instruction_data = await self._encode_instruction_data(
                intent, instruction_info, user_address
            )

            # 5. Determine required accounts
            accounts = await self._determine_accounts(
                intent, instruction_info, user_address, program_id
            )

            # Return transaction request for Solana
            return TransactionRequest(
                to=program_id,
                data=instruction_data.hex(),
                value="0",  # Solana doesn't have value field
                from_=user_address,
                gasLimit="0",  # Solana uses compute units
                explanation=f"Execute {instruction_info['name']} on {agent['name']}",
                functionName=instruction_info["name"],
                params=intent.parameters,
                accounts=accounts,  # Solana-specific: account list
                requiresApproval=instruction_info.get("requiresApproval", True),
                executionMode="direct",  # Solana doesn't have hub concept
            )

        except Exception as e:
            logger.error(f"Error processing intent: {e}")
            raise

    async def _find_agent_by_name(self, protocol_name: str) -> Optional[Dict[str, Any]]:
        """
        Find agent/program by name from database.

        Args:
            protocol_name: Name of the protocol/agent

        Returns:
            Agent data dict or None
        """
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT agent_id, target_address, name, description, idl, active
                    FROM agents
                    WHERE LOWER(name) = LOWER(%s) AND active = TRUE
                    LIMIT 1
                    """,
                    (protocol_name,),
                )

                row = cursor.fetchone()
                if row:
                    return {
                        "agent_id": row[0],
                        "target_address": row[1],
                        "name": row[2],
                        "description": row[3],
                        "idl": row[4],
                        "active": row[5],
                    }

                return None

        except Exception as e:
            logger.error(f"Error finding agent: {e}")
            return None

    async def _map_action_to_instruction(
        self, action: str, idl: Dict[str, Any], agent: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Map user action to Solana instruction from IDL.

        Args:
            action: User action (e.g., "transfer", "stake", "swap")
            idl: Program IDL
            agent: Agent data

        Returns:
            Instruction info dict or None
        """
        try:
            instructions = parse_idl_instructions(idl)

            # Try exact match first
            for instruction in instructions:
                if instruction["name"].lower() == action.lower():
                    return instruction

            # Try fuzzy matching
            action_lower = action.lower()
            for instruction in instructions:
                instruction_name_lower = instruction["name"].lower()
                if action_lower in instruction_name_lower or instruction_name_lower in action_lower:
                    logger.info(f"Fuzzy matched '{action}' to instruction '{instruction['name']}'")
                    return instruction

            # Check common aliases
            action_aliases = {
                "send": ["transfer", "send_tokens"],
                "deposit": ["stake", "deposit"],
                "withdraw": ["unstake", "withdraw"],
                "buy": ["swap", "exchange"],
                "sell": ["swap", "exchange"],
            }

            if action_lower in action_aliases:
                for alias in action_aliases[action_lower]:
                    for instruction in instructions:
                        if instruction["name"].lower() == alias:
                            logger.info(
                                f"Matched alias '{action}' to instruction '{instruction['name']}'"
                            )
                            return instruction

            logger.warning(f"No matching instruction found for action '{action}'")
            return None

        except Exception as e:
            logger.error(f"Error mapping action to instruction: {e}")
            return None

    async def _encode_instruction_data(
        self, intent: ParsedIntent, instruction_info: Dict[str, Any], user_address: str
    ) -> bytes:
        """
        Encode Solana instruction data using Borsh serialization.

        Format: [8-byte discriminator][serialized arguments]

        Args:
            intent: Parsed intent
            instruction_info: Instruction metadata from IDL
            user_address: User's Solana address

        Returns:
            Encoded instruction data
        """
        try:
            # Get discriminator for this instruction
            discriminator = self._get_instruction_discriminator(instruction_info["name"])

            # Start with discriminator
            data = bytearray(discriminator)

            # Encode arguments based on IDL types
            # This is simplified - production should use proper Borsh serialization
            for arg in instruction_info.get("args", []):
                arg_name = arg["name"]
                arg_type = arg["type"]
                arg_value = intent.parameters.get(arg_name)

                if arg_value is None:
                    logger.warning(f"Missing argument '{arg_name}' for instruction")
                    continue

                # Encode based on type
                encoded = self._encode_arg(arg_value, arg_type)
                data.extend(encoded)

            return bytes(data)

        except Exception as e:
            logger.error(f"Error encoding instruction data: {e}")
            raise

    def _encode_arg(self, value: Any, arg_type: Any) -> bytes:
        """
        Encode a single argument based on its Solana type.

        This is a simplified version. Production should use proper Borsh library.

        Args:
            value: The value to encode
            arg_type: The Solana type (string, u64, etc.)

        Returns:
            Encoded bytes
        """
        # Handle string types
        if isinstance(arg_type, str):
            if arg_type == "string":
                # String: [4-byte length][utf8 bytes]
                value_bytes = str(value).encode("utf-8")
                return struct.pack("<I", len(value_bytes)) + value_bytes
            elif arg_type in ["u8", "u16", "u32", "u64", "u128"]:
                # Unsigned integers
                type_map = {
                    "u8": ("B", 1),
                    "u16": ("<H", 2),
                    "u32": ("<I", 4),
                    "u64": ("<Q", 8),
                    "u128": ("<QQ", 16),  # Simplified
                }
                fmt, _ = type_map.get(arg_type, ("<Q", 8))
                return struct.pack(fmt, int(value))
            elif arg_type in ["i8", "i16", "i32", "i64", "i128"]:
                # Signed integers
                type_map = {
                    "i8": ("b", 1),
                    "i16": ("<h", 2),
                    "i32": ("<i", 4),
                    "i64": ("<q", 8),
                    "i128": ("<qq", 16),  # Simplified
                }
                fmt, _ = type_map.get(arg_type, ("<q", 8))
                return struct.pack(fmt, int(value))
            elif arg_type == "bool":
                return struct.pack("?", bool(value))
            elif arg_type == "pubkey" or arg_type == "publicKey":
                # Public key: 32 bytes
                # Assuming value is base58 string, we'd need to decode it
                # For now, just pad/truncate to 32 bytes
                import base58

                try:
                    return base58.b58decode(str(value))
                except:
                    # Fallback: just use placeholder
                    return b"\x00" * 32

        # Handle complex types
        elif isinstance(arg_type, dict):
            if "vec" in arg_type:
                # Vector: [4-byte length][elements]
                inner_type = arg_type["vec"]
                if not isinstance(value, list):
                    value = [value]
                result = struct.pack("<I", len(value))
                for item in value:
                    result += self._encode_arg(item, inner_type)
                return result
            elif "option" in arg_type:
                # Option: [1-byte discriminator][value if Some]
                if value is None:
                    return b"\x00"  # None
                else:
                    inner_type = arg_type["option"]
                    return b"\x01" + self._encode_arg(value, inner_type)

        # Default: return empty bytes
        logger.warning(f"Unknown type {arg_type}, using empty bytes")
        return b""

    async def _determine_accounts(
        self,
        intent: ParsedIntent,
        instruction_info: Dict[str, Any],
        user_address: str,
        program_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Determine the accounts required for this instruction.

        Args:
            intent: Parsed intent
            instruction_info: Instruction metadata from IDL
            user_address: User's Solana address
            program_id: Program ID

        Returns:
            List of account metadata dicts
        """
        accounts = []

        # Extract accounts from IDL if available
        idl_accounts = instruction_info.get("accounts", [])

        for account in idl_accounts:
            account_meta = {
                "name": account.get("name", ""),
                "isSigner": account.get("isSigner", False),
                "isWritable": account.get("isMut", False),
                "pubkey": None,  # Will be determined at runtime
            }

            # Try to determine pubkey based on account name
            account_name_lower = account.get("name", "").lower()
            if account_name_lower in ["signer", "user", "owner", "authority"]:
                account_meta["pubkey"] = user_address

            accounts.append(account_meta)

        return accounts


# Global instance
solana_intent_service = SolanaIntentService
