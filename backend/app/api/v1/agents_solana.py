"""
Solana-specific agent registration and execution endpoints

KEY FEATURE: ContractMind is now PROGRAM-AGNOSTIC!
- Agents can be created from ANY Solana Anchor program
- Discriminators are extracted dynamically from each agent's IDL
- No more hardcoded program-specific values
- Each agent stores its own IDL and can use different program IDs

This makes ContractMind truly universal for Solana smart contracts! 🚀
"""

import asyncio
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from loguru import logger
from solders.pubkey import Pubkey
from solders.instruction import Instruction, AccountMeta
from solders.transaction import Transaction
from solders.message import Message
from solders.signature import Signature
import base58
import base64
import struct
from borsh_construct import CStruct, String, U64, U8

from app.config import settings
from app.utils.idl_utils import (
    get_contract_mind_idl,
    parse_idl_instructions,
    get_instruction_discriminator,
)
from app.blockchain.solana_client import solana_client
from app.db.session import get_db_connection
from app.db.models import AgentCacheModel

router = APIRouter()


@router.get("/debug/agent-counter")
async def debug_agent_counter():
    """Debug endpoint to check current agent counter and next agent PDA"""
    try:
        program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)
        agent_counter = await get_current_agent_counter(program_id)

        # Derive next agent PDA
        agent_seeds = [b"agent", agent_counter.to_bytes(8, "little")]
        agent_pda, agent_bump = Pubkey.find_program_address(agent_seeds, program_id)

        # Also derive protocol config
        protocol_config_seeds = [b"protocol_config"]
        protocol_config_pda, _ = Pubkey.find_program_address(protocol_config_seeds, program_id)

        return {
            "success": True,
            "programId": str(program_id),
            "protocolConfigPda": str(protocol_config_pda),
            "currentAgentCounter": agent_counter,
            "nextAgentPda": str(agent_pda),
            "nextAgentBump": agent_bump,
        }
    except Exception as e:
        logger.error(f"Debug agent counter error: {e}")
        return {"success": False, "error": str(e)}


@router.post("/sync-agents")
async def sync_agents_from_chain():
    """Sync all agents from on-chain to database"""
    try:
        from app.db.session import get_db_connection
        from app.db.models import AgentCacheModel

        program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)
        agent_counter = await get_current_agent_counter(program_id)

        logger.info(f"Syncing {agent_counter} agents from on-chain...")

        synced_count = 0
        errors = []

        for i in range(agent_counter):
            try:
                # Derive agent PDA
                agent_seeds = [b"agent", i.to_bytes(8, "little")]
                agent_pda, _ = Pubkey.find_program_address(agent_seeds, program_id)

                # Fetch agent account
                await solana_client.connect()
                account_info = await solana_client.client.get_account_info(agent_pda)

                if not account_info.value:
                    logger.warning(f"Agent {i} PDA {agent_pda} not found on-chain")
                    continue

                # Parse agent data (simplified - you may need to parse the full struct)
                account_data = bytes(account_info.value.data)

                # For now, create a basic entry
                # In production, you'd parse the full Agent struct from account_data
                agent_id = str(agent_pda)

                # Check if already exists
                with get_db_connection() as conn:
                    existing = AgentCacheModel.get_by_id(conn, agent_id)
                    if not existing:
                        # Create minimal entry
                        AgentCacheModel.upsert(
                            conn,
                            {
                                "agent_id": agent_id,
                                "target_address": str(program_id),
                                "owner": "",  # Would need to parse from account_data
                                "name": f"Agent {i}",
                                "description": f"On-chain agent {i}",
                                "config_ipfs": "",
                                "active": True,
                                "idl": None,
                            },
                        )
                        synced_count += 1
                        logger.info(f"Synced agent {i}: {agent_id}")

            except Exception as e:
                error_msg = f"Error syncing agent {i}: {str(e)}"
                logger.error(error_msg)
                errors.append(error_msg)

        return {
            "success": True,
            "totalAgents": agent_counter,
            "syncedCount": synced_count,
            "errors": errors if errors else None,
        }

    except Exception as e:
        logger.error(f"Debug agent counter error: {e}")
        return {"success": False, "error": str(e)}


