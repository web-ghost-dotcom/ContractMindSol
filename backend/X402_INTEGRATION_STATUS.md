# Backend x402 Integration Status

## ✅ Completed Implementation

### 1. Dependencies Added (`requirements.txt`)
```python
x402==0.3.0              # PayAI x402 Python SDK
solana==0.34.4           # Solana Python client
solders==0.24.0          # Solana primitives
anchorpy==0.20.1         # Anchor framework Python bindings
base58==2.1.1            # Base58 encoding
```

### 2. Configuration (`app/config.py`)
Added Solana and x402 settings:
- `SOLANA_RPC_URL`: Solana RPC endpoint (devnet/mainnet)
- `SOLANA_NETWORK`: Network identifier ("solana-devnet" or "solana")
- `SOLANA_PROGRAM_ID`: ContractMind program address
- `X402_FACILITATOR_URL`: PayAI facilitator endpoint
- `X402_ENABLED`: Feature flag for x402 payments
- `USDC_MINT_DEVNET/MAINNET`: USDC token mints

### 3. Solana Client (`app/blockchain/solana_client.py`)
**Purpose**: Interface with Solana blockchain and ContractMind program

**Key Functions**:
- `connect()` - Initialize Solana RPC connection
- `get_agent(agent_pda)` - Fetch agent account data
- `verify_payment_signature()` - Verify on-chain transaction
- `get_agent_by_id()` - Derive agent PDA from ID
- `record_query_on_chain()` - Record query via ContractMind program
- `get_payment_token_mint()` - Get USDC mint for network

**Features**:
- Async RPC operations
- PDA derivation for agent accounts
- Transaction verification
- Account data parsing

### 4. x402 Service (`app/services/x402_service.py`)
**Purpose**: Handle x402 payment protocol via PayAI facilitator

**Key Functions**:
- `generate_payment_requirements()` - Create payment requirements object
- `create_402_response()` - Build HTTP 402 response body
- `verify_payment()` - Verify payment with facilitator
- `settle_payment()` - Execute payment via facilitator
- `get_supported_networks()` - Query facilitator capabilities
- `record_payment_on_chain()` - Record to Solana blockchain

**Payment Flow**:
```
1. Client requests resource → No payment
2. Service returns 402 with payment requirements
3. Client sends payment payload in X-PAYMENT header
4. Service verifies with facilitator
5. Service settles via facilitator
6. Service returns resource + X-PAYMENT-RESPONSE
```

### 5. x402 Middleware (`app/middleware/x402_middleware.py`)
**Purpose**: FastAPI middleware to enforce payments on protected routes

**Key Features**:
- Path-based protection (exact match + wildcards)
- Automatic 402 response generation
- X-PAYMENT header decoding
- Payment verification & settlement
- X-PAYMENT-RESPONSE encoding
- Request state attachment for payment info

**Usage**:
```python
app.add_middleware(
    X402PaymentMiddleware,
    protected_paths={
        "/api/v1/agents/*/analyze",
        "/api/v1/agents/*/execute"
    }
)
```

## 📋 Next Steps

### 1. Update Agent Endpoints
**File**: `app/api/v1/agents.py`

Add payment enforcement to agent query endpoints:

```python
from app.middleware.x402_middleware import require_payment
from app.services.x402_service import x402_service

@router.post("/{agent_id}/analyze")
async def analyze_contract(
    agent_id: str,
    request: Request,
    query: AnalyzeRequest
):
    # Payment info available in request.state if paid
    if hasattr(request.state, 'payment_verified'):
        payment_tx = request.state.payment_transaction
        payer = request.state.payer_address
        
        # Record payment on-chain
        await x402_service.record_payment_on_chain(
            agent_id=int(agent_id),
            user_wallet=payer,
            payment_signature=payment_tx,
            amount_paid=query.amount_paid,
            query_type="contract_analysis"
        )
    
    # Process analysis...
    return {"result": "..."}
```

### 2. Fetch Agent-Specific Pricing
**File**: `app/services/agent_service.py`

```python
async def get_agent_payment_config(agent_id: int):
    """Fetch agent's payment wallet and pricing from Solana"""
    agent_pda = await solana_client.get_agent_by_id(agent_id)
    agent_data = await solana_client.get_agent(agent_pda)
    
    return {
        "payment_wallet": agent_data["payment_wallet"],
        "price_per_query": agent_data["price_per_query"],
        "payment_token_mint": agent_data["payment_token_mint"],
        "name": agent_data["name"],
        "is_active": agent_data["is_active"]
    }
```

### 3. Update Middleware with Dynamic Pricing
**File**: `app/middleware/x402_middleware.py`

```python
async def get_payment_requirements(self, request: Request) -> dict:
    # Extract agent_id from path
    agent_id = extract_agent_id_from_path(request.url.path)
    
    # Fetch agent config from Solana
    agent_config = await get_agent_payment_config(agent_id)
    
    if not agent_config["is_active"]:
        raise HTTPException(status_code=404, detail="Agent not active")
    
    return x402_service.generate_payment_requirements(
        resource_url=str(request.url),
        agent_wallet=agent_config["payment_wallet"],
        price_per_query=agent_config["price_per_query"],
        description=f"AI Query: {agent_config['name']}",
        agent_name=agent_config["name"]
    )
```

