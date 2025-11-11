# x402 Payment Integration - Testing Guide

## Overview
This guide walks through testing the x402 payment integration with PayAI facilitator and Solana blockchain.

## Prerequisites

1. **Environment Setup**
   ```bash
   cd backend
   cp .env.example .env
   # Edit .env and configure:
   # - SOLANA_RPC_URL=https://api.devnet.solana.com
   # - SOLANA_PROGRAM_ID=CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF
   # - X402_ENABLED=true
   # - X402_FACILITATOR_URL=https://facilitator.payai.network
   ```

2. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Solana CLI Setup** (for testing)
   ```bash
   # Install Solana CLI
   sh -c "$(curl -sSfL https://release.solana.com/stable/install)"
   
   # Generate test wallet
   solana-keygen new --outfile ~/.config/solana/test-wallet.json
   
   # Set to devnet
   solana config set --url https://api.devnet.solana.com
   
   # Get devnet SOL
   solana airdrop 2
   ```

4. **Get Test USDC**
   - Visit https://spl-token-faucet.com
   - Mint devnet USDC to your wallet address
   - Or use: `spl-token create-account EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v`

## Testing Flow

### 1. Start the Backend

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

Expected startup logs:
```
🚀 Starting ContractMind Backend...
📊 Initializing database connection pool...
📊 Creating database tables...
⛓️  Initializing Solana blockchain client...
✅ Connected to Solana RPC: https://api.devnet.solana.com
✅ x402 Payment Middleware enabled
✅ ContractMind Backend started successfully!
```

### 2. Test Unprotected Endpoints (No Payment Required)

```bash
# Health check
curl http://localhost:8000/health

# Get agent pricing (free endpoint)
curl http://localhost:8000/api/v1/agents/1/pricing

# Get agent stats (free endpoint)
curl http://localhost:8000/api/v1/agents/1/stats
```

Expected: All return 200 OK without payment requirements.

### 3. Test Protected Endpoint Without Payment (Should Return 402)

```bash
curl -X POST http://localhost:8000/api/v1/agents/1/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is a smart contract?",
    "query_type": "general"
  }' \
  -v
```

Expected Response:
```
< HTTP/1.1 402 Payment Required
< Content-Type: application/json

{
  "detail": "Payment required for this resource",
  "payment_requirements": [
    {
      "version": 1,
      "schemes": [
        {
          "scheme": "exact",
          "network": "solana-devnet",
          "token": "USDC",
          "price": "10000",
          "recipient": "AGENT_PAYMENT_WALLET_ADDRESS"
        }
      ]
    }
  ]
}
```

### 4. Inspect Payment Requirements

The 402 response contains:
- **version**: x402 protocol version (currently 1)
- **schemes**: Array of payment options
  - **scheme**: "exact" (exact amount payment)
  - **network**: "solana-devnet" or "solana"
  - **token**: "USDC" (SPL token)
  - **price**: Amount in smallest units (10000 = 0.01 USDC)
  - **recipient**: Agent's payment wallet address

### 5. Make Payment on Solana

**Option A: Using Solana CLI**
```bash
# Transfer USDC to agent wallet
spl-token transfer \
  EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v \
  0.01 \
  AGENT_PAYMENT_WALLET_ADDRESS \
  --fund-recipient

# Get transaction signature from output
# Example: 5Kq9... (64-character signature)
```

**Option B: Using @solana/web3.js (JavaScript)**
```javascript
import { Connection, Keypair, PublicKey } from '@solana/web3.js';
import { getAssociatedTokenAddress, createTransferInstruction } from '@solana/spl-token';

const connection = new Connection('https://api.devnet.solana.com');
const wallet = Keypair.fromSecretKey(/* your private key */);
const usdcMint = new PublicKey('EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v');
const recipient = new PublicKey('AGENT_PAYMENT_WALLET_ADDRESS');

// Create payment transaction
const senderATA = await getAssociatedTokenAddress(usdcMint, wallet.publicKey);
const recipientATA = await getAssociatedTokenAddress(usdcMint, recipient);

const transaction = new Transaction().add(
  createTransferInstruction(
    senderATA,
    recipientATA,
    wallet.publicKey,
    10000 // 0.01 USDC
  )
);

const signature = await connection.sendTransaction(transaction, [wallet]);
await connection.confirmTransaction(signature);
console.log('Payment signature:', signature);
```

### 6. Create Payment Payload

After making the Solana payment, create the X-PAYMENT header:

```javascript
const paymentPayload = {
  version: 1,
  network: "solana-devnet",
  transaction: "YOUR_SOLANA_SIGNATURE_HERE",
  proof: {
    from: "YOUR_WALLET_ADDRESS",
    to: "AGENT_PAYMENT_WALLET_ADDRESS",
    amount: "10000",
    token: "USDC",
    timestamp: new Date().toISOString()
  }
};

const xPaymentHeader = btoa(JSON.stringify(paymentPayload));
console.log('X-PAYMENT:', xPaymentHeader);
```

### 7. Request Resource WITH Payment

```bash
curl -X POST http://localhost:8000/api/v1/agents/1/query \
  -H "Content-Type: application/json" \
  -H "X-PAYMENT: BASE64_ENCODED_PAYMENT_PAYLOAD" \
  -d '{
    "query": "What is a smart contract?",
    "query_type": "general"
  }' \
  -v
```

Expected Response:
```
< HTTP/1.1 200 OK
< X-PAYMENT-RESPONSE: BASE64_ENCODED_SETTLEMENT_DATA

{
  "success": true,
  "response": "A smart contract is a self-executing program...",
  "agent_id": "1",
  "query_type": "general",
  "payment_verified": true,
  "payment_transaction": "YOUR_SOLANA_SIGNATURE",
  "tokens_used": 150
}
```

