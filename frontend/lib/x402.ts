/**
 * x402 Payment Protocol Utilities for Solana
 * Handles HTTP 402 Payment Required flow with USDC transfers
 * Inspired by x402-fetch but adapted for Solana wallets
 */

import {
    Connection,
    PublicKey,
    Transaction,
    LAMPORTS_PER_SOL,
} from '@solana/web3.js';
import {
    getAssociatedTokenAddress,
    createTransferInstruction,
    createAssociatedTokenAccountInstruction,
    getAccount,
} from '@solana/spl-token';
import { X402_CONFIG } from './config';

// ============================================================================
// TYPES
// ============================================================================

export interface PaymentRequirement {
    amount: string; // Amount in USDC (e.g., "0.01")
    recipient: string; // Solana address (base58)
    token: string; // USDC mint address
    facilitator: string; // PayAI facilitator URL
    nonce: string; // Unique payment identifier
    resource: string; // Resource being paid for
}

export interface PaymentProof {
    signature: string; // Transaction signature (base58)
    amount: string;
    recipient: string;
    token: string;
    payer: string; // Sender address
    nonce: string;
    timestamp: number;
}

export interface SolanaWalletAdapter {
    publicKey: PublicKey;
    signTransaction: (tx: Transaction) => Promise<Transaction>;
}

// ============================================================================
// FETCH WRAPPER WITH PAYMENT (Solana version)
// ============================================================================

/**
 * Wraps fetch to automatically handle 402 Payment Required responses
 * Similar to wrapFetchWithPayment from x402-fetch but for Solana
 * 
 * @example
 * const connection = new Connection(clusterApiUrl('devnet'));
 * const fetchWithPayment = wrapFetchWithPayment(connection, wallet);
 * const response = await fetchWithPayment('https://api.example.com/paid-endpoint');
 */
export function wrapFetchWithPayment(
    connection: Connection,
    wallet: SolanaWalletAdapter | null
): typeof fetch {
    return async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
        // First attempt - may return 402
        const response = await fetch(input, init);

        // If not 402 or payments disabled, return as-is
        if (response.status !== 402 || !X402_CONFIG.enabled) {
            return response;
        }

        // Check if wallet is connected
        if (!wallet || !wallet.publicKey) {
            throw new Error('Wallet not connected. Please connect your wallet to make payments.');
        }

        // Extract payment requirement
        const requirement = await extractPaymentRequirement(response);
        if (!requirement) {
            throw new Error('Payment required but no payment details provided');
        }

        console.log('[x402] Payment required:', {
            amount: requirement.amount,
            resource: requirement.resource,
            nonce: requirement.nonce,
        });

        // Execute payment
        const proof = await executePayment(connection, wallet, requirement);

        console.log('[x402] Payment completed:', proof.signature);

        // Retry with payment proof
        const retryHeaders = new Headers(init?.headers);
        retryHeaders.set('X-PAYMENT-RESPONSE', serializePaymentProof(proof));

        const retryResponse = await fetch(input, {
            ...init,
            headers: retryHeaders,
        });

        return retryResponse;
    };
}

// ============================================================================
// PAYMENT REQUIREMENT PARSING
// ============================================================================

/**
 * Parse payment requirements from 402 response header
 * X-PAYMENT format: "amount recipient token facilitator nonce resource"
 */
export function parsePaymentRequirement(header: string): PaymentRequirement {
    const parts = header.split(' ');
    if (parts.length < 6) {
        throw new Error('Invalid payment requirement format');
    }

    const [amount, recipient, token, facilitator, nonce, ...resourceParts] = parts;
    const resource = resourceParts.join(' ');

    return {
        amount,
        recipient,
        token,
        facilitator,
        nonce,
        resource,
    };
}

/**
 * Extract payment requirements from 402 HTTP response
 * Supports both header-based and body-based payment requirements
 */
export async function extractPaymentRequirement(response: Response): Promise<PaymentRequirement | null> {
    const traceId = response.headers.get('X-X402-TRACE-ID') || 'no-trace';
    if (response.status !== 402) {
        return null;
    }

    // First, try to get from X-PAYMENT header (standard x402 protocol)
    const paymentHeader = response.headers.get('X-PAYMENT');
    if (paymentHeader) {
        console.log('[X402-FE] extract from header', { traceId });
        return parsePaymentRequirement(paymentHeader);
    }

    // If no header, try to parse from response body (our backend format)
    try {
        const body = await response.json();
        console.log('[X402-FE] extract from body', { traceId, hasAccepts: !!(body.accepts && body.accepts.length) });

        if (body.accepts && body.accepts.length > 0) {
            const accept = body.accepts[0];

            // Convert backend format to PaymentRequirement format
            return {
                amount: (parseInt(accept.maxAmountRequired) / 1_000_000).toString(), // Convert base units to USDC
                recipient: accept.payTo,
                token: accept.asset,
                facilitator: accept.facilitator || X402_CONFIG.facilitatorUrl,
                nonce: generateNonce(),
                resource: accept.resource
            };
        }
    } catch (e) {
        console.error('[X402-FE] Failed to parse 402 body', { traceId, error: e });
    }

    return null;
}

