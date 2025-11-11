# X402 Payment Integration - Frontend Flow

## Overview

ContractMind uses the x402 payment protocol to enable micropayments for AI agent queries on Solana. When a user tries to access a protected endpoint (like sending a chat message), the backend returns a **402 Payment Required** response with payment details. The frontend automatically handles the payment flow using the user's connected Solana wallet.

## How It Works

### 1. **User Triggers Protected Action**
User sends a message to an AI agent or queries an agent's capabilities.

```typescript
// Example: Sending a chat message
const response = await api.sendMessage(agentId, message);
```

### 2. **Backend Returns 402 Payment Required**
The backend X402 middleware intercepts the request and returns:

```json
{
  "x402Version": 1,
  "error": "Payment Required",
  "accepts": [
    {
      "scheme": "exact",
      "network": "devnet",
      "maxAmountRequired": "10000",
      "asset": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
      "payTo": "AgentOwnerWalletAddress",
      "resource": "http://localhost:8000/api/v1/chat/{agent_id}/message",
      "description": "AI Agent Query: /api/v1/chat/{agent_id}/message",
      "mimeType": "application/json",
      "outputSchema": null,
      "maxTimeoutSeconds": 60
    }
  ]
}
```

### 3. **Frontend Detects 402 and Extracts Payment Requirements**

The `ApiClient` in `frontend/lib/api.ts` automatically detects the 402 response:

```typescript
// Handle 402 Payment Required
if (response.status === 402 && X402_CONFIG.enabled) {
    const requirement = extractPaymentRequirement(response);
    
    if (!requirement) {
        throw new Error('Payment required but no payment details provided');
    }
    
    // Execute payment
    const proof = await this.handlePayment(requirement);
    
    // Retry request with payment proof
    const retryHeaders: HeadersInit = {
        ...headers,
        'X-PAYMENT-RESPONSE': serializePaymentProof(proof),
    };
    
    const retryResponse = await fetch(url, {
        ...options,
        headers: retryHeaders,
    });
    
    return retryResponse.json();
}
```

### 4. **Payment Execution with Solana Wallet**

The payment is executed using USDC on Solana devnet:

```typescript
// frontend/lib/x402.ts
export async function executePayment(
    connection: Connection,
    wallet: SolanaWalletAdapter,
    requirement: PaymentRequirement
): Promise<PaymentProof> {
    // 1. Parse payment details
    const amount = Math.floor(parseFloat(requirement.amount) * 1_000_000); // Convert to base units
    const recipient = new PublicKey(requirement.recipient);
    const tokenMint = new PublicKey(requirement.token); // USDC mint
    
    // 2. Create USDC transfer transaction
    const transaction = await createPaymentTransaction(
        connection,
        wallet.publicKey,
        requirement
    );
    
    // 3. Sign transaction with user's wallet
    const signedTx = await wallet.signTransaction(transaction);
    
    // 4. Send transaction to Solana
    const signature = await connection.sendRawTransaction(signedTx.serialize());
    
    // 5. Confirm transaction
    await connection.confirmTransaction(signature);
    
    // 6. Generate payment proof
    return generatePaymentProof(signature, requirement, wallet.publicKey.toString());
}
```

### 5. **Payment Proof Sent to Backend**

The payment proof is attached to the retry request:

```typescript
const proof = {
    signature: "5KjFz...", // Transaction signature
    amount: "10000",
    recipient: "AgentOwnerWallet",
    token: "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    payer: "UserWallet",
    nonce: "unique-payment-id",
    timestamp: 1699612345
};

// Serialize and send
headers['X-PAYMENT-RESPONSE'] = serializePaymentProof(proof);
```

### 6. **Backend Verifies Payment via PayAI Facilitator**

The X402 middleware verifies the payment:

```python
# Backend verifies payment
verification_result = await x402_service.verify_payment(
    payment_payload, payment_requirements
)

if not verification_result.get("isValid"):
    return JSONResponse(
        status_code=400,
        content={"error": "Payment verification failed"}
    )

# Settle payment
settlement_result = await x402_service.settle_payment(
    payment_payload, payment_requirements
)

# If valid, allow request to proceed
if settlement_result.get("success"):
    response = await call_next(request)
    return response
```

### 7. **User Receives Response**

After successful payment verification, the original request is processed and the response is returned to the user.

## Frontend Components

### `lib/api.ts` - API Client with X402 Support
- Detects 402 responses
- Triggers payment flow
- Retries request with payment proof

### `lib/x402.ts` - X402 Payment Utilities
- `extractPaymentRequirement()` - Parse 402 response
- `executePayment()` - Create and send USDC transfer
- `createPaymentTransaction()` - Build Solana transaction
- `generatePaymentProof()` - Create proof for verification
- `serializePaymentProof()` - Format proof for header

### `lib/config.ts` - X402 Configuration
```typescript
export const X402_CONFIG = {
    enabled: process.env.NEXT_PUBLIC_X402_ENABLED !== 'false',
    facilitatorUrl: 'https://facilitator.payai.network',
    paymentToken: 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v', // USDC devnet
};
```

## Protected Endpoints

The following endpoints require payment:

| Endpoint | Description | Default Price |
|----------|-------------|---------------|
| `/api/v1/agents/{agent_id}/query` | Query agent capabilities | 0.01 USDC |
| `/api/v1/agents/{agent_id}/analyze` | Analyze with agent | 0.01 USDC |
| `/api/v1/chat/{agent_id}/message` | Send chat message | 0.01 USDC |

