/**
 * Solana Program Utilities
 * Helper functions for deriving PDAs and interacting with the ContractMind program
 */

import { PublicKey } from '@solana/web3.js';
import { PROGRAM_IDS } from './config';

/**
 * Derive the Protocol Config PDA
 * This is the global configuration account for the program
 */
export function getProtocolConfigPDA(): [PublicKey, number] {
    const [pda, bump] = PublicKey.findProgramAddressSync(
        [Buffer.from('protocol_config')],
        PROGRAM_IDS.CONTRACT_MIND
    );
    return [pda, bump];
}

/**
 * Derive an Agent PDA from agent ID
 * @param agentId - Numeric agent ID (u64)
 */
export function getAgentPDA(agentId: number): [PublicKey, number] {
    const agentIdBuffer = Buffer.alloc(8);
    agentIdBuffer.writeBigUInt64LE(BigInt(agentId));

    const [pda, bump] = PublicKey.findProgramAddressSync(
        [Buffer.from('agent'), agentIdBuffer],
        PROGRAM_IDS.CONTRACT_MIND
    );
    return [pda, bump];
}

/**
 * Derive a Query Record PDA
 * @param agentId - Agent ID
 * @param queryCount - Query count for this agent
 */
export function getQueryRecordPDA(agentId: number, queryCount: number): [PublicKey, number] {
    const agentIdBuffer = Buffer.alloc(8);
    agentIdBuffer.writeBigUInt64LE(BigInt(agentId));

    const queryCountBuffer = Buffer.alloc(8);
    queryCountBuffer.writeBigUInt64LE(BigInt(queryCount));

    const [pda, bump] = PublicKey.findProgramAddressSync(
        [Buffer.from('query'), agentIdBuffer, queryCountBuffer],
        PROGRAM_IDS.CONTRACT_MIND
    );
    return [pda, bump];
}

/**
 * Get the expected USDC token account for an agent
 * This is where the agent receives payments
 */
export function getAgentTokenAccount(agentOwner: PublicKey, usdcMint: PublicKey): PublicKey {
    // Associated Token Account derivation
    const [ata] = PublicKey.findProgramAddressSync(
        [
            agentOwner.toBuffer(),
            new PublicKey('TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA').toBuffer(),
            usdcMint.toBuffer(),
        ],
        new PublicKey('ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL') // Associated Token Program
    );
    return ata;
}

/**
 * Format lamports to SOL
 */
export function lamportsToSol(lamports: number): string {
    return (lamports / 1e9).toFixed(4);
}

/**
 * Format USDC smallest units to USDC
 * @param amount - Amount in smallest units (6 decimals)
 */
export function formatUSDC(amount: number): string {
    return (amount / 1e6).toFixed(2);
}

/**
 * Parse USDC to smallest units
 * @param usdc - USDC amount (e.g., "10.50")
 */
export function parseUSDC(usdc: string): number {
    return Math.floor(parseFloat(usdc) * 1e6);
}
