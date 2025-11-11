"""
FastAPI dependency injection functions
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.services.ai_service_typed import AIService
from app.services.blockchain_service_solana import SolanaBlockchainService
from app.services.chat_service import ChatService
from app.services.intent_service_solana import SolanaIntentService
from app.services.execution_service import ExecutionService
from app.services.analytics_service import AnalyticsService


# Singleton instances - cached for reuse across requests
@lru_cache()
def get_solana_blockchain_service() -> SolanaBlockchainService:
    """Get Solana blockchain service instance"""
    return SolanaBlockchainService()


@lru_cache()
def get_ai_service() -> AIService:
    """Get AI service instance (uses default Gemini LLM)"""
    return AIService()


@lru_cache()
def get_analytics_service() -> AnalyticsService:
    """Get analytics service instance"""
    return AnalyticsService()


# Services that depend on other services
def get_chat_service(
    ai_service: Annotated[AIService, Depends(get_ai_service)],
    blockchain_service: Annotated[SolanaBlockchainService, Depends(get_solana_blockchain_service)],
) -> ChatService:
    """Get chat service instance (uses Solana blockchain service)"""
    return ChatService(ai_service, blockchain_service)


def get_intent_service(
    blockchain_service: Annotated[SolanaBlockchainService, Depends(get_solana_blockchain_service)],
) -> SolanaIntentService:
    """Get Solana intent service instance"""
    return SolanaIntentService(blockchain_service)


def get_execution_service() -> ExecutionService:
    """Get execution service instance"""
    return ExecutionService()
