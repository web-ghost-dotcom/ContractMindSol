"""
Agent query endpoints with x402 payment integration
"""

from typing import Dict, Any, Optional
from fastapi import APIRouter, Request, HTTPException, status, Depends
from pydantic import BaseModel, Field
from loguru import logger

from app.services.x402_service import x402_service
from app.blockchain.solana_client import solana_client
from app.services.ai_service import AIService
from app.api.dependencies import get_ai_service
from app.config import settings

router = APIRouter()


class AgentQueryRequest(BaseModel):
    """Request to query an agent"""

    query: str = Field(..., description="The query to ask the agent")
    context: Optional[Dict[str, Any]] = Field(None, description="Additional context for the query")
    query_type: str = Field(
        "general", description="Type of query: general, contract_analysis, code_review, etc."
    )


class AgentQueryResponse(BaseModel):
    """Response from agent query"""

    success: bool
    response: str
    agent_id: str
    query_type: str
    payment_verified: bool
    payment_transaction: Optional[str] = None
    tokens_used: Optional[int] = None


class AgentAnalysisRequest(BaseModel):
    """Request to analyze a contract"""

    contract_address: str = Field(..., description="Smart contract address to analyze")
    network: str = Field("ethereum", description="Blockchain network")
    analysis_type: str = Field(
        "security", description="Type of analysis: security, optimization, documentation"
    )


class AgentAnalysisResponse(BaseModel):
    """Response from contract analysis"""

    success: bool
    analysis: Dict[str, Any]
    contract_address: str
    network: str
    payment_verified: bool
    payment_transaction: Optional[str] = None


@router.post("/{agent_id}/query", response_model=AgentQueryResponse)
async def query_agent(
    agent_id: str,
    request_data: AgentQueryRequest,
    request: Request,
    ai_service: AIService = Depends(get_ai_service),
):
    """
    Query an AI agent with x402 payment

    This endpoint requires payment via x402 protocol.
    - First request without X-PAYMENT header returns HTTP 402
    - Second request with valid payment processes the query
    """
    try:
        # Check if payment was verified (set by middleware)
        payment_verified = getattr(request.state, "payment_verified", False)
        payment_tx = getattr(request.state, "payment_transaction", None)
        payer_address = getattr(request.state, "payer_address", None)

        if not payment_verified:
            # This shouldn't happen if middleware is working, but just in case
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Payment required for this resource",
            )

        # Fetch agent data from Solana (in production)
        # For now, we'll use placeholder data
        agent_data = {
            "agent_id": agent_id,
            "name": f"Agent {agent_id}",
            "is_active": True,
            "price_per_query": 10_000,  # 0.01 USDC
        }

        if not agent_data["is_active"]:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not active")

        # Process the query using AI service
        logger.info(f"Processing query for agent {agent_id}: {request_data.query}")

        # Use AI service to generate response
        ai_response = await ai_service.chat(
            messages=[{"role": "user", "content": request_data.query}],
            system_prompt=f"You are {agent_data['name']}, an AI assistant specialized in blockchain and smart contracts.",
        )

        # Record payment on Solana blockchain
        if payment_tx and payer_address:
            try:
                await x402_service.record_payment_on_chain(
                    agent_id=int(agent_id) if agent_id.isdigit() else 1,
                    user_wallet=payer_address,
                    payment_signature=payment_tx,
                    amount_paid=agent_data["price_per_query"],
                    query_type=request_data.query_type,
                )
                logger.info(f"Recorded payment on-chain: {payment_tx}")
            except Exception as e:
                logger.error(f"Failed to record payment on-chain: {e}")
                # Don't fail the request, just log the error

        return AgentQueryResponse(
            success=True,
            response=ai_response.content,
            agent_id=agent_id,
            query_type=request_data.query_type,
            payment_verified=True,
            payment_transaction=payment_tx,
            tokens_used=ai_response.usage.get("total_tokens") if ai_response.usage else None,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing agent query: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process query: {str(e)}",
        )


