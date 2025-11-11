"""
Execution Service for preparing transactions (Legacy EVM - Not used for Solana)
"""

from typing import Dict, Any
from loguru import logger

from app.models.schemas import TransactionRequest, PreparedTransaction, ParsedIntent


class ExecutionService:
    """
    Legacy service for preparing EVM blockchain transactions.
    Not used for Solana - transactions are built directly in blockchain_service_solana.py
    """

    def __init__(self, *_args, **_kwargs):
        """
        Accept optional injected dependencies for compatibility with DI layer.
        Note: This service is kept for backward compatibility but not used for Solana.
        """
        pass

    async def prepare_transaction(
        self, tx_request: TransactionRequest, user_address: str, intent: ParsedIntent = None
    ) -> PreparedTransaction:
        """
        Legacy method for EVM transaction preparation.
        Raises error as this is not used for Solana.
        """
        raise NotImplementedError(
            "ExecutionService is for legacy EVM only. "
            "For Solana, use SolanaBlockchainService.build_transaction()"
        )
