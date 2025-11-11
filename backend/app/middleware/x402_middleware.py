"""
x402 Payment Required Middleware for FastAPI
Intercepts requests to protected endpoints and enforces payment
"""

import base64
import json
from typing import Callable, Optional, Set
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from loguru import logger

from app.services.x402_service import x402_service
from app.config import settings


class X402PaymentMiddleware(BaseHTTPMiddleware):
    """
    Middleware to enforce x402 payments on protected routes

    Usage:
        app.add_middleware(
            X402PaymentMiddleware,
            protected_paths={"/api/v1/agents/{agent_id}/analyze"}
        )
    """

    def __init__(self, app, protected_paths: Optional[Set[str]] = None, enabled: bool = True):
        super().__init__(app)
        # Default protected paths if none provided
        # ALL agent interactions require payment
        self.protected_paths = protected_paths or {
            "/api/v1/agents/*/query",
            "/api/v1/agents/*/analyze",
            "/api/v1/chat/*/message",
            "/api/v1/agents/*/execute",  # ✅ Now protected - ALL executions require payment
        }
        self.enabled = enabled and settings.X402_ENABLED

    def is_protected_path(self, path: str) -> bool:
        """Check if path requires payment"""
        if not self.enabled:
            return False

        # Check exact matches
        if path in self.protected_paths:
            return True

        # Check pattern matches (e.g., /api/v1/agents/*/analyze)
        for protected in self.protected_paths:
            if "*" in protected:
                pattern = protected.replace("*", "[^/]+")
                import re

                if re.match(pattern, path):
                    return True

        return False

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request and enforce payment if required"""
        trace_id = request.headers.get("X-X402-TRACE-ID") or self._generate_trace_id()
        request.state.x402_trace_id = trace_id
        logger.debug(f"[x402] trace={trace_id} method={request.method} path={request.url.path}")

        # Skip OPTIONS requests (CORS preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        # Skip if path not protected
        if not self.is_protected_path(request.url.path):
            logger.debug(f"[x402] trace={trace_id} path not protected, passing through")
            return await call_next(request)

        # Check for X-PAYMENT or X-PAYMENT-RESPONSE header
        x_payment_header = request.headers.get("X-PAYMENT") or request.headers.get(
            "X-PAYMENT-RESPONSE"
        )

        if not x_payment_header:
            logger.debug(f"[x402] trace={trace_id} no payment header found; issuing 402")
            # No payment provided - return 402
            return await self.create_payment_required_response(request, trace_id)

        # Decode and verify payment
        try:
            logger.debug(f"[x402] trace={trace_id} decoding payment header")
            payment_payload = self.decode_x_payment(x_payment_header)
            logger.debug(
                f"[x402] trace={trace_id} decoded payload keys={list(payment_payload.keys())}"
            )

            # Get payment requirements from request context
            payment_requirements = await self.get_payment_requirements(request)
            logger.debug(
                f"[x402] trace={trace_id} loaded payment requirements payTo={payment_requirements.get('payTo')} amount={payment_requirements.get('maxAmountRequired')}"
            )

            # Verify payment with facilitator
            logger.debug(f"[x402] trace={trace_id} starting verification with facilitator")
            verification_result = await x402_service.verify_payment(
                payment_payload, payment_requirements
            )
            logger.debug(
                f"[x402] trace={trace_id} verification isValid={verification_result.get('isValid')} reason={verification_result.get('invalidReason')}"
            )

            if not verification_result.get("isValid"):
                error_reason = verification_result.get("invalidReason", "Invalid payment")
                logger.warning(f"Payment verification failed: {error_reason}")
                resp = JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"error": "Payment verification failed", "reason": error_reason},
                )
                self._add_cors_headers(request, resp)
                return resp

            # Settle payment
            logger.debug(f"[x402] trace={trace_id} starting settlement")
            settlement_result = await x402_service.settle_payment(
                payment_payload, payment_requirements
            )
            logger.debug(
                f"[x402] trace={trace_id} settlement success={settlement_result.get('success')} tx={settlement_result.get('transaction')}"
            )

            if not settlement_result.get("success"):
                error_reason = settlement_result.get("errorReason", "Settlement failed")
                logger.error(f"Payment settlement failed: {error_reason}")
                resp = JSONResponse(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    content={"error": "Payment settlement failed", "reason": error_reason},
                )
                self._add_cors_headers(request, resp)
                return resp

            # Payment successful - attach payment info to request state
            request.state.payment_verified = True
            request.state.payment_transaction = settlement_result.get("transaction")
            request.state.payer_address = settlement_result.get("payer")

            # Process request
            response = await call_next(request)

            # Add X-PAYMENT-RESPONSE header
            payment_response = self.encode_payment_response(settlement_result)
            response.headers["X-PAYMENT-RESPONSE"] = payment_response
            response.headers["X-X402-TRACE-ID"] = trace_id
            logger.debug(f"[x402] trace={trace_id} request completed successfully")

            return response

        except Exception as e:
            logger.error(f"Error processing payment: {e}")
            resp = JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"error": "Invalid payment payload", "details": str(e)},
            )
            self._add_cors_headers(request, resp)
            resp.headers["X-X402-TRACE-ID"] = trace_id
            return resp

    def decode_x_payment(self, x_payment: str) -> dict:
        """Decode X-PAYMENT header from base64 JSON"""
        try:
            decoded_bytes = base64.b64decode(x_payment)
            return json.loads(decoded_bytes.decode("utf-8"))
        except Exception as e:
            logger.error(f"Failed to decode X-PAYMENT header: {e}")
            raise ValueError(f"Invalid X-PAYMENT header: {e}")

    def encode_payment_response(self, settlement_result: dict) -> str:
        """Encode payment response to base64 JSON"""
        response_data = {
            "success": settlement_result.get("success"),
            "transaction": settlement_result.get("transaction"),
            "network": settlement_result.get("network"),
            "payer": settlement_result.get("payer"),
        }

        if not settlement_result.get("success"):
            response_data["errorReason"] = settlement_result.get("errorReason")

        json_bytes = json.dumps(response_data).encode("utf-8")
        return base64.b64encode(json_bytes).decode("utf-8")

    async def get_payment_requirements(self, request: Request) -> dict:
        """
        Extract payment requirements from request context
        Fetches agent-specific wallet and pricing from database
        """
        path = request.url.path
        resource_url = str(request.url)

        # Extract agent_id from path (e.g., /api/v1/chat/{agent_id}/message)
        agent_id = self._extract_agent_id_from_path(path)

        # Default payment wallet and pricing
        agent_wallet = "PLACEHOLDER_WALLET"
        price_per_query = 10_000  # 0.01 USDC default
        agent_name = "ContractMind Agent"

        # Fetch agent from database if agent_id found
        if agent_id:
            try:
                from app.db.session import get_db_connection
                from app.db.models import AgentCacheModel

                with get_db_connection() as conn:
                    agent = AgentCacheModel.get_by_id(conn, agent_id)

                    if agent:
                        # Use agent's payment wallet if available, otherwise use owner
                        agent_wallet = (
                            agent.get("payment_wallet")
                            or agent.get("owner")
                            or "PLACEHOLDER_WALLET"
                        )
                        agent_name = agent.get("name", "ContractMind Agent")
                        logger.info(f"Using payment wallet for agent {agent_id}: {agent_wallet}")
                    else:
                        logger.warning(
                            f"Agent {agent_id} not found in database, using placeholder wallet"
                        )
            except Exception as e:
                logger.error(f"Failed to fetch agent payment wallet: {e}")

        return x402_service.generate_payment_requirements(
            resource_url=resource_url,
            agent_wallet=agent_wallet,
            price_per_query=price_per_query,
            description=f"Access to {path}",
            agent_name=agent_name,
        )

    def _extract_agent_id_from_path(self, path: str) -> Optional[str]:
        """
        Extract agent_id from URL path
        Handles patterns like:
        - /api/v1/agents/{agent_id}/query
        - /api/v1/chat/{agent_id}/message
        """
        import re

        # Pattern to match agent_id in common path formats
        patterns = [
            r"/api/v1/agents/([^/]+)/",
            r"/api/v1/chat/([^/]+)/",
        ]

        for pattern in patterns:
            match = re.search(pattern, path)
            if match:
                return match.group(1)

        return None

    async def create_payment_required_response(
        self, request: Request, trace_id: Optional[str] = None
    ) -> Response:
        """Create HTTP 402 Payment Required response"""

        path = request.url.path
        resource_url = str(request.url)

        # Extract agent_id from path
        agent_id = self._extract_agent_id_from_path(path)

        # Default payment wallet and pricing
        agent_wallet = "PLACEHOLDER_WALLET"
        price_per_query = 10_000  # 0.01 USDC
        agent_name = "ContractMind Agent"

        # Fetch agent from database if agent_id found
        if agent_id:
            try:
                from app.db.session import get_db_connection
                from app.db.models import AgentCacheModel

                with get_db_connection() as conn:
                    agent = AgentCacheModel.get_by_id(conn, agent_id)

                    if agent:
                        # Use agent's payment wallet if available, otherwise use owner
                        agent_wallet = (
                            agent.get("payment_wallet")
                            or agent.get("owner")
                            or "PLACEHOLDER_WALLET"
                        )
                        agent_name = agent.get("name", "ContractMind Agent")
                        logger.info(
                            f"Creating 402 response for agent {agent_id} with payment wallet: {agent_wallet}"
                        )
                    else:
                        logger.warning(
                            f"Agent {agent_id} not found in database, using placeholder wallet"
                        )
            except Exception as e:
                logger.error(f"Failed to fetch agent payment wallet: {e}")

        # Get payment requirements (should be customized per endpoint/agent)
        payment_response = x402_service.create_402_response(
            resource_url=resource_url,
            agent_wallet=agent_wallet,
            price_per_query=price_per_query,
            description=f"AI Agent Query: {path}",
            agent_name=agent_name,
        )

        if trace_id:
            payment_response["traceId"] = trace_id

        logger.info(f"Returning 402 Payment Required for {path}")

        resp = JSONResponse(status_code=status.HTTP_402_PAYMENT_REQUIRED, content=payment_response)
        # Ensure CORS headers are present since this middleware short-circuits before CORSMiddleware
        self._add_cors_headers(request, resp)
        if trace_id:
            resp.headers["X-X402-TRACE-ID"] = trace_id
        return resp

    def _add_cors_headers(self, request: Request, response: Response):
        """Mirror CORSMiddleware headers for short-circuited responses."""
        try:
            origin = request.headers.get("origin")
            allowed_origins = settings.BACKEND_CORS_ORIGINS or []
            if origin and ("*" in allowed_origins or origin in allowed_origins):
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Access-Control-Allow-Credentials"] = "true"
                # Align with CORSMiddleware behavior
                response.headers["Vary"] = "Origin"
                # Expose custom headers so frontend JS can read them
                expose = response.headers.get("Access-Control-Expose-Headers")
                exposed = [h.strip() for h in (expose.split(",") if expose else [])]
                needed = {"X-X402-TRACE-ID", "X-PAYMENT", "X-PAYMENT-RESPONSE"}
                for h in needed:
                    if h not in exposed:
                        exposed.append(h)
                response.headers["Access-Control-Expose-Headers"] = ", ".join(exposed)
        except Exception as e:
            logger.warning(f"Failed to add CORS headers to response: {e}")

    def _generate_trace_id(self) -> str:
        import uuid

        return uuid.uuid4().hex


def require_payment(path_patterns: Set[str]):
    """
    Decorator/helper to mark specific paths as requiring payment

    Usage:
        protected_paths = require_payment({
            "/api/v1/agents/*/analyze",
            "/api/v1/agents/*/execute"
        })
    """
    return path_patterns