@router.post("/{agent_id}/analyze", response_model=AgentAnalysisResponse)
async def analyze_contract(
    agent_id: str,
    request_data: AgentAnalysisRequest,
    request: Request,
    ai_service: AIService = Depends(get_ai_service),
):
    """
    Analyze a smart contract using an AI agent with x402 payment

    This endpoint requires payment via x402 protocol.
    """
    try:
        # Check payment verification
        payment_verified = getattr(request.state, "payment_verified", False)
        payment_tx = getattr(request.state, "payment_transaction", None)
        payer_address = getattr(request.state, "payer_address", None)

        if not payment_verified:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Payment required for contract analysis",
            )

        # Fetch agent data
        agent_data = {
            "agent_id": agent_id,
            "name": f"Contract Analyzer {agent_id}",
            "is_active": True,
            "price_per_query": 50_000,  # 0.05 USDC for analysis
        }

        if not agent_data["is_active"]:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not active")

        # Build analysis prompt
        analysis_prompt = f"""
        Analyze the smart contract at address {request_data.contract_address} on {request_data.network}.
        
        Analysis Type: {request_data.analysis_type}
        
        Please provide:
        1. Contract overview and purpose
        2. Key functions and their roles
        3. Security considerations
        4. Gas optimization opportunities
        5. Best practices compliance
        
        Format your response as a structured analysis.
        """

        # Use AI service for analysis
        logger.info(f"Analyzing contract {request_data.contract_address} for agent {agent_id}")

        ai_response = await ai_service.chat(
            messages=[{"role": "user", "content": analysis_prompt}],
            system_prompt=f"You are an expert smart contract auditor and {request_data.analysis_type} specialist.",
        )

        # Parse AI response into structured format
        analysis_result = {
            "contract_address": request_data.contract_address,
            "network": request_data.network,
            "analysis_type": request_data.analysis_type,
            "findings": ai_response.content,
            "timestamp": "2025-11-07T00:00:00Z",  # Should use actual timestamp
            "agent_id": agent_id,
        }

        # Record payment on Solana
        if payment_tx and payer_address:
            try:
                await x402_service.record_payment_on_chain(
                    agent_id=int(agent_id) if agent_id.isdigit() else 1,
                    user_wallet=payer_address,
                    payment_signature=payment_tx,
                    amount_paid=agent_data["price_per_query"],
                    query_type=f"contract_analysis_{request_data.analysis_type}",
                )
                logger.info(f"Recorded analysis payment on-chain: {payment_tx}")
            except Exception as e:
                logger.error(f"Failed to record payment on-chain: {e}")

        return AgentAnalysisResponse(
            success=True,
            analysis=analysis_result,
            contract_address=request_data.contract_address,
            network=request_data.network,
            payment_verified=True,
            payment_transaction=payment_tx,
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error analyzing contract: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to analyze contract: {str(e)}",
        )


@router.get("/{agent_id}/pricing")
async def get_agent_pricing(agent_id: str):
    """
    Get pricing information for an agent
    This endpoint does NOT require payment
    """
    try:
        # In production, fetch from Solana blockchain
        # For now, return placeholder data

        agent_data = {
            "agent_id": agent_id,
            "name": f"Agent {agent_id}",
            "is_active": True,
            "price_per_query": 10_000,  # 0.01 USDC
            "payment_token": "USDC",
            "network": settings.SOLANA_NETWORK,
            "payment_wallet": "PLACEHOLDER_WALLET",  # Should be from agent account
        }

        pricing_info = {
            "agent_id": agent_id,
            "agent_name": agent_data["name"],
            "is_active": agent_data["is_active"],
            "pricing": {
                "base_query": x402_service.format_price_for_display(agent_data["price_per_query"]),
                "contract_analysis": x402_service.format_price_for_display(50_000),
                "code_review": x402_service.format_price_for_display(30_000),
            },
            "payment_details": {
                "token": agent_data["payment_token"],
                "network": agent_data["network"],
                "wallet": agent_data["payment_wallet"],
            },
            "x402_enabled": settings.X402_ENABLED,
        }

        return pricing_info

    except Exception as e:
        logger.error(f"Error fetching agent pricing: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch pricing: {str(e)}",
        )


@router.get("/{agent_id}/stats")
async def get_agent_stats(agent_id: str):
    """
    Get agent statistics
    This endpoint does NOT require payment
    """
    try:
        # In production, fetch from Solana blockchain
        # For now, return placeholder data

        stats = {
            "agent_id": agent_id,
            "total_queries": 0,
            "total_revenue": "0.00 USDC",
            "success_rate": 100.0,
            "average_response_time": "2.5s",
            "is_active": True,
            "created_at": "2025-11-01T00:00:00Z",
            "last_query": None,
        }

        return stats

    except Exception as e:
        logger.error(f"Error fetching agent stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch stats: {str(e)}",
        )
