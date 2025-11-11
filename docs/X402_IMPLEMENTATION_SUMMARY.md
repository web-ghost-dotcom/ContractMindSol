# X402 Real Wallet Integration - Summary

## What We Did

Implemented full agent-specific wallet support for X402 payments, replacing `PLACEHOLDER_WALLET` with real Solana addresses.

## Changes Made

### 1. Database Migration ✅
**File:** `backend/scripts/add_payment_wallet_column.py`

Added `payment_wallet VARCHAR(100)` column to `agents_cache` table:

```sql
ALTER TABLE agents_cache 
ADD COLUMN payment_wallet VARCHAR(100);
```

This stores the wallet address where payments should be sent when users interact with the agent.

### 2. Agent Creation Updates ✅
**File:** `backend/app/api/v1/agents_solana.py`

Modified agent registration to store payment wallet:

```python
# Use paymentWallet if provided, otherwise default to owner
payment_wallet = request.paymentWallet if request.paymentWallet else request.ownerAddress

AgentCacheModel.upsert(conn, {
    "agent_id": agent_id,
    "target_address": request.targetContract,
    "owner": request.ownerAddress,
    "name": request.name,
    "description": "",
    "config_ipfs": request.configIPFS,
    "active": True,
    "idl": idl,
    "payment_wallet": payment_wallet,  # ✅ New field
})
```

**API Changes:**
- `SolanaRegisterAgentRequest` now accepts optional `paymentWallet` field
- Defaults to `ownerAddress` if not provided
- Stored in database for future x402 requests

### 3. Database Model Updates ✅
**File:** `backend/app/db/models.py`

Updated `AgentCacheModel`:

```python
# Upsert now includes payment_wallet
INSERT INTO agents_cache (
    agent_id, target_address, owner, name, description, 
    config_ipfs, active, idl, payment_wallet  # ✅ Added
) VALUES (...)

# Get by ID returns payment_wallet
"payment_wallet": row[10]  # ✅ Added to result
```

### 4. X402 Middleware Updates ✅
**File:** `backend/app/middleware/x402_middleware.py`

Added two key methods:

#### a) `_extract_agent_id_from_path()`
Extracts agent ID from URL patterns:
- `/api/v1/agents/{agent_id}/query`
- `/api/v1/chat/{agent_id}/message`

#### b) Updated `get_payment_requirements()` and `create_payment_required_response()`
```python
# Extract agent_id from path
agent_id = self._extract_agent_id_from_path(path)

# Fetch agent from database
if agent_id:
    with get_db_connection() as conn:
        agent = AgentCacheModel.get_by_id(conn, agent_id)
        
        if agent:
            # Use agent's payment wallet if available, otherwise use owner
            agent_wallet = agent.get("payment_wallet") or agent.get("owner") or "PLACEHOLDER_WALLET"
            agent_name = agent.get("name", "ContractMind Agent")
```

**Fallback Chain:**
1. Use `payment_wallet` if set
2. Use `owner` if `payment_wallet` is NULL
3. Use `"PLACEHOLDER_WALLET"` only as last resort (if agent not found)

### 5. Documentation ✅
**File:** `docs/X402_PAYMENT_FLOW.md`

Created comprehensive documentation covering:
- How X402 protocol works
- Frontend payment flow (step-by-step)
- Backend verification process
- Code examples for each step
- Testing instructions
- Troubleshooting guide
- Security considerations

## How It Works Now

### Agent Creation
```typescript
// User creates agent
const agent = {
    ownerAddress: "YourWalletAddress",
    targetContract: "ProgramAddress",
    name: "MyAgent",
    configIPFS: "description",
    pricePerQuery: 1000,
    paymentWallet: "CustomPaymentWallet", // Optional - defaults to ownerAddress
};
```

### Payment Flow
1. **User sends message** to agent
2. **Backend X402 middleware**:
   - Extracts `agent_id` from path
   - Fetches agent from database
   - Gets `payment_wallet` (or falls back to `owner`)
   - Returns 402 with real wallet address
3. **Frontend**:
   - Detects 402 response
   - Extracts payment requirements
   - Creates USDC transfer to agent's wallet
   - Signs with user's Solana wallet
   - Sends transaction to blockchain
   - Retries request with payment proof
4. **Backend verifies payment**:
   - Verifies via PayAI facilitator
   - Settles payment
   - Processes original request

## Testing Results

```bash
$ ./test_x402_real_wallet.sh

✅ Found agent: AmhDBUUxxcgFfk4wP75qY6QWeduuTeNZB23xAQMqyEVY
Name: testing 5
Owner: 4YYijywkTGoVXZRo1s8pWJcmFtT9qHvB6Uuj9DBWL99p

✅ Correctly returned 402 Payment Required

Payment Requirements:
  Price: 10000 USDC base units (0.010000 USDC)
  Pay To: 4YYijywkTGoVXZRo1s8pWJcmFtT9qHvB6Uuj9DBWL99p  ← REAL WALLET!
  Network: devnet
  Asset: EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v

✅ Using REAL agent wallet (not placeholder)!
```

## Frontend Integration

The frontend already has full X402 support built-in:

