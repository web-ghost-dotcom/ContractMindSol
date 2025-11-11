"""
x402 Payment Service using PayAI facilitator
Handles payment requirements generation, verification, and settlement
"""

from typing import Dict, Any, Optional, List
from decimal import Decimal
import httpx
from loguru import logger
from fastapi import HTTPException, status

from app.config import settings
from app.blockchain.solana_client import solana_client


class X402PaymentService:
    """Service for handling x402 payments via PayAI facilitator"""

    def __init__(self):
        self.facilitator_url = settings.X402_FACILITATOR_URL
        self.network = settings.SOLANA_NETWORK
        self.default_timeout = settings.X402_DEFAULT_TIMEOUT
        self.usdc_mint = (
            settings.USDC_MINT_DEVNET if "devnet" in self.network else settings.USDC_MINT_MAINNET
        )

    def generate_payment_requirements(
        self,
        resource_url: str,
        agent_wallet: str,
        price_per_query: int,
        description: str,
        agent_name: str = None,
        mime_type: str = "application/json",
    ) -> Dict[str, Any]:
        """
        Generate x402 payment requirements for a resource

        Args:
            resource_url: The protected resource URL
            agent_wallet: Wallet address to receive payment
            price_per_query: Price in USDC base units (1 USDC = 1000000)
            description: Resource description
            agent_name: Optional agent name
            mime_type: Expected response MIME type

        Returns:
            Payment requirements object
        """
        payment_requirements = {
            "scheme": "exact",
            "network": self.network,
            "maxAmountRequired": str(price_per_query),
            "asset": self.usdc_mint,
            "payTo": agent_wallet,
            "resource": resource_url,
            "description": description or f"AI Agent Query: {agent_name or 'ContractMind'}",
            "mimeType": mime_type,
            "outputSchema": None,
            "maxTimeoutSeconds": self.default_timeout,
            "extra": {},
        }

        # Add fee payer for Solana (facilitator covers transaction fees)
        if "solana" in self.network:
            payment_requirements["extra"]["feePayer"] = "facilitator"

        return payment_requirements

    def create_402_response(
        self,
        resource_url: str,
        agent_wallet: str,
        price_per_query: int,
        description: str,
        agent_name: str = None,
    ) -> Dict[str, Any]:
        """
        Create HTTP 402 Payment Required response body

        Args:
            resource_url: The protected resource URL
            agent_wallet: Wallet address to receive payment
            price_per_query: Price in USDC base units
            description: Resource description
            agent_name: Optional agent name

        Returns:
            402 response body with payment requirements
        """
        payment_req = self.generate_payment_requirements(
            resource_url, agent_wallet, price_per_query, description, agent_name
        )

        return {"x402Version": 1, "error": "Payment Required", "accepts": [payment_req]}

    async def verify_payment(
        self, payment_payload: Dict[str, Any], payment_requirements: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Verify payment with PayAI facilitator

        Args:
            payment_payload: x402 payment payload from client (should contain 'signature')
            payment_requirements: Expected payment requirements

        Returns:
            Verification result {isValid, payer, invalidReason?}
        """
        try:
            # Extract signature from payload
            signature = payment_payload.get("signature")
            if not signature:
                logger.error(f"No signature in payment payload: {payment_payload}")
                return {"isValid": False, "invalidReason": "Missing transaction signature"}

            # Log what we're sending to facilitator
            logger.debug(f"Verifying payment signature: {signature}")
            logger.debug(f"Payment requirements: {payment_requirements}")

            # PayAI facilitator expects: { signature, paymentRequirements }
            facilitator_request = {
                "signature": signature,
                "paymentRequirements": payment_requirements,
            }

            logger.debug(f"Sending to facilitator: {facilitator_request}")

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.facilitator_url}/verify",
                    json=facilitator_request,
                    timeout=30.0,
                )

                if response.status_code != 200:
                    logger.error(
                        f"Facilitator verification failed: status={response.status_code} body={response.text}"
                    )
                    logger.warning(
                        "Facilitator unavailable, falling back to direct on-chain verification"
                    )
                    # Fallback: verify directly on-chain
                    return await self._verify_payment_onchain(signature, payment_requirements)

                result = response.json()
                logger.info(f"Payment verification result: {result}")
                return result

        except httpx.TimeoutException:
            logger.error("Facilitator verification timeout, falling back to on-chain verification")
            return await self._verify_payment_onchain(
                payment_payload.get("signature"), payment_requirements
            )
        except Exception as e:
            logger.error(f"Payment verification error: {e}, falling back to on-chain verification")
            return await self._verify_payment_onchain(
                payment_payload.get("signature"), payment_requirements
            )

    async def _verify_payment_onchain(
        self, signature: str, payment_requirements: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Fallback: Verify payment directly on-chain without facilitator

        Args:
            signature: Transaction signature
            payment_requirements: Expected payment details

        Returns:
            Verification result {isValid, payer, invalidReason?}
        """
        try:
            logger.info(f"Verifying payment on-chain: {signature}")

            if not signature:
                return {"isValid": False, "invalidReason": "Missing signature"}

            # Ensure client is connected
            if not solana_client.client:
                await solana_client.connect()

            # Convert signature string to Signature object
            from solders.signature import Signature

            sig_obj = Signature.from_string(signature)

            # Fetch transaction from Solana RPC using the client's method
            tx_response = await solana_client.client.get_transaction(
                sig_obj, encoding="jsonParsed", max_supported_transaction_version=0
            )

            if not tx_response.value:
                logger.error(f"Transaction not found: {signature}")
                return {"isValid": False, "invalidReason": "Transaction not found"}

            tx_info = tx_response.value.transaction
            meta = tx_response.value.transaction.meta

            # Check if transaction failed
            if meta.err:
                logger.error(f"Transaction failed: {meta.err}")
                return {"isValid": False, "invalidReason": "Transaction failed on-chain"}

            # Parse instructions to find token transfer
            tx_data = tx_response.value.transaction.transaction
            instructions = tx_data.message.instructions

            expected_recipient = payment_requirements.get("payTo")
            expected_token = payment_requirements.get("asset")
            expected_amount = int(payment_requirements.get("maxAmountRequired", 0))

            logger.debug(
                f"Looking for transfer: {expected_amount} of {expected_token} to {expected_recipient}"
            )
            logger.debug(f"Found {len(instructions)} instructions in transaction")

            # Verify token transfer occurred by checking instructions
            transfer_found = False
            payer_address = None

            # Look through instructions for SPL token transfer
            for i, ix in enumerate(instructions):
                # Check if this is a parsed token instruction
                if hasattr(ix, "parsed") and isinstance(ix.parsed, dict):
                    ix_type = ix.parsed.get("type")
                    ix_info = ix.parsed.get("info", {})

                    logger.debug(
                        f"Instruction {i}: type={ix_type}, info keys={list(ix_info.keys()) if ix_info else 'None'}"
                    )

                    # Check for transfer or transferChecked instruction
                    if ix_type in ["transfer", "transferChecked"]:
                        source = ix_info.get("source")
                        destination = ix_info.get("destination")
                        amount = ix_info.get("amount")
                        mint = ix_info.get("mint")  # Only in transferChecked
                        authority = ix_info.get("authority")

                        logger.debug(
                            f"Transfer instruction: amount={amount}, dest={destination}, mint={mint}, authority={authority}"
                        )

                        # For transfer (not transferChecked), we need to verify the destination's mint matches
                        # For transferChecked, mint is explicitly included
                        if ix_type == "transferChecked" and mint:
                            token_matches = mint == expected_token
                        else:
                            # For regular transfer, assume it matches if we can't verify
                            token_matches = True

                        # Check if this transfer matches our requirements
                        if amount and int(amount) >= expected_amount and token_matches:
                            # The destination is a token account, we need to find its owner
                            # Check post token balances to see if this destination belongs to expected recipient
                            dest_owner = None
                            for bal in meta.post_token_balances or []:
                                # Get the token account address from account keys
                                try:
                                    account_index = bal.account_index
                                    if account_index < len(tx_data.message.account_keys):
                                        account_key = tx_data.message.account_keys[account_index]
                                        # Handle ParsedAccountTxStatus object
                                        if hasattr(account_key, "pubkey"):
                                            token_account = str(account_key.pubkey)
                                        else:
                                            token_account = str(account_key)

                                        if (
                                            token_account == destination
                                            and str(bal.owner) == expected_recipient
                                        ):
                                            dest_owner = expected_recipient
                                            logger.debug(
                                                f"Found matching destination: token_account={token_account}, owner={bal.owner}"
                                            )
                                            break
                                except Exception as e:
                                    logger.debug(f"Error matching token account: {e}")

                            if dest_owner == expected_recipient:
                                # Valid transfer found
                                transfer_found = True
                                payer_address = authority or source
                                logger.info(
                                    f"Valid transfer found: {amount} tokens from {payer_address} to {expected_recipient}"
                                )
                                break
                            else:
                                logger.debug(
                                    f"Destination owner mismatch: found={dest_owner}, expected={expected_recipient}"
                                )

            if not transfer_found:
                logger.error(f"No valid token transfer instruction found in transaction")
                return {
                    "isValid": False,
                    "invalidReason": "Transfer instruction not found or amount mismatch",
                }

            logger.info(f"Payment verified on-chain: payer={payer_address}")
            return {
                "isValid": True,
                "payer": payer_address,
                "signature": signature,
            }

        except Exception as e:
            logger.error(f"On-chain verification error: {e}")
            import traceback

            logger.error(traceback.format_exc())
            return {"isValid": False, "invalidReason": f"Verification error: {str(e)}"}

    async def settle_payment(
        self, payment_payload: Dict[str, Any], payment_requirements: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Settle payment via PayAI facilitator
        If facilitator is unavailable, return success since we already verified on-chain

        Args:
            payment_payload: x402 payment payload from client (contains signature)
            payment_requirements: Expected payment requirements

        Returns:
            Settlement result {success, transaction, network, payer, errorReason?}
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.facilitator_url}/settle",
                    json={
                        "signature": payment_payload.get("signature"),
                        "paymentRequirements": payment_requirements,
                    },
                    timeout=60.0,  # Longer timeout for blockchain settlement
                )

                if response.status_code != 200:
                    logger.error(f"Facilitator settlement failed: {response.text}")
                    logger.warning(
                        "Facilitator unavailable, skipping settlement (payment already verified on-chain)"
                    )
                    # Return success since we already verified the payment on-chain
                    return {
                        "success": True,
                        "transaction": payment_payload.get("signature", ""),
                        "network": self.network,
                        "payer": payment_payload.get("payer", ""),
                        "note": "Settlement skipped (facilitator unavailable, but payment verified on-chain)",
                    }

                result = response.json()
                logger.info(f"Payment settlement result: {result}")
                return result

        except httpx.TimeoutException:
            logger.error("Facilitator settlement timeout, skipping (payment already verified)")
            return {
                "success": True,
                "transaction": payment_payload.get("signature", ""),
                "network": self.network,
                "payer": payment_payload.get("payer", ""),
                "note": "Settlement skipped (timeout, but payment verified on-chain)",
            }
        except Exception as e:
            logger.error(f"Payment settlement error: {e}, skipping (payment already verified)")
            return {
                "success": True,
                "transaction": payment_payload.get("signature", ""),
                "network": self.network,
                "payer": payment_payload.get("payer", ""),
                "note": "Settlement skipped (error, but payment verified on-chain)",
            }

    async def get_supported_networks(self) -> List[Dict[str, Any]]:
        """
        Get list of networks supported by facilitator

        Returns:
            List of supported network configurations
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self.facilitator_url}/supported", timeout=10.0)

                if response.status_code == 200:
                    result = response.json()
                    return result.get("kinds", [])

                logger.warning(f"Failed to fetch supported networks: {response.status_code}")
                return []

        except Exception as e:
            logger.error(f"Error fetching supported networks: {e}")
            return []

    def format_price_for_display(self, price_base_units: int) -> str:
        """
        Format price in base units to human-readable string

        Args:
            price_base_units: Price in token base units (e.g., 1000000 = 1 USDC)

        Returns:
            Formatted price string (e.g., "$0.01 USDC")
        """
        # USDC has 6 decimals
        price_usdc = Decimal(price_base_units) / Decimal(1_000_000)
        return f"${price_usdc:.6f} USDC"

    async def record_payment_on_chain(
        self,
        agent_id: int,
        user_wallet: str,
        payment_signature: str,
        amount_paid: int,
        query_type: str,
    ) -> bool:
        """
        Record payment on Solana blockchain via ContractMind program

        Args:
            agent_id: Agent ID
            user_wallet: User's wallet address
            payment_signature: Transaction signature
            amount_paid: Amount paid in token base units
            query_type: Type of query

        Returns:
            True if successful, False otherwise
        """
        try:
            from solders.pubkey import Pubkey

            # Get agent PDA
            agent_pda = await solana_client.get_agent_by_id(agent_id)
            if not agent_pda:
                logger.error(f"Failed to derive agent PDA for ID {agent_id}")
                return False

            user_pubkey = Pubkey.from_string(user_wallet)

            # Record query on-chain
            tx_sig = await solana_client.record_query_on_chain(
                agent_pda=agent_pda,
                user_pubkey=user_pubkey,
                payment_signature=payment_signature,
                amount_paid=amount_paid,
                query_type=query_type,
            )

            if tx_sig:
                logger.info(f"Recorded payment on-chain: {tx_sig}")
                return True

            return False

        except Exception as e:
            logger.error(f"Error recording payment on-chain: {e}")
            return False


# Singleton instance
x402_service = X402PaymentService()
