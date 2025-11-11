"""
IDL API endpoints
"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from loguru import logger

from app.utils.idl_utils import (
    get_contract_mind_idl,
    parse_idl_instructions,
    format_instruction_signature,
)

router = APIRouter(prefix="/idl", tags=["idl"])


@router.get("/contract-mind")
async def get_contract_mind_program_idl() -> Dict[str, Any]:
    """
    Get the ContractMind program IDL

    Returns the full IDL with all instructions, accounts, and types.
    This is automatically fetched from on-chain or uses a local fallback.
    """
    try:
        idl = await get_contract_mind_idl()
        return {
            "success": True,
            "idl": idl,
        }
    except Exception as e:
        logger.error(f"Error fetching IDL: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/contract-mind/instructions")
async def get_contract_mind_instructions() -> Dict[str, Any]:
    """
    Get parsed ContractMind program instructions

    Returns a simplified list of available instructions with their signatures.
    Useful for displaying available functions to users.
    """
    try:
        idl = await get_contract_mind_idl()
        instructions = parse_idl_instructions(idl)

        # Add formatted signatures
        for ix in instructions:
            ix["signature"] = format_instruction_signature(ix)

        return {
            "success": True,
            "program_id": idl.get("address"),
            "instructions": instructions,
            "count": len(instructions),
        }
    except Exception as e:
        logger.error(f"Error parsing instructions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/programs/{program_id}")
async def get_program_idl(program_id: str) -> Dict[str, Any]:
    """
    Get IDL for any Solana program by address

    Fetches the IDL from the on-chain IDL account.
    Returns 404 if IDL is not found.
    """
    try:
        from solders.pubkey import Pubkey
        from app.utils.idl_utils import fetch_idl_from_chain

        try:
            pubkey = Pubkey.from_string(program_id)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid program ID")

        idl = await fetch_idl_from_chain(pubkey)

        if not idl:
            raise HTTPException(
                status_code=404,
                detail="IDL not found for this program. The program may not have an on-chain IDL account.",
            )

        return {
            "success": True,
            "program_id": program_id,
            "idl": idl,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching program IDL: {e}")
        raise HTTPException(status_code=500, detail=str(e))