### 8. Verify Payment Settlement

The response includes `X-PAYMENT-RESPONSE` header with settlement data:

```javascript
const settlementData = JSON.parse(atob(xPaymentResponseHeader));
console.log(settlementData);
// {
//   "settled": true,
//   "transaction_id": "...",
//   "timestamp": "...",
//   "network": "solana-devnet"
// }
```

### 9. Verify On-Chain Recording

Check if the payment was recorded on Solana:

```bash
# Using Solana Explorer
# Visit: https://explorer.solana.com/address/CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF?cluster=devnet
# Look for recent transactions

# Or using Solana CLI
solana account CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF --url devnet
```

## Testing Different Endpoints

### Query Endpoint (0.01 USDC)
```bash
curl -X POST http://localhost:8000/api/v1/agents/1/query \
  -H "Content-Type: application/json" \
  -H "X-PAYMENT: $PAYMENT_HEADER" \
  -d '{"query": "Explain DeFi", "query_type": "general"}'
```

### Contract Analysis Endpoint (0.05 USDC)
```bash
curl -X POST http://localhost:8000/api/v1/agents/1/analyze \
  -H "Content-Type: application/json" \
  -H "X-PAYMENT: $PAYMENT_HEADER" \
  -d '{
    "contract_address": "0x123...",
    "network": "ethereum",
    "analysis_type": "security"
  }'
```

## Testing Error Cases

### 1. Invalid Payment Signature
```bash
curl -X POST http://localhost:8000/api/v1/agents/1/query \
  -H "X-PAYMENT: $(echo '{"version":1,"transaction":"INVALID"}' | base64)" \
  -H "Content-Type: application/json" \
  -d '{"query": "test"}'
```

Expected: `400 Bad Request` - "Payment verification failed"

### 2. Insufficient Payment Amount
Send 0.005 USDC instead of required 0.01 USDC.

Expected: `400 Bad Request` - "Insufficient payment amount"

### 3. Wrong Recipient
Send payment to different wallet address.

Expected: `400 Bad Request` - "Payment recipient mismatch"

### 4. Expired Payment
Use payment older than 5 minutes (if implemented).

Expected: `400 Bad Request` - "Payment expired"

## Integration Tests

Create automated tests using pytest:

```python
# tests/test_x402_integration.py
import pytest
from httpx import AsyncClient
from app.main import app

@pytest.mark.asyncio
async def test_payment_required_without_header():
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/agents/1/query",
            json={"query": "test", "query_type": "general"}
        )
        assert response.status_code == 402
        assert "payment_requirements" in response.json()

@pytest.mark.asyncio
async def test_successful_payment_flow():
    # This test requires actual Solana testnet interaction
    # or mocked payment service
    pass
```

Run tests:
```bash
cd backend
pytest tests/test_x402_integration.py -v
```

## Debugging

### Enable Debug Logging

In `.env`:
```bash
LOG_LEVEL=DEBUG
```

This will show detailed logs:
```
DEBUG: x402_middleware - Checking path: /api/v1/agents/1/query
DEBUG: x402_middleware - Path is protected, checking for X-PAYMENT header
DEBUG: x402_service - Verifying payment with facilitator
DEBUG: solana_client - Fetching transaction: 5Kq9...
DEBUG: x402_service - Payment verified successfully
```

### Check Solana Client Connection

```bash
curl http://localhost:8000/health
```

Should show Solana connection status in logs.

### Verify Facilitator Availability

```bash
curl https://facilitator.payai.network/supported
```

Expected:
```json
{
  "networks": ["solana-devnet", "solana"],
  "tokens": ["USDC", "SOL"],
  "version": "1.0.0"
}
```

## Common Issues

### Issue: "Failed to connect to Solana"
**Solution**: Check `SOLANA_RPC_URL` in `.env` and network connectivity.

### Issue: "Payment verification failed"
**Solution**: 
1. Verify transaction signature is valid
2. Check payment amount matches requirement
3. Ensure recipient address is correct
4. Wait for transaction confirmation (1-2 seconds on devnet)

### Issue: "Middleware not enforcing payments"
**Solution**:
1. Check `X402_ENABLED=true` in `.env`
2. Verify middleware is added in `main.py`
3. Ensure path matches protected patterns

### Issue: "Agent account not found"
**Solution**: The agent must be registered on-chain first. Run Solana contract deployment/initialization.

## Production Checklist

Before deploying to production:

- [ ] Switch to mainnet RPC: `https://api.mainnet-beta.solana.com`
- [ ] Update `SOLANA_PROGRAM_ID` to mainnet deployment
- [ ] Use mainnet USDC mint: Check current address
- [ ] Set up secure wallet key management (HSM/KMS)
- [ ] Configure production facilitator URL
- [ ] Set appropriate rate limits
- [ ] Enable monitoring and alerts
- [ ] Test payment flow end-to-end on mainnet with small amounts
- [ ] Implement payment retry logic
- [ ] Add payment reconciliation cron job
- [ ] Set up payment analytics dashboard

## Next Steps

1. **Frontend Integration**: Build payment UI using x402 SDK
2. **Mobile Support**: Test with Phantom/Solflare mobile wallets
3. **Payment Analytics**: Track revenue, failed payments, refunds
4. **Agent Dashboard**: Show earnings, query history per agent
5. **Dynamic Pricing**: Implement surge pricing, discounts, subscriptions