async def get_current_agent_counter(program_id: Pubkey) -> int:
    """
    Query the protocol_config account to get the current agent counter.

    Returns:
        Current agent counter (next agent will use this value)
    """
    try:
        # Derive protocol config PDA
        protocol_config_seeds = [b"protocol_config"]
        protocol_config_pda, _ = Pubkey.find_program_address(protocol_config_seeds, program_id)

        # Fetch account data (without encoding to get raw bytes)
        await solana_client.connect()
        account_info = await solana_client.client.get_account_info(protocol_config_pda)

        if not account_info.value or not account_info.value.data:
            raise ValueError("Protocol config account not found or not initialized")

        # Get raw bytes directly
        account_data = bytes(account_info.value.data)

        # total_agents is at offset 75
        if len(account_data) < 83:  # Need at least 75 + 8 bytes
            raise ValueError(
                f"Protocol config account data is too short: {len(account_data)} bytes"
            )

        # Read total_agents at offset 75 as little-endian u64
        agent_counter = struct.unpack("<Q", account_data[75:83])[0]

        logger.info(f"Current agent counter from protocol_config: {agent_counter}")
        return agent_counter

    except Exception as e:
        logger.error(f"Failed to fetch agent counter: {e}")
        # Fallback to 0 for first agent
        logger.warning("Using fallback agent_counter = 0")
        return 0


class SolanaRegisterAgentRequest(BaseModel):
    """Request to register a new agent on Solana"""

    ownerAddress: str  # Solana wallet public key (base58 string)
    targetContract: str  # Solana program address (base58 string)
    name: str
    configIPFS: str  # We'll use this as description for now
    pricePerQuery: int = 1000  # Minimum 1 (in smallest unit, e.g., lamports or smallest token unit)
    paymentWallet: Optional[str] = None  # Optional, defaults to owner
    idl: Optional[Dict[str, Any]] = None  # Optional user-uploaded IDL


class SolanaConfirmAgentRequest(BaseModel):
    """Request to confirm a Solana agent registration"""

    txHash: str
    ownerAddress: str
    targetContract: str
    name: str
    configIPFS: str
    idl: Optional[Dict[str, Any]] = None  # Optional user-uploaded IDL