/**
 * Generate a unique nonce for payment tracking
 */
function generateNonce(): string {
    return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

/**
 * Decode X-PAYMENT-RESPONSE header
 * Similar to decodeXPaymentResponse from x402-fetch
 */
export function decodeXPaymentResponse(header: string | null): PaymentProof | null {
    if (!header) return null;

    const parts = header.split(' ');
    if (parts.length < 7) return null;

    const [signature, payer, amount, recipient, token, nonce, timestamp] = parts;

    return {
        signature,
        payer,
        amount,
        recipient,
        token,
        nonce,
        timestamp: parseInt(timestamp, 10),
    };
}

// ============================================================================
// USDC TRANSFER CREATION
// ============================================================================

/**
 * Create a USDC transfer transaction for payment
 * @param connection Solana connection
 * @param payer User's wallet public key
 * @param requirement Payment requirement from 402 response
 * @returns Prepared transaction ready for signing
 */
export async function createPaymentTransaction(
    connection: Connection,
    payer: PublicKey,
    requirement: PaymentRequirement
): Promise<Transaction> {
    const recipientPubkey = new PublicKey(requirement.recipient);
    const tokenMint = new PublicKey(requirement.token);

    // Convert amount to USDC base units (6 decimals)
    const amount = Math.floor(parseFloat(requirement.amount) * 1_000_000);

    // Basic sanity checks
    if (payer.equals(recipientPubkey)) {
        console.warn('[X402-FE] Recipient equals payer; agent is configured with user wallet. Payment will be a no-op. Consider using a distinct agent payment wallet.');
    }

    // Fetch mint account to ensure it exists
    const mintInfo = await connection.getAccountInfo(tokenMint);
    if (!mintInfo) {
        throw new Error(`USDC mint account not found on this network: ${tokenMint.toBase58()} — switch to a devnet test token or deploy a mock USDC.`);
    }
    // Token program owner should be the SPL Token program id
    const TOKEN_PROGRAM_ID = new PublicKey('TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA');
    if (!mintInfo.owner.equals(TOKEN_PROGRAM_ID)) {
        throw new Error(`Mint account owner mismatch. Expected SPL Token program ${TOKEN_PROGRAM_ID.toBase58()} got ${mintInfo.owner.toBase58()}. Incorrect mint for network.`);
    }
    console.log('[X402-FE] Mint validated', { mint: tokenMint.toBase58(), owner: mintInfo.owner.toBase58(), dataLength: mintInfo.data.length });

    // Get associated token accounts
    const payerTokenAccount = await getAssociatedTokenAddress(tokenMint, payer);
    const recipientTokenAccount = await getAssociatedTokenAddress(tokenMint, recipientPubkey);

    const transaction = new Transaction();

    // Ensure payer token account exists; if not create
    try {
        await getAccount(connection, payerTokenAccount);
    } catch {
        console.log('[X402-FE] Creating payer ATA', { ata: payerTokenAccount.toBase58() });
        transaction.add(
            createAssociatedTokenAccountInstruction(
                payer, // payer funds creation
                payerTokenAccount,
                payer,
                tokenMint
            )
        );
    }

    // Check if recipient token account exists, create if not (skip if payer == recipient and already ensured above)
    try {
        await getAccount(connection, recipientTokenAccount);
    } catch {
        if (!recipientPubkey.equals(payer)) {
            console.log('[X402-FE] Creating recipient ATA', { ata: recipientTokenAccount.toBase58() });
            transaction.add(
                createAssociatedTokenAccountInstruction(
                    payer, // payer covers fees
                    recipientTokenAccount,
                    recipientPubkey,
                    tokenMint
                )
            );
        } else {
            console.log('[X402-FE] Recipient ATA same as payer ATA; skipping duplicate creation');
        }
    }

    // Add transfer instruction
    if (amount <= 0) {
        throw new Error(`Invalid payment amount parsed: ${requirement.amount}`);
    }
    transaction.add(
        createTransferInstruction(
            payerTokenAccount, // from
            recipientTokenAccount, // to (could be same as from)
            payer, // owner
            amount // amount in base units
        )
    );
    console.log('[X402-FE] Added transfer instruction', { from: payerTokenAccount.toBase58(), to: recipientTokenAccount.toBase58(), amountBaseUnits: amount });

    // Get recent blockhash
    const { blockhash } = await connection.getLatestBlockhash();
    transaction.recentBlockhash = blockhash;
    transaction.feePayer = payer;

    console.log('[X402-FE] Prepared payment transaction', { blockhash, feePayer: payer.toBase58(), instructionCount: transaction.instructions.length });

    return transaction;
}

// ============================================================================
// PAYMENT PROOF GENERATION
// ============================================================================

/**
 * Generate payment proof from signed transaction
 * @param signature Transaction signature (base58)
 * @param requirement Payment requirement
 * @param payer Payer public key
 * @returns Payment proof for X-PAYMENT-RESPONSE header
 */
export function generatePaymentProof(
    signature: string,
    requirement: PaymentRequirement,
    payer: PublicKey
): PaymentProof {
    return {
        signature,
        amount: requirement.amount,
        recipient: requirement.recipient,
        token: requirement.token,
        payer: payer.toBase58(),
        nonce: requirement.nonce,
        timestamp: Date.now(),
    };
}

/**
 * Serialize payment proof to base64-encoded JSON for X-PAYMENT-RESPONSE header
 * PayAI facilitator expects: base64( JSON({ signature: <tx_signature> }) )
 * The facilitator will fetch transaction details from the blockchain
 */
export function serializePaymentProof(proof: PaymentProof): string {
    // PayAI facilitator only needs the transaction signature
    // It will fetch and verify the full transaction from the blockchain
    const payload = {
        signature: proof.signature,
    };
    const json = JSON.stringify(payload);
    const base64 = btoa(json); // browser base64 encode
    console.log('[X402-FE] Serialized payment proof', {
        signature: proof.signature.slice(0, 16) + '...',
        payload,
        payloadLength: json.length,
        base64Length: base64.length
    });
    return base64;
}

// ============================================================================
// PAYMENT VERIFICATION
// ============================================================================

/**
 * Verify payment transaction on-chain
 * @param connection Solana connection
 * @param signature Transaction signature
 * @param requirement Payment requirement
 * @returns True if payment is valid and confirmed
 */
export async function verifyPayment(
    connection: Connection,
    signature: string,
    requirement: PaymentRequirement
): Promise<boolean> {
    try {
        // Get transaction details
        const tx = await connection.getTransaction(signature, {
            maxSupportedTransactionVersion: 0,
        });

        if (!tx) {
            console.error('[x402] Transaction not found:', signature);
            return false;
        }

        // Check if transaction was successful
        if (tx.meta?.err) {
            console.error('[x402] Transaction failed:', tx.meta.err);
            return false;
        }

        // Additional verification can be added here
        // - Verify amount matches
        // - Verify recipient matches
        // - Verify token mint matches

        return true;
    } catch (error) {
        console.error('[x402] Payment verification error:', error);
        return false;
    }
}

// ============================================================================
// PAYMENT FLOW HELPERS
// ============================================================================

/**
 * Complete payment flow: create transaction, sign, send, verify
 * @param connection Solana connection
 * @param wallet Wallet adapter with signTransaction method
 * @param requirement Payment requirement from 402 response
 * @returns Payment proof for retry request
 */
export async function executePayment(
    connection: Connection,
    wallet: SolanaWalletAdapter,
    requirement: PaymentRequirement
): Promise<PaymentProof> {
    console.log('[X402] executePayment started', {
        hasWallet: !!wallet,
        hasPublicKey: !!wallet.publicKey,
        requirement
    });

    if (!wallet.publicKey) {
        throw new Error('Wallet not connected');
    }

    try {
        // Create payment transaction
        console.log('[X402] Creating payment transaction...');
        const transaction = await createPaymentTransaction(
            connection,
            wallet.publicKey,
            requirement
        );
        console.log('[X402] Transaction created successfully');

        // Sign transaction - THIS IS WHERE WALLET POPUP SHOULD APPEAR
        console.log('[X402] Requesting wallet signature...');
        const signedTransaction = await wallet.signTransaction(transaction);
        console.log('[X402] Transaction signed successfully');

        // Send transaction
        console.log('[X402] Sending transaction...');
        const signature = await connection.sendRawTransaction(signedTransaction.serialize());
        console.log('[X402] Transaction sent, signature:', signature);

        // Wait for confirmation
        console.log('[X402] Waiting for confirmation...');
        await connection.confirmTransaction(signature, 'confirmed');
        console.log('[X402] Transaction confirmed');

        // Verify payment
        console.log('[X402] Verifying payment...');
        const isValid = await verifyPayment(connection, signature, requirement);
        if (!isValid) {
            throw new Error('Payment verification failed');
        }
        console.log('[X402] Payment verified successfully');

        // Generate proof
        const proof = generatePaymentProof(signature, requirement, wallet.publicKey);
        console.log('[X402] Payment proof generated:', proof.signature);

        return proof;
    } catch (error) {
        console.error('[X402] executePayment error:', error);
        throw error;
    }
}

/**
 * Estimate payment cost (including Solana transaction fees)
 * @param connection Solana connection
 * @param payer User's wallet public key
 * @param requirement Payment requirement
 * @returns Estimated total cost in SOL and USDC
 */
export async function estimatePaymentCost(
    connection: Connection,
    payer: PublicKey,
    requirement: PaymentRequirement
): Promise<{ usdcAmount: number; solFee: number; totalSol: number }> {
    const usdcAmount = parseFloat(requirement.amount);

    // Estimate SOL fee for transaction
    const transaction = await createPaymentTransaction(connection, payer, requirement);
    const fee = await connection.getFeeForMessage(transaction.compileMessage());

    const solFee = fee.value ? fee.value / LAMPORTS_PER_SOL : 0.000005; // fallback estimate

    return {
        usdcAmount,
        solFee,
        totalSol: solFee,
    };
}
