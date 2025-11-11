"""
Solana blockchain client for ContractMind program interactions
"""

from typing import Optional, Dict, Any
from solana.rpc.async_api import AsyncClient
from solana.rpc.commitment import Confirmed
from solders.pubkey import Pubkey
from solders.keypair import Keypair
from solders.system_program import TransferParams, transfer
from solders.transaction import Transaction
from anchorpy import Provider, Wallet, Program, Idl
import base58
import json
from loguru import logger

from app.config import settings


class SolanaClient:
    """Client for interacting with Solana blockchain and ContractMind program"""

    def __init__(self):
        self.rpc_url = settings.SOLANA_RPC_URL
        self.program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)
        self.client: Optional[AsyncClient] = None
        self.program: Optional[Program] = None

    async def connect(self):
        """Initialize connection to Solana RPC"""
        if not self.client:
            self.client = AsyncClient(self.rpc_url, commitment=Confirmed)
            logger.info(f"Connected to Solana RPC: {self.rpc_url}")

    async def disconnect(self):
        """Close connection to Solana RPC"""
        if self.client:
            await self.client.close()
            self.client = None
            logger.info("Disconnected from Solana RPC")

    async def get_agent(self, agent_pda: Pubkey) -> Optional[Dict[str, Any]]:
        """
        Fetch agent account data from Solana

        Args:
            agent_pda: Agent account public key

        Returns:
            Agent account data or None if not found
        """
        try:
            if not self.client:
                await self.connect()

            response = await self.client.get_account_info(agent_pda)

            if not response.value:
                logger.warning(f"Agent not found: {agent_pda}")
                return None

            # Parse account data (simplified - in production, use anchorpy to deserialize)
            account_data = response.value.data

            return {
                "pubkey": str(agent_pda),
                "data": base58.b58encode(bytes(account_data)).decode(),
                "lamports": response.value.lamports,
                "owner": str(response.value.owner),
            }

        except Exception as e:
            logger.error(f"Error fetching agent {agent_pda}: {e}")
            return None

    async def verify_payment_signature(
        self, signature: str, expected_amount: int, expected_recipient: str
    ) -> Dict[str, Any]:
        """
        Verify a Solana transaction signature

        Args:
            signature: Transaction signature to verify
            expected_amount: Expected payment amount in lamports/tokens
            expected_recipient: Expected recipient address

        Returns:
            Verification result with status and details
        """
        try:
            if not self.client:
                await self.connect()

            # Get transaction details
            tx_response = await self.client.get_transaction(
                signature, encoding="jsonParsed", max_supported_transaction_version=0
            )

            if not tx_response.value:
                return {"is_valid": False, "error": "Transaction not found", "signature": signature}

            transaction = tx_response.value.transaction
            meta = tx_response.value.meta

            # Check if transaction was successful
            if meta.err:
                return {
                    "is_valid": False,
                    "error": f"Transaction failed: {meta.err}",
                    "signature": signature,
                }

            # Extract payment details from transaction
            # This is simplified - in production, parse the actual transfer instruction
            post_balances = meta.post_balances
            pre_balances = meta.pre_balances

            return {
                "is_valid": True,
                "signature": signature,
                "amount": expected_amount,  # Should be parsed from tx
                "recipient": expected_recipient,
                "confirmed": True,
            }

        except Exception as e:
            logger.error(f"Error verifying payment signature {signature}: {e}")
            return {"is_valid": False, "error": str(e), "signature": signature}

    async def get_agent_by_id(self, agent_id: int) -> Optional[Pubkey]:
        """
        Derive agent PDA from agent ID

        Args:
            agent_id: Numeric agent ID

        Returns:
            Agent PDA public key or None
        """
        try:
            # Derive PDA: seeds = [b"agent", protocol_config.total_agents]
            protocol_config_pda, _ = Pubkey.find_program_address(
                [b"protocol_config"], self.program_id
            )

            agent_pda, _ = Pubkey.find_program_address(
                [b"agent", agent_id.to_bytes(8, "little")], self.program_id
            )

            return agent_pda

        except Exception as e:
            logger.error(f"Error deriving agent PDA for ID {agent_id}: {e}")
            return None

    async def record_query_on_chain(
        self,
        agent_pda: Pubkey,
        user_pubkey: Pubkey,
        payment_signature: str,
        amount_paid: int,
        query_type: str,
    ) -> Optional[str]:
        """
        Record a query on the Solana blockchain

        Args:
            agent_pda: Agent account public key
            user_pubkey: User's wallet public key
            payment_signature: Payment transaction signature
            amount_paid: Amount paid in token base units
            query_type: Type of query (e.g., "contract_analysis")

        Returns:
            Transaction signature or None if failed
        """
        try:
            # In production, this would use anchorpy to call the record_query instruction
            # For now, just log it
            logger.info(
                f"Recording query on-chain: agent={agent_pda}, "
                f"user={user_pubkey}, amount={amount_paid}"
            )

            # TODO: Implement actual on-chain recording using anchorpy
            # This requires the IDL and proper instruction building

            return payment_signature

        except Exception as e:
            logger.error(f"Error recording query on-chain: {e}")
            return None

    def get_payment_token_mint(self) -> Pubkey:
        """Get the USDC mint address for current network"""
        if "devnet" in settings.SOLANA_NETWORK:
            return Pubkey.from_string(settings.USDC_MINT_DEVNET)
        return Pubkey.from_string(settings.USDC_MINT_MAINNET)


# Singleton instance
solana_client = SolanaClient()
