"""
Solana blockchain service for program interactions
"""

from typing import List, Optional, Dict, Any
from loguru import logger
from solders.pubkey import Pubkey
import base64

from app.blockchain.solana_client import solana_client
from app.utils.idl_utils import get_contract_mind_idl, parse_idl_instructions, fetch_idl_from_chain
from app.models.schemas import (
    AgentResponse,
    TransactionEvent,
    AgentFunction,
    FunctionInput,
    FunctionOutput,
)
from app.db.session import get_db_connection
from app.db.models import AgentCacheModel, AgentFunctionAuthorizationModel
from app.config import settings


class SolanaBlockchainService:
    """Service for Solana blockchain interactions"""

    def __init__(self):
        self.client = solana_client

    def parse_idl_functions(self, idl: Dict[str, Any], agent_id: str = None) -> List[AgentFunction]:
        """
        Parse Solana IDL and extract instruction information with authorization status.

        Args:
            idl: The Anchor IDL dictionary
            agent_id: Optional agent ID to check authorization status

        Returns:
            List of AgentFunction objects with instruction details
        """
        if not idl:
            return []

        # Get authorization status from database if agent_id provided
        authorizations = {}
        if agent_id:
            try:
                with get_db_connection() as conn:
                    authorizations = AgentFunctionAuthorizationModel.get_authorizations(
                        conn, agent_id
                    )
            except Exception as e:
                logger.error(f"Error fetching authorizations: {e}")

        functions = []

        # Parse instructions from IDL
        try:
            instructions = parse_idl_instructions(idl)

            for instruction in instructions:
                try:
                    func_name = instruction.get("name", "")

                    # Convert IDL args to FunctionInput format
                    inputs = []
                    for arg in instruction.get("args", []):
                        inputs.append(
                            FunctionInput(
                                name=arg.get("name", ""),
                                type=self._format_solana_type(arg.get("type", {})),
                            )
                        )

                    # Solana instructions don't have return values in the same way
                    # They modify account state, so outputs are implicit
                    outputs = []

                    # All Solana instructions are state-mutating (write to accounts)
                    func = AgentFunction(
                        name=func_name,
                        inputs=inputs,
                        outputs=outputs,
                        stateMutability="nonpayable",  # Solana equivalent
                        authorized=authorizations.get(func_name, False),
                    )
                    functions.append(func)
                except Exception as e:
                    logger.error(f"Error parsing instruction {instruction.get('name')}: {e}")
                    continue

        except Exception as e:
            logger.error(f"Error parsing IDL instructions: {e}")

        return functions

    def _format_solana_type(self, type_def: Any) -> str:
        """
        Format Solana type definition to a readable string.

        Args:
            type_def: IDL type definition (can be string, dict, or complex type)

        Returns:
            Human-readable type string
        """
        if isinstance(type_def, str):
            return type_def

        if isinstance(type_def, dict):
            # Handle complex types like { "vec": "u8" }, { "option": "string" }, etc.
            if "vec" in type_def:
                inner = self._format_solana_type(type_def["vec"])
                return f"Vec<{inner}>"
            if "option" in type_def:
                inner = self._format_solana_type(type_def["option"])
                return f"Option<{inner}>"
            if "defined" in type_def:
                return type_def["defined"]
            if "array" in type_def:
                inner, size = type_def["array"]
                return f"[{inner}; {size}]"

        return str(type_def)

    async def get_all_agents(
        self, skip: int = 0, limit: int = 100, owner: str = None
    ) -> List[AgentResponse]:
        """
        Get all registered agents from database cache with analytics.
        Optionally filtered by owner address.
        """
        try:
            # Query from database cache
            with get_db_connection() as conn:
                agents_data = AgentCacheModel.get_all_active(conn, limit=limit, owner=owner)

            # Convert to AgentResponse objects
            agents = []
            for agent_data in agents_data:
                # Parse functions from IDL if available
                functions = None
                if agent_data.get("idl"):
                    functions = self.parse_idl_functions(agent_data["idl"], agent_data["agent_id"])

                # Get analytics for this agent
                analytics = None
                try:
                    with get_db_connection() as conn:
                        cursor = conn.cursor()
                        cursor.execute(
                            """
                            SELECT 
                                COUNT(*) as total_calls,
                                COUNT(DISTINCT user_address) as unique_users,
                                COALESCE(SUM(compute_units_used), 0) as total_compute_units,
                                AVG(CASE WHEN status = 'confirmed' THEN 1.0 ELSE 0.0 END) as success_rate
                            FROM transactions
                            WHERE agent_id = %s
                            """,
                            (agent_data["agent_id"],),
                        )
                        result = cursor.fetchone()
                        if result:
                            analytics = {
                                "totalCalls": result[0] or 0,
                                "uniqueUsers": result[1] or 0,
                                "totalComputeUnits": result[2] or 0,
                                "successRate": float(result[3] or 0),
                            }
                except Exception as e:
                    logger.error(
                        f"Error fetching analytics for agent {agent_data['agent_id']}: {e}"
                    )
                    analytics = {
                        "totalCalls": 0,
                        "uniqueUsers": 0,
                        "totalComputeUnits": 0,
                        "successRate": 0.0,
                    }

                agent = AgentResponse(
                    id=agent_data["agent_id"],
                    owner=agent_data["owner"],
                    target_address=agent_data["target_address"],
                    name=agent_data["name"],
                    config_ipfs=agent_data.get("config_ipfs", ""),
                    active=agent_data["active"],
                    functions=functions or [],
                    created_at=agent_data.get("created_at"),
                    idl=agent_data.get("idl"),
                    analytics=analytics,
                )
                agents.append(agent)

            return agents
        except Exception as e:
            logger.error(f"Error fetching agents: {e}")
            raise

    async def get_agent(self, agent_id: str) -> Optional[AgentResponse]:
        """
        Get a specific agent by ID from database cache.

        Args:
            agent_id: Solana address of the agent PDA

        Returns:
            AgentResponse or None if not found
        """
        try:
            # Query from database
            with get_db_connection() as conn:
                agent_data = AgentCacheModel.get_by_id(conn, agent_id)

            if not agent_data:
                logger.warning(f"Agent {agent_id} not found in database")
                return None

            # Parse functions from IDL
            functions = []
            if agent_data.get("idl"):
                functions = self.parse_idl_functions(agent_data["idl"], agent_id)

            # Get analytics
            analytics = None
            try:
                with get_db_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        """
                        SELECT 
                            COUNT(*) as total_calls,
                            COUNT(DISTINCT user_address) as unique_users,
                            COALESCE(SUM(compute_units_used), 0) as total_compute_units,
                            AVG(CASE WHEN status = 'confirmed' THEN 1.0 ELSE 0.0 END) as success_rate
                        FROM transactions
                        WHERE agent_id = %s
                        """,
                        (agent_id,),
                    )
                    result = cursor.fetchone()
                    if result:
                        analytics = {
                            "totalCalls": result[0] or 0,
                            "uniqueUsers": result[1] or 0,
                            "totalComputeUnits": result[2] or 0,
                            "successRate": float(result[3] or 0),
                        }
            except Exception as e:
                logger.error(f"Error fetching analytics: {e}")
                analytics = {
                    "totalCalls": 0,
                    "uniqueUsers": 0,
                    "totalComputeUnits": 0,
                    "successRate": 0.0,
                }

            agent = AgentResponse(
                id=agent_data["agent_id"],
                target_address=agent_data["target_address"],
                owner=agent_data["owner"],
                name=agent_data["name"],
                config_ipfs=agent_data.get("config_ipfs", ""),
                active=agent_data["active"],
                created_at=agent_data.get("created_at"),
                functions=functions,
                idl=agent_data.get("idl"),
                analytics=analytics,
            )

            return agent
        except Exception as e:
            logger.error(f"Error fetching agent {agent_id}: {e}")
            raise

    async def get_agent_from_chain(self, agent_pda: str) -> Optional[Dict[str, Any]]:
        """
        Fetch agent account data directly from Solana blockchain.

        Args:
            agent_pda: The agent PDA address

        Returns:
            Parsed agent account data or None
        """
        try:
            await self.client.connect()

            agent_pubkey = Pubkey.from_string(agent_pda)
            account_info = await self.client.client.get_account_info(
                agent_pubkey, encoding="base64"
            )

            if not account_info.value or not account_info.value.data:
                logger.warning(f"Agent account {agent_pda} not found on-chain")
                return None

            # Parse account data
            # Account structure: [8-byte discriminator][agent_data...]
            account_data = base64.b64decode(account_info.value.data[0])

            # TODO: Parse agent account structure based on program IDL
            # For now, return raw data
            return {
                "address": agent_pda,
                "data": account_data.hex(),
                "owner": str(account_info.value.owner),
                "lamports": account_info.value.lamports,
            }

        except Exception as e:
            logger.error(f"Error fetching agent from chain: {e}")
            return None

    async def get_program_idl(self, program_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch IDL for a Solana program.

        Args:
            program_id: The program address

        Returns:
            IDL dictionary or None
        """
        try:
            if program_id == settings.SOLANA_PROGRAM_ID:
                # Use ContractMind IDL
                return await get_contract_mind_idl()
            else:
                # Fetch from chain
                return await fetch_idl_from_chain(program_id)
        except Exception as e:
            logger.error(f"Error fetching IDL for {program_id}: {e}")
            return None

    async def validate_solana_address(self, address: str) -> bool:
        """
        Validate that a string is a valid Solana address.

        Args:
            address: The address string to validate

        Returns:
            True if valid, False otherwise
        """
        try:
            Pubkey.from_string(address)
            return True
        except Exception:
            return False

    async def get_recent_transactions(
        self, agent_id: str, limit: int = 10
    ) -> List[TransactionEvent]:
        """
        Get recent transactions for an agent from database.

        Args:
            agent_id: The agent ID
            limit: Maximum number of transactions to return

        Returns:
            List of transaction events
        """
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    """
                    SELECT 
                        tx_hash,
                        user_address,
                        function_name,
                        status,
                        compute_units_used,
                        created_at
                    FROM transactions
                    WHERE agent_id = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (agent_id, limit),
                )

                transactions = []
                for row in cursor.fetchall():
                    transactions.append(
                        TransactionEvent(
                            txHash=row[0],
                            userAddress=row[1],
                            functionName=row[2],
                            status=row[3],
                            computeUnitsUsed=row[4] or 0,
                            timestamp=row[5],
                        )
                    )

                return transactions

        except Exception as e:
            logger.error(f"Error fetching transactions: {e}")
            return []


# Global instance
solana_blockchain_service = SolanaBlockchainService()