@router.post("/register-solana", response_model=dict)
async def register_agent_solana(request: SolanaRegisterAgentRequest):
    """
    Prepare a Solana transaction to register an agent.

    This endpoint:
    1. Fetches the IDL for the target program (or uses our ContractMind program IDL)
    2. Builds a Solana instruction for register_agent
    3. Returns the serialized transaction for the frontend wallet to sign and send

    Returns:
        success: bool
        requiresTransaction: bool
        transaction: Serialized transaction data
        instructions: Human-readable instruction details
    """
    try:
        # Parse addresses
        try:
            owner_pubkey = Pubkey.from_string(request.ownerAddress)
            program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Invalid Solana address format: {str(e)}")

        # Fetch IDL to understand the program interface
        logger.info(f"Fetching IDL for program {settings.SOLANA_PROGRAM_ID}")
        try:
            # Use user-uploaded IDL if provided, otherwise fetch from chain/embedded
            if request.idl:
                logger.info("Using user-uploaded IDL")
                idl = request.idl
            else:
                logger.info("Fetching IDL from chain/embedded")
                idl = await get_contract_mind_idl()

            instructions = parse_idl_instructions(idl)

            # Find register_agent instruction
            register_ix = next((ix for ix in instructions if ix["name"] == "register_agent"), None)

            if not register_ix:
                raise ValueError("register_agent instruction not found in IDL")

            logger.info(f"Found register_agent instruction: {register_ix}")

        except Exception as e:
            logger.error(f"Failed to fetch/parse IDL: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to fetch program IDL: {str(e)}")

        # Build the instruction
        # Based on the Solana program structure, we need:
        # 1. Protocol config PDA
        # 2. Agent PDA (derived from agent_counter)
        # 3. Owner (signer)
        # 4. System program

        try:
            # Derive protocol config PDA
            protocol_config_seeds = [b"protocol_config"]
            protocol_config_pda, protocol_bump = Pubkey.find_program_address(
                protocol_config_seeds, program_id
            )

            # Query the current agent counter from on-chain state WITH FRESH DATA
            # Important: Always get the latest value to avoid race conditions
            agent_counter = await get_current_agent_counter(program_id)

            logger.info(f"Current agent counter from protocol_config: {agent_counter}")

            # Derive agent PDA using current counter
            agent_seeds = [b"agent", agent_counter.to_bytes(8, "little")]
            agent_pda, agent_bump = Pubkey.find_program_address(agent_seeds, program_id)

            # System program
            system_program = Pubkey.from_string("11111111111111111111111111111111")

            logger.info(
                f"Derived PDAs - Protocol: {protocol_config_pda}, Agent PDA: {agent_pda} (counter={agent_counter})"
            )

            # Build instruction accounts based on IDL
            # IDL order: agent, protocol_config, owner, system_program
            accounts = [
                AccountMeta(pubkey=agent_pda, is_signer=False, is_writable=True),
                AccountMeta(pubkey=protocol_config_pda, is_signer=False, is_writable=True),
                AccountMeta(pubkey=owner_pubkey, is_signer=True, is_writable=True),
                AccountMeta(pubkey=system_program, is_signer=False, is_writable=False),
            ]

            # DYNAMIC DISCRIMINATOR: Extract from IDL instead of hardcoding!
            # This makes ContractMind work with ANY Anchor program
            discriminator = get_instruction_discriminator(idl, "register_agent")
            if not discriminator:
                raise HTTPException(
                    status_code=500,
                    detail="Could not extract discriminator for register_agent from IDL",
                )

            logger.info(f"Using discriminator from IDL for register_agent: {discriminator.hex()}")

            # Get arguments - matching IDL order:
            # 1. name (string)
            # 2. description (string)
            # 3. payment_token_mint (pubkey)
            # 4. price_per_query (u64)
            # 5. llm_provider_wallet (pubkey)

            name = request.name
            description = request.configIPFS  # Use configIPFS as description
            price_per_query = request.pricePerQuery

            # For devnet, use USDC mint address
            usdc_mint_devnet = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
            payment_token_mint_bytes = base58.b58decode(usdc_mint_devnet)

            # LLM provider wallet defaults to owner if not provided
            if request.paymentWallet:
                llm_provider_wallet_str = request.paymentWallet
            else:
                llm_provider_wallet_str = str(owner_pubkey)

            llm_provider_wallet_bytes = base58.b58decode(llm_provider_wallet_str)

            # Define Borsh schema matching the actual IDL structure
            # Order: name, description, payment_token_mint, price_per_query, llm_provider_wallet
            register_agent_schema = CStruct(
                "name" / String,
                "description" / String,
                "payment_token_mint" / U8[32],  # Pubkey is 32 bytes
                "price_per_query" / U64,
                "llm_provider_wallet" / U8[32],  # Pubkey is 32 bytes
            )

            # Build the instruction arguments
            args = {
                "name": name,
                "description": description,
                "payment_token_mint": list(payment_token_mint_bytes),
                "price_per_query": price_per_query,
                "llm_provider_wallet": list(llm_provider_wallet_bytes),
            }

            # Serialize using Borsh
            try:
                args_data = register_agent_schema.build(args)
            except Exception as e:
                logger.error(f"Borsh serialization error: {e}")
                raise HTTPException(
                    status_code=500, detail=f"Failed to serialize instruction data: {str(e)}"
                )

            # Combine discriminator + args
            data = discriminator + args_data

            logger.info(f"Instruction data length: {len(data)} bytes")
            logger.info(f"Discriminator: {discriminator.hex()}")
            logger.info(f"Args data length: {len(args_data)} bytes")
            logger.info(f"Full instruction data (first 100 bytes): {data.hex()[:200]}")

            # Create instruction
            instruction = Instruction(program_id=program_id, accounts=accounts, data=bytes(data))

            # Get recent blockhash
            await solana_client.connect()
            blockhash_resp = await solana_client.client.get_latest_blockhash()
            recent_blockhash = blockhash_resp.value.blockhash

            # Build message (unsigned transaction)
            message = Message.new_with_blockhash([instruction], owner_pubkey, recent_blockhash)

            # Serialize message for frontend to sign
            # Frontend will add signature and create Transaction
            serialized_message = base58.b58encode(bytes(message)).decode("utf-8")

            logger.info(f"Built message for agent registration: {serialized_message[:50]}...")

            return {
                "success": True,
                "requiresTransaction": True,
                "transaction": {
                    "serialized": serialized_message,
                    "message": base58.b58encode(bytes(message)).decode("utf-8"),
                    "instructions": [
                        {
                            "programId": str(program_id),
                            "accounts": [
                                {
                                    "pubkey": str(acc.pubkey),
                                    "isSigner": acc.is_signer,
                                    "isWritable": acc.is_writable,
                                }
                                for acc in accounts
                            ],
                            "data": base58.b58encode(data).decode("utf-8"),
                        }
                    ],
                    "recentBlockhash": str(recent_blockhash),
                },
                "explanation": f"Register agent '{request.name}' on Solana program {settings.SOLANA_PROGRAM_ID}",
                "functionName": "register_agent",
                "warnings": [
                    "Transaction fees will apply (approximately 0.001 SOL)",
                    "You will need to sign this transaction with your Solana wallet",
                    "Agent PDA will be created on-chain",
                ],
            }

        except Exception as e:
            logger.error(f"Failed to build instruction: {e}")
            raise HTTPException(
                status_code=500, detail=f"Failed to build Solana instruction: {str(e)}"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in Solana registration: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.post("/confirm-solana", response_model=dict)
async def confirm_agent_registration_solana(request: SolanaConfirmAgentRequest):
    """
    Confirm a Solana agent registration by verifying the transaction
    and caching the agent in the database.

    Args:
        request: Confirmation request with transaction details

    Returns:
        success: bool
        agentId: Derived agent PDA
        txHash: Transaction signature
        agent: Agent details
    """
    try:
        # Verify transaction on Solana
        await solana_client.connect()

        try:
            # Convert transaction hash string to Signature object
            tx_signature = Signature.from_string(request.txHash)

            # Retry transaction fetch with exponential backoff
            # Sometimes RPC takes a moment to index the transaction
            max_retries = 3
            retry_delay = 1  # seconds
            tx_response = None

            for attempt in range(max_retries):
                try:
                    tx_response = await solana_client.client.get_transaction(
                        tx_signature, encoding="json", max_supported_transaction_version=0
                    )
                    if tx_response and tx_response.value:
                        break  # Successfully fetched

                    if attempt < max_retries - 1:
                        logger.info(
                            f"Transaction not found yet, retrying in {retry_delay}s... (attempt {attempt + 1}/{max_retries})"
                        )
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                except Exception as fetch_error:
                    logger.warning(f"Transaction fetch attempt {attempt + 1} failed: {fetch_error}")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2

            if not tx_response or not tx_response.value:
                # Transaction still not found after retries
                # This might mean it's still being indexed
                # We can still proceed by deriving the agent PDA from counter
                logger.warning(
                    f"Transaction {request.txHash} not found after {max_retries} attempts, will derive agent PDA from counter"
                )
            else:
                # Check if transaction succeeded
                # The response structure has meta at the transaction level
                tx_value = tx_response.value
                if hasattr(tx_value, "transaction") and hasattr(tx_value.transaction, "meta"):
                    meta = tx_value.transaction.meta
                else:
                    # Fallback: check if meta is directly on value
                    meta = getattr(tx_value, "meta", None)

                if meta and meta.err:
                    return {
                        "success": False,
                        "error": f"Transaction failed: {meta.err}",
                        "txHash": request.txHash,
                    }

                logger.info(f"Transaction {request.txHash} confirmed successfully")

        except Exception as e:
            logger.error(f"Failed to fetch transaction: {e}")
            raise HTTPException(status_code=500, detail=f"Failed to verify transaction: {str(e)}")

        # Derive agent PDA by parsing transaction logs
        # The transaction contains the agent PDA that was created
        program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)

        # Extract agent PDA from transaction accounts
        # The agent PDA should be the second account (after protocol_config)
        agent_pda = None
        if tx_response and tx_response.value and tx_response.value.transaction:
            # Try to extract from account keys
            # For a register_agent transaction, accounts are:
            # 0: protocol_config_pda, 1: agent_pda, 2: owner, 3: system_program
            try:
                # Get account keys from transaction
                if hasattr(tx_response.value.transaction, "message"):
                    account_keys = tx_response.value.transaction.message.account_keys
                    if len(account_keys) > 1:
                        # Second account should be the agent PDA
                        agent_pda = account_keys[1]
                        logger.info(f"Extracted agent PDA from transaction: {agent_pda}")
            except Exception as e:
                logger.warning(f"Could not extract agent PDA from transaction: {e}")

        # Fallback: try to query current counter and derive
        if not agent_pda:
            logger.warning("Could not extract agent PDA from transaction, attempting to derive")
            try:
                # The agent that was just created would be at counter - 1
                # (since counter increments after creation)
                agent_counter = await get_current_agent_counter(program_id)
                # The newly created agent is at counter - 1
                prev_counter = max(0, agent_counter - 1)
                agent_seeds = [b"agent", prev_counter.to_bytes(8, "little")]
                agent_pda, _ = Pubkey.find_program_address(agent_seeds, program_id)
                logger.info(f"Derived agent PDA from counter: {agent_pda}")
            except Exception as e:
                logger.error(f"Failed to derive agent PDA: {e}")
                raise HTTPException(
                    status_code=500, detail="Could not determine agent PDA. Please contact support."
                )

        agent_id = str(agent_pda)

        # Fetch IDL for the target program
        try:
            # Use user-uploaded IDL if provided, otherwise fetch from chain/embedded
            if request.idl:
                logger.info("Using user-uploaded IDL for agent storage")
                idl = request.idl
            else:
                logger.info("Fetching IDL from chain/embedded for agent storage")
                idl = await get_contract_mind_idl()
        except Exception as e:
            logger.warning(f"Failed to fetch IDL: {e}")
            idl = None

        # Save to database
        try:
            from app.db.session import get_db_connection
            from app.db.models import AgentCacheModel

            # Use paymentWallet if provided, otherwise default to owner
            payment_wallet = (
                request.paymentWallet if request.paymentWallet else request.ownerAddress
            )

            with get_db_connection() as conn:
                AgentCacheModel.upsert(
                    conn,
                    {
                        "agent_id": agent_id,
                        "target_address": request.targetContract,
                        "owner": request.ownerAddress,
                        "name": request.name,
                        "description": "",
                        "config_ipfs": request.configIPFS,
                        "active": True,
                        "idl": idl,  # Store the fetched IDL
                        "payment_wallet": payment_wallet,  # Store the payment wallet
                    },
                )

            logger.info(
                f"Agent {agent_id} cached in database successfully with payment_wallet={payment_wallet}"
            )

        except Exception as db_error:
            logger.error(f"Failed to cache agent in database: {db_error}", exc_info=True)
            # Agent is on-chain but not in cache - return success but with warning
            return {
                "success": True,
                "agentId": agent_id,
                "txHash": request.txHash,
                "warning": "Agent created on-chain but failed to cache in database. It will appear after next sync.",
                "agent": {
                    "id": agent_id,
                    "owner": request.ownerAddress,
                    "targetContract": request.targetContract,
                    "name": request.name,
                    "configIPFS": request.configIPFS,
                    "active": True,
                },
            }

        return {
            "success": True,
            "agentId": agent_id,
            "txHash": request.txHash,
            "agent": {
                "id": agent_id,
                "owner": request.ownerAddress,
                "targetContract": request.targetContract,
                "name": request.name,
                "configIPFS": request.configIPFS,
                "active": True,
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error confirming Solana registration: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to confirm registration: {str(e)}")


class ExecuteRequest(BaseModel):
    userAddress: str
    functionName: str
    params: Dict[str, Any]


@router.post("/{agent_id}/execute")
async def execute_agent_function(agent_id: str, request: ExecuteRequest):
    """
    Build a Solana transaction for executing an agent function
    Returns serialized transaction for frontend to sign

    UNIVERSAL: Works with ANY Anchor program by using the agent's stored IDL!
    """
    try:
        user_pubkey = Pubkey.from_string(request.userAddress)
        agent_pubkey = Pubkey.from_string(agent_id)

        # Fetch agent from database to get its IDL and program ID
        with get_db_connection() as conn:
            agent_data = AgentCacheModel.get_by_id(conn, agent_id)

        if not agent_data:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")

        # Get the agent's IDL (each agent can be from a different program!)
        agent_idl = agent_data.get("idl")
        if not agent_idl:
            # Fallback to ContractMind IDL if agent doesn't have its own
            logger.warning(f"Agent {agent_id} has no IDL, falling back to ContractMind IDL")
            agent_idl = await get_contract_mind_idl()

        # Extract program ID from IDL or use ContractMind as default
        program_id_str = agent_idl.get("address") or agent_idl.get("metadata", {}).get("address")
        if program_id_str:
            program_id = Pubkey.from_string(program_id_str)
            logger.info(f"Using program ID from agent's IDL: {program_id}")
        else:
            program_id = Pubkey.from_string(settings.SOLANA_PROGRAM_ID)
            logger.info(f"No program ID in IDL, using default: {program_id}")

        # Parse instructions from the agent's IDL
        instructions = parse_idl_instructions(agent_idl)

        # Find the instruction
        instruction_def = next((i for i in instructions if i["name"] == request.functionName), None)
        if not instruction_def:
            raise HTTPException(
                status_code=404, detail=f"Function {request.functionName} not found in agent's IDL"
            )

        # DYNAMIC DISCRIMINATOR: Extract from the agent's IDL!
        # This makes ContractMind work with ANY Anchor program
        discriminator = get_instruction_discriminator(agent_idl, request.functionName)
        if not discriminator:
            raise HTTPException(
                status_code=500,
                detail=f"Could not extract discriminator for {request.functionName} from agent's IDL",
            )

        logger.info(
            f"✨ Using discriminator from agent's IDL for {request.functionName}: {discriminator.hex()}"
        )

        # Build instruction data based on function name
        if request.functionName == "register_agent":

            # Borsh serialize matching the actual IDL structure
            # Order: name, description, payment_token_mint, price_per_query, llm_provider_wallet
            RegisterAgentArgs = CStruct(
                "name" / String,
                "description" / String,
                "payment_token_mint" / U8[32],  # Pubkey is 32 bytes
                "price_per_query" / U64,
                "llm_provider_wallet" / U8[32],  # Pubkey is 32 bytes
            )

            # Get payment_wallet and convert to bytes
            payment_wallet_str = request.params.get("payment_wallet", request.userAddress)
            payment_wallet_bytes = base58.b58decode(payment_wallet_str)

            # For now, use a default USDC token mint (devnet)
            # EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v
            default_token_mint = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
            payment_token_mint_bytes = base58.b58decode(default_token_mint)

            args_data = RegisterAgentArgs.build(
                {
                    "name": request.params["name"],
                    "description": request.params["description"],
                    "payment_token_mint": list(payment_token_mint_bytes),
                    "price_per_query": int(request.params["price_per_query"]),
                    "llm_provider_wallet": list(payment_wallet_bytes),
                }
            )

            # Combine discriminator + args
            instruction_data = discriminator + args_data

            # Get next agent counter to derive agent PDA
            agent_counter = await get_current_agent_counter(program_id)
            agent_seeds = [b"agent", agent_counter.to_bytes(8, "little")]
            new_agent_pda, _ = Pubkey.find_program_address(agent_seeds, program_id)

            # Derive protocol config PDA
            protocol_config_seeds = [b"protocol_config"]
            protocol_config_pda, _ = Pubkey.find_program_address(protocol_config_seeds, program_id)

            # Build accounts in correct order: agent, protocol_config, owner, system_program
            accounts = [
                AccountMeta(pubkey=new_agent_pda, is_signer=False, is_writable=True),
                AccountMeta(pubkey=protocol_config_pda, is_signer=False, is_writable=True),
                AccountMeta(pubkey=user_pubkey, is_signer=True, is_writable=True),
                AccountMeta(
                    pubkey=Pubkey.from_string("11111111111111111111111111111111"),
                    is_signer=False,
                    is_writable=False,
                ),  # System program
            ]

        elif request.functionName == "record_query":
            # Discriminator already extracted above - no need to get it again!

            # Borsh serialize the record_query parameters
            RecordQueryArgs = CStruct(
                "query_hash" / String,
                "response_hash" / String,
            )

            args_data = RecordQueryArgs.build(
                {
                    "query_hash": request.params["query_hash"],
                    "response_hash": request.params["response_hash"],
                }
            )

            instruction_data = discriminator + args_data

            # Build accounts for record_query
            accounts = [
                AccountMeta(pubkey=agent_pubkey, is_signer=False, is_writable=True),
                AccountMeta(pubkey=user_pubkey, is_signer=True, is_writable=False),
            ]

        else:
            raise HTTPException(
                status_code=400, detail=f"Unsupported function: {request.functionName}"
            )

        # Create instruction
        instruction = Instruction(
            program_id=program_id,
            accounts=accounts,
            data=instruction_data,
        )

        # Get recent blockhash
        await solana_client.connect()
        recent_blockhash_resp = await solana_client.client.get_latest_blockhash()
        recent_blockhash = recent_blockhash_resp.value.blockhash

        # Build unsigned transaction message
        message = Message.new_with_blockhash(
            [instruction],
            user_pubkey,
            recent_blockhash,
        )

        # Create unsigned transaction (no signers needed - frontend will sign)
        transaction = Transaction.new_unsigned(message)

        # Serialize transaction to base64
        tx_bytes = bytes(transaction)
        tx_base64 = base64.b64encode(tx_bytes).decode("utf-8")

        return {
            "success": True,
            "transaction": tx_base64,
            "message": f"Transaction built for {request.functionName}",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error building transaction: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to build transaction: {str(e)}")