### Files Involved
- `frontend/lib/api.ts` - API client with automatic 402 handling
- `frontend/lib/x402.ts` - Payment execution utilities
- `frontend/lib/config.ts` - X402 configuration

### Automatic Payment Flow
```typescript
// Frontend ApiClient automatically handles 402
if (response.status === 402 && X402_CONFIG.enabled) {
    // 1. Extract payment requirement
    const requirement = extractPaymentRequirement(response);
    
    // 2. Execute USDC transfer
    const proof = await this.handlePayment(requirement);
    
    // 3. Retry with payment proof
    const retryResponse = await fetch(url, {
        headers: {
            'X-PAYMENT-RESPONSE': serializePaymentProof(proof),
        }
    });
    
    return retryResponse.json();
}
```

## Protected Endpoints

| Endpoint | Description | Status |
|----------|-------------|--------|
| `/api/v1/agents/{agent_id}/query` | Query agent capabilities | 💰 Requires payment |
| `/api/v1/agents/{agent_id}/analyze` | Analyze with agent | 💰 Requires payment |
| `/api/v1/chat/{agent_id}/message` | Send chat message | 💰 Requires payment |
| `/api/v1/agents/{agent_id}/execute` | Execute agent action | ✅ FREE (for registration) |

## Configuration

### Backend (.env or config.py)
```python
X402_ENABLED = True
X402_FACILITATOR_URL = "https://facilitator.payai.network"
X402_PRICE_PER_QUERY = 10_000  # 0.01 USDC
```

### Frontend (.env.local)
```bash
NEXT_PUBLIC_X402_ENABLED=true
NEXT_PUBLIC_X402_FACILITATOR_URL=https://facilitator.payai.network
NEXT_PUBLIC_SOLANA_NETWORK=devnet
```

## Database Schema

```sql
CREATE TABLE agents_cache (
    agent_id VARCHAR(100) PRIMARY KEY,
    target_address VARCHAR(100) NOT NULL,
    owner VARCHAR(100) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    config_ipfs TEXT,
    active BOOLEAN DEFAULT true,
    idl JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    payment_wallet VARCHAR(100)  -- ✅ NEW COLUMN
);
```

## Security Features

1. **Payment Verification** - All payments verified via PayAI facilitator
2. **Transaction Confirmation** - Waits for Solana blockchain confirmation
3. **Nonce/Timestamp** - Prevents replay attacks
4. **Amount Validation** - Backend validates payment amount
5. **Recipient Validation** - Ensures payment went to correct wallet
6. **Agent-Specific Wallets** - Each agent receives payments to their own wallet

## Future Enhancements

### Configurable Pricing
Currently all queries cost 0.01 USDC. Could add:
```sql
ALTER TABLE agents_cache ADD COLUMN price_per_query INTEGER DEFAULT 10000;
```

### Revenue Sharing
Implement the protocol's revenue sharing:
- Agent owner: X%
- Platform: Y%
- LLM provider: Z%

### Payment History
Track all payments in database:
```sql
CREATE TABLE payment_history (
    id SERIAL PRIMARY KEY,
    agent_id VARCHAR(100) REFERENCES agents_cache(agent_id),
    payer VARCHAR(100),
    amount INTEGER,
    signature VARCHAR(100),
    timestamp TIMESTAMP DEFAULT NOW()
);
```

## Testing the Full Flow

### Prerequisites
1. Solana wallet (Phantom, Solflare, etc.)
2. Devnet SOL for transaction fees
3. Devnet USDC for payments

### Get Test Tokens
```bash
# Get devnet SOL
solana airdrop 2

# Get devnet USDC
# Mint: EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v
# Use a faucet or swap on devnet
```

### Test Steps
1. Connect wallet to app at `http://localhost:3000`
2. Navigate to chat with an agent
3. Send a message
4. Wallet popup will appear for USDC transfer approval
5. Approve the transaction
6. Frontend automatically retries with payment proof
7. Message is processed and response returned

### Verify Payment
Check on Solana Explorer (devnet):
- Transaction signature from wallet popup
- Should show USDC transfer to agent's wallet
- Verify amount matches 0.01 USDC (10,000 base units)

## Files Changed

1. ✅ `backend/scripts/add_payment_wallet_column.py` - Migration script
2. ✅ `backend/app/db/models.py` - Database model updates
3. ✅ `backend/app/api/v1/agents_solana.py` - Agent creation updates
4. ✅ `backend/app/middleware/x402_middleware.py` - Payment wallet fetching
5. ✅ `docs/X402_PAYMENT_FLOW.md` - Comprehensive documentation
6. ✅ `test_x402_real_wallet.sh` - Testing script

## Conclusion

X402 payment integration is now complete with real wallet support:

- ✅ Real Solana wallet addresses used (no more placeholders)
- ✅ Agent-specific payment wallets
- ✅ Automatic fallback to owner wallet
- ✅ Full frontend support (already built-in)
- ✅ PayAI facilitator integration
- ✅ Comprehensive documentation
- ✅ Testing scripts

Users can now:
- Create agents with custom payment wallets
- Query agents by paying with USDC
- Receive payments directly to their wallets
- All payments verified via PayAI on Solana devnet

Ready for production testing! 🚀