**Note:** Agent registration via `/api/v1/agents/{agent_id}/execute` is **FREE** and not protected.

## Payment Flow Diagram

```
┌─────────────┐
│   User      │
│  (Frontend) │
└──────┬──────┘
       │
       │ 1. Send message to agent
       ▼
┌─────────────┐
│   Backend   │
│ X402 Middleware│
└──────┬──────┘
       │
       │ 2. No payment? Return 402
       ▼
┌─────────────┐
│  Frontend   │
│  Detects 402│
└──────┬──────┘
       │
       │ 3. Extract payment requirements
       ▼
┌─────────────┐
│   Solana    │
│   Wallet    │
└──────┬──────┘
       │
       │ 4. Sign USDC transfer
       ▼
┌─────────────┐
│   Solana    │
│  Network    │
└──────┬──────┘
       │
       │ 5. Transaction confirmed
       ▼
┌─────────────┐
│  Frontend   │
│  Retry with │
│    Proof    │
└──────┬──────┘
       │
       │ 6. X-PAYMENT-RESPONSE header
       ▼
┌─────────────┐
│   Backend   │
│   Verify    │
│   via PayAI │
└──────┬──────┘
       │
       │ 7. Payment valid? Process request
       ▼
┌─────────────┐
│   Response  │
│   to User   │
└─────────────┘
```

## Testing the Payment Flow

### Prerequisites
1. **Solana Wallet** connected (Phantom, Solflare, etc.)
2. **Devnet SOL** for transaction fees
3. **Devnet USDC** for payments

Get test USDC:
```bash
# Get devnet SOL
solana airdrop 2

# Get devnet USDC (from faucet or swap)
# USDC Mint: EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v
```

### Testing Steps

1. **Connect Wallet** to the app at `http://localhost:3000`

2. **Navigate to Chat** with an agent

3. **Send a Message** - This will trigger the payment flow

4. **Wallet Popup** will appear asking to sign the USDC transfer

5. **Approve Transaction** - Payment will be sent

6. **Automatic Retry** - Frontend retries with payment proof

7. **Response Received** - Original request succeeds

### Debugging

Enable console logs in browser DevTools:

```typescript
// Look for these logs in console:
console.log('[x402] Payment required:', requirement);
console.log('[x402] Payment completed:', proof.signature);
console.log('[x402] Retrying request with payment proof');
```

Backend logs:

```python
logger.info(f"Creating 402 response for agent {agent_id} with payment wallet: {agent_wallet}")
logger.info(f"Payment verification succeeded for {payment_signature}")
logger.info(f"Payment settled: {settlement_result}")
```

## Configuration

### Frontend (.env.local)
```bash
# Enable x402 payments
NEXT_PUBLIC_X402_ENABLED=true

# PayAI facilitator URL
NEXT_PUBLIC_X402_FACILITATOR_URL=https://facilitator.payai.network

# Solana network
NEXT_PUBLIC_SOLANA_NETWORK=devnet
NEXT_PUBLIC_SOLANA_RPC_URL=https://api.devnet.solana.com
```

### Backend (config.py)
```python
# X402 Configuration
X402_ENABLED = True
X402_FACILITATOR_URL = "https://facilitator.payai.network"
X402_PRICE_PER_QUERY = 10_000  # 0.01 USDC in base units
```

## Agent Payment Wallet

Each agent has a `payment_wallet` field that specifies where payments should be sent:

- Set during agent creation (defaults to agent owner's wallet)
- Stored in `agents_cache.payment_wallet` column
- Used by X402 middleware for payment requirements

### Setting Payment Wallet

When creating an agent:

```typescript
// Via form
const agent = {
    ownerAddress: "YourWalletAddress",
    targetContract: "ProgramAddress",
    name: "MyAgent",
    configIPFS: "description",
    pricePerQuery: 1000,
    paymentWallet: "CustomPaymentWallet", // Optional
};
```

If not provided, defaults to `ownerAddress`.

## Security Considerations

1. **Payment Verification** - All payments verified via PayAI facilitator
2. **Transaction Confirmation** - Waits for Solana confirmation
3. **Nonce/Timestamp** - Prevents replay attacks
4. **Amount Validation** - Backend validates payment amount matches requirement
5. **Recipient Validation** - Ensures payment went to correct wallet

## Troubleshooting

### "Wallet not connected"
- Ensure Solana wallet is connected to the app
- Check that wallet is on devnet

### "Insufficient USDC balance"
- Get devnet USDC from faucet
- Check token account exists

### "Payment verification failed"
- Check PayAI facilitator is reachable
- Verify transaction was confirmed on-chain
- Check logs for specific error

### "Transaction failed"
- Ensure sufficient SOL for transaction fees
- Check recipient token account exists (will be created automatically)
- Verify USDC mint address is correct

## Related Files

- `frontend/lib/api.ts` - API client with x402 support
- `frontend/lib/x402.ts` - Payment utilities
- `frontend/lib/config.ts` - Configuration
- `backend/app/middleware/x402_middleware.py` - Payment enforcement
- `backend/app/services/x402_service.py` - Payment verification
- `backend/app/api/v1/agents_solana.py` - Agent creation with payment wallet

## References

- [X402 Protocol Specification](https://github.com/PayAI-Protocol/x402)
- [PayAI Facilitator Documentation](https://payai.network/docs)
- [Solana SPL Token Program](https://spl.solana.com/token)
- [USDC on Solana](https://www.circle.com/en/usdc-multichain/solana)
