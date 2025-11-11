/**
 * Solana address validation utilities
 */

import { PublicKey } from '@solana/web3.js';

/**
 * Check if a string is a valid Solana address (base58-encoded public key)
 * @param address - The address to validate
 * @returns true if valid Solana address, false otherwise
 */
export function isValidSolanaAddress(address: string): boolean {
    try {
        new PublicKey(address);
        return true;
    } catch {
        return false;
    }
}