### 4. Environment Variables
**File**: `.env`

Add these variables:
```bash
# Solana Configuration
SOLANA_RPC_URL=https://api.devnet.solana.com
SOLANA_NETWORK=solana-devnet
SOLANA_PROGRAM_ID=CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF

# x402 Configuration
X402_FACILITATOR_URL=https://facilitator.payai.network
X402_ENABLED=true
X402_DEFAULT_TIMEOUT=60

# Payment Tokens
USDC_MINT_DEVNET=EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v
USDC_MINT_MAINNET=EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v
```

### 5. Main App Integration
**File**: `app/main.py`

```python
from app.middleware.x402_middleware import X402PaymentMiddleware, require_payment

# Add x402 middleware
protected_endpoints = require_payment({
    "/api/v1/agents/*/analyze",
    "/api/v1/agents/*/execute",
    "/api/v1/chat/*/message"
})

app.add_middleware(
    X402PaymentMiddleware,
    protected_paths=protected_endpoints,
    enabled=settings.X402_ENABLED
)

# Initialize Solana connection on startup
from app.blockchain.solana_client import solana_client

@app.on_event("startup")
async def startup_solana():
    await solana_client.connect()

@app.on_event("shutdown")
async def shutdown_solana():
    await solana_client.disconnect()
```

### 6. Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 7. Testing
**File**: `tests/test_x402_integration.py`

```python
import pytest
from fastapi.testclient import TestClient
import base64
import json

def test_payment_required_without_payment():
    response = client.get("/api/v1/agents/1/analyze")
    assert response.status_code == 402
    assert "x402Version" in response.json()
    assert "accepts" in response.json()

def test_successful_payment():
    # Mock payment payload
    payment_payload = {
        "x402Version": 1,
        "scheme": "exact",
        "network": "solana-devnet",
        "payload": {
            "transaction": "base64_encoded_tx"
        }
    }
    
    x_payment = base64.b64encode(
        json.dumps(payment_payload).encode()
    ).decode()
    
    response = client.get(
        "/api/v1/agents/1/analyze",
        headers={"X-PAYMENT": x_payment}
    )
    
    assert response.status_code == 200
    assert "X-PAYMENT-RESPONSE" in response.headers
```

## 🎯 Integration Points

### Frontend → Backend
1. Frontend requests resource without payment
2. Receives HTTP 402 with `accepts` array
3. User approves payment via wallet (Phantom, Solflare, etc.)
4. Frontend includes payment in X-PAYMENT header
5. Backend verifies & settles via PayAI
6. Frontend receives resource + payment receipt

### Backend → Solana
1. Backend derives agent PDA from agent_id
2. Fetches agent config (pricing, wallet, status)
3. After payment, calls `record_query` instruction
4. Updates agent statistics on-chain
5. Triggers revenue distribution (if needed)

### Backend → PayAI Facilitator
1. POST `/verify` - Check payment validity
2. POST `/settle` - Execute payment on Solana
3. GET `/supported` - Check available networks

## 📊 Payment Flow Diagram

```
┌──────────┐                    ┌──────────┐
│ Frontend │                    │ Backend  │
└─────┬────┘                    └────┬─────┘
      │                              │
      │  1. GET /agents/1/analyze    │
      │─────────────────────────────>│
      │                              │
      │  2. 402 + Payment Req        │
      │<─────────────────────────────│
      │                              │
   ┌──▼───────┐                      │
   │  User    │                      │
   │ Approves │                      │
   │ Payment  │                      │
   └──┬───────┘                      │
      │                              │
      │  3. GET + X-PAYMENT header   │
      │─────────────────────────────>│
      │                              │──┐
      │                              │  │ 4. Verify
      │                              │<─┘    with PayAI
      │                              │
      │                              │──┐
      │                              │  │ 5. Settle
      │                              │<─┘    with PayAI
      │                              │
      │                              │──┐
      │                              │  │ 6. Record
      │                              │<─┘    on Solana
      │                              │
      │  7. 200 + Resource + Receipt │
      │<─────────────────────────────│
      │                              │
```

## 🔧 Configuration Matrix

| Environment | RPC URL | Network | Program ID | Facilitator |
|-------------|---------|---------|------------|-------------|
| **Development** | https://api.devnet.solana.com | solana-devnet | CM1ND... | facilitator.payai.network |
| **Staging** | https://api.devnet.solana.com | solana-devnet | CM1ND... | facilitator.payai.network |
| **Production** | https://api.mainnet-beta.solana.com | solana | TBD | facilitator.payai.network |

## 🚀 Deployment Checklist

- [ ] Install dependencies (`pip install -r requirements.txt`)
- [ ] Update `.env` with Solana settings
- [ ] Deploy ContractMind program to devnet
- [ ] Update `SOLANA_PROGRAM_ID` in config
- [ ] Create/register test agents on-chain
- [ ] Add x402 middleware to main app
- [ ] Test payment flow end-to-end
- [ ] Monitor facilitator responses
- [ ] Set up error tracking for payment failures
- [ ] Configure rate limiting (if needed)
- [ ] Test with real USDC on devnet
- [ ] Audit security (payment verification, replay attacks)
- [ ] Deploy to production
