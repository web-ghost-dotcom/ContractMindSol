# ContractMind x402 Payment Integration Guide

## Overview

This guide explains how ContractMind integrates the x402 HTTP payment protocol for pay-per-use AI agent interactions on Solana.

## What is x402?

x402 is an HTTP status code meaning "Payment Required". It's a standardized protocol for micropayments in API interactions:

1. Client requests a resource
2. Server responds with `402 Payment Required` + payment details
3. Client pays via blockchain
4. Client retries request with payment proof
5. Server verifies payment and delivers resource

## Architecture

```
┌─────────────┐
│   Client    │
│  (Frontend) │
└──────┬──────┘
       │ 1. POST /agents/analyze (no payment)
       ▼
┌─────────────────┐
│   API Gateway   │
│   (FastAPI)     │
└──────┬──────────┘
       │ 2. Returns 402 + payment requirements
       ▼
┌─────────────┐
│   Client    │
│  (Pays via  │
│  Solana)    │
└──────┬──────┘
       │ 3. POST /agents/analyze (with X-PAYMENT header)
       ▼
┌─────────────────┐
│  PayAI/Direct   │
│  Verification   │
└──────┬──────────┘
       │ 4. Verifies SPL token transfer
       ▼
┌─────────────────┐
│    Backend      │
│ (Delivers AI    │
│   Analysis)     │
└─────────────────┘
```

## Payment Flow Details

### Step 1: Initial Request (No Payment)

**Client Request:**
```http
POST /api/v1/agents/gpt4-agent/analyze
Content-Type: application/json

{
  "contract_address": "0x123...",
  "query": "Analyze this contract"
}
```

**Server Response (402):**
```http
HTTP/1.1 402 Payment Required
Content-Type: application/json

{
  "error": "Payment Required",
  "paymentRequirements": {
    "maxAmountRequired": "0.01",
    "asset": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    "network": "solana",
    "payTo": "AgentWallet1234...",
    "scheme": "exact",
    "metadata": {
      "agent_id": "gpt4-agent",
      "resource_type": "contract_analysis",
      "estimated_time": "2-5s"
    }
  }
}
```

### Step 2: Client Makes Payment

The client creates and sends an SPL token transfer:

```typescript
// Frontend payment handling
import { useConnection, useWallet } from '@solana/wallet-adapter-react';
import { createTransferInstruction } from '@solana/spl-token';

async function payForResource(paymentReq: PaymentRequirements) {
  const { connection } = useConnection();
  const { publicKey, signTransaction } = useWallet();
  
  // Create SPL token transfer
  const amount = parseFloat(paymentReq.maxAmountRequired) * 1e6; // USDC decimals
  
  const transferIx = createTransferInstruction(
    userTokenAccount,
    new PublicKey(paymentReq.payTo),
    publicKey,
    amount
  );
  
  const tx = new Transaction().add(transferIx);
  const signed = await signTransaction(tx);
  const signature = await connection.sendRawTransaction(signed.serialize());
  
  // Wait for confirmation
  await connection.confirmTransaction(signature);
  
  return signature;
}
```

### Step 3: Retry with Payment Proof

**Client Request with Payment:**
```http
POST /api/v1/agents/gpt4-agent/analyze
Content-Type: application/json
X-PAYMENT: eyJzaWduYXR1cmUiOiI1eEs3ajhabiIsImZyb20iOiJ1c2VyV2FsbGV0IiwiYW1vdW50IjoiMC4wMSIsInRva2VuIjoiVVNEQyJ9

{
  "contract_address": "0x123...",
  "query": "Analyze this contract"
}
```

X-PAYMENT header contains base64-encoded JSON:
```json
{
  "signature": "5xK7j8Zn...",
  "from": "userWallet123...",
  "amount": "0.01",
  "token": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
}
```

### Step 4: Backend Verification

Backend verifies the payment before delivering the resource:

```python
from app.services.payai_service import PayAIService
from app.services.x402_service import X402Service

@router.post("/agents/{agent_id}/analyze")
async def analyze_contract(
    agent_id: str,
    request: AnalyzeRequest,
    x_payment: Optional[str] = Header(None),
):
    agent = await get_agent(agent_id)
    
    # Check if payment provided
    if not x_payment:
        return JSONResponse(
            status_code=402,
            content={
                "error": "Payment Required",
                "paymentRequirements": X402Service.create_payment_requirements(
                    agent=agent,
                    resource_type="contract_analysis"
                )
            }
        )
    
    # Verify payment
    verification = await PayAIService.verify_payment(
        payment_header=x_payment,
        expected_amount=agent.price_per_query,
        expected_token=agent.payment_token_mint,
        expected_recipient=agent.payment_wallet,
    )
    
    if not verification.is_valid:
        raise HTTPException(402, "Payment verification failed")
    
    if verification.amount < agent.price_per_query:
        # Handle underpayment
        await handle_underpayment(verification)
        raise HTTPException(402, "Insufficient payment")
    
    # Record query on-chain
    await record_query_on_solana(
        agent_id=agent.agent_id,
        user=verification.from_address,
        payment_signature=verification.signature,
        amount_paid=verification.amount,
        query_type="contract_analysis"
    )
    
    # Execute AI analysis
    result = await execute_analysis(agent, request)
    
    return {
        "result": result,
        "payment_receipt": {
            "signature": verification.signature,
            "amount": verification.amount,
            "timestamp": verification.timestamp
        }
    }
```

## Payment Verification Methods

### Option 1: PayAI Facilitator (Recommended)

Use PayAI's verification service:

```python
class PayAIService:
    PAYAI_API = "https://api.payai.com/verify"
    
    @staticmethod
    async def verify_payment(
        payment_header: str,
        expected_amount: Decimal,
        expected_token: str,
        expected_recipient: str,
    ) -> PaymentVerification:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                PayAIService.PAYAI_API,
                json={
                    "payment": payment_header,
                    "network": "solana",
                    "expectedAmount": str(expected_amount),
                    "expectedToken": expected_token,
                    "expectedRecipient": expected_recipient,
                }
            )
            
            data = response.json()
            return PaymentVerification(
                is_valid=data["valid"],
                amount=Decimal(data["amount"]),
                signature=data["signature"],
                from_address=data["from"],
                timestamp=data["timestamp"],
            )
```

### Option 2: Direct On-Chain Verification

Verify directly on Solana:

```python
from solana.rpc.async_api import AsyncClient
from solders.signature import Signature

async def verify_payment_on_chain(
    payment_signature: str,
    expected_amount: int,
    expected_token: str,
    expected_recipient: str,
) -> bool:
    client = AsyncClient("https://api.mainnet-beta.solana.com")
    
    try:
        # Get transaction
        sig = Signature.from_string(payment_signature)
        tx = await client.get_transaction(
            sig,
            encoding="jsonParsed",
            max_supported_transaction_version=0
        )
        
        if not tx.value:
            return False
        
        # Parse SPL token transfer
        for instruction in tx.value.transaction.message.instructions:
            if instruction.program_id == TOKEN_PROGRAM_ID:
                transfer_data = parse_transfer_instruction(instruction)
                
                # Verify details
                if (transfer_data.mint == expected_token and
                    transfer_data.destination == expected_recipient and
                    transfer_data.amount >= expected_amount):
                    return True
        
        return False
        
    finally:
        await client.close()
```

## Handling Edge Cases

### Underpayment

When user pays less than required:

```python
class UnderpaymentStrategy(Enum):
    REJECT = "reject"           # Reject and log
    PARTIAL = "partial"         # Deliver proportional value
    REFUND = "refund"          # Automatic refund

async def handle_underpayment(
    verification: PaymentVerification,
    expected: Decimal,
    strategy: UnderpaymentStrategy = UnderpaymentStrategy.REJECT
):
    shortage = expected - verification.amount
    ratio = verification.amount / expected
    
    await log_underpayment(
        tx_signature=verification.signature,
        expected=expected,
        received=verification.amount,
        shortage=shortage,
    )
    
    if strategy == UnderpaymentStrategy.REJECT:
        # Just reject - user loses funds
        # (Harsh but simple)
        pass
    
    elif strategy == UnderpaymentStrategy.PARTIAL:
        # Deliver reduced service
        if ratio >= 0.9:  # Within 10% tolerance
            return await deliver_service(quality=ratio)
        else:
            # Too low, reject
            pass
    
    elif strategy == UnderpaymentStrategy.REFUND:
        # Refund if very low (<50%)
        if ratio < 0.5:
            await execute_refund(
                to=verification.from_address,
                amount=verification.amount,
                original_tx=verification.signature
            )
```

### Overpayment

When user pays more than required:

```python
async def handle_overpayment(
    verification: PaymentVerification,
    expected: Decimal,
):
    overpayment = verification.amount - expected
    
    # Log for analytics
    await log_overpayment(
        tx_signature=verification.signature,
        expected=expected,
        received=verification.amount,
        extra=overpayment,
    )
    
    # Options:
    # 1. Keep as tip/donation
    # 2. Credit to user account
    # 3. Automatic refund of excess
    
    if overpayment > expected * Decimal('0.1'):  # >10% extra
        # Significant overpayment - credit to account
        await credit_user_account(
            user=verification.from_address,
            amount=overpayment
        )
```

### Network Delays

Handle confirmation delays:

```python
from asyncio import wait_for, TimeoutError

async def wait_for_payment_confirmation(
    signature: str,
    timeout: int = 30  # seconds
) -> bool:
    client = AsyncClient(RPC_URL)
    
    try:
        # Wait for confirmation with timeout
        await wait_for(
            client.confirm_transaction(signature),
            timeout=timeout
        )
        return True
    
    except TimeoutError:
        # Check if transaction exists but unconfirmed
        tx = await client.get_transaction(signature)
        if tx:
            # Transaction exists but not confirmed
            return "pending"
        else:
            # Transaction doesn't exist
            return False
    
    finally:
        await client.close()
```

### Failed Transactions

Handle transaction failures:

```python
async def handle_failed_payment(
    signature: str,
    user: str,
):
    client = AsyncClient(RPC_URL)
    
    try:
        tx = await client.get_transaction(signature)
        
        if tx and tx.value.meta.err:
            # Transaction failed on-chain
            error = tx.value.meta.err
            
            await log_failed_payment(
                signature=signature,
                user=user,
                error=str(error),
                reason="transaction_failed"
            )
            
            # Notify user
            await notify_user(
                user=user,
                message=f"Payment failed: {error}",
                action="retry_payment"
            )
        
        else:
            # Transaction not found
            await log_failed_payment(
                signature=signature,
                user=user,
                reason="transaction_not_found"
            )
    
    finally:
        await client.close()
```

## Frontend Implementation

### React Component for x402 Payment

```typescript
'use client';

import { useState } from 'react';
import { useConnection, useWallet } from '@solana/wallet-adapter-react';
import { Transaction } from '@solana/web3.js';

interface X402PaymentGatewayProps {
  agentId: string;
  onSuccess: (result: any) => void;
}

export function X402PaymentGateway({ agentId, onSuccess }: X402PaymentGatewayProps) {
  const { connection } = useConnection();
  const { publicKey, signTransaction } = useWallet();
  const [paymentRequired, setPaymentRequired] = useState<any>(null);
  const [processing, setProcessing] = useState(false);

  const requestResource = async (message: string) => {
    try {
      // Initial request without payment
      const response = await fetch(`/api/agents/${agentId}/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message }),
      });

      if (response.status === 402) {
        // Payment required - show payment UI
        const data = await response.json();
        setPaymentRequired(data.paymentRequirements);
        return;
      }

      // Success - already paid or no payment needed
      const result = await response.json();
      onSuccess(result);
      
    } catch (error) {
      console.error('Request failed:', error);
    }
  };

  const executePayment = async () => {
    if (!publicKey || !signTransaction || !paymentRequired) return;

    setProcessing(true);

    try {
      // Create and send payment transaction
      const signature = await sendPayment(
        paymentRequired.payTo,
        parseFloat(paymentRequired.maxAmountRequired),
        paymentRequired.asset
      );

      // Wait for confirmation
      await connection.confirmTransaction(signature);

      // Create payment proof
      const paymentProof = btoa(JSON.stringify({
        signature,
        from: publicKey.toBase58(),
        amount: paymentRequired.maxAmountRequired,
        token: paymentRequired.asset,
      }));

      // Retry request with payment
      const response = await fetch(`/api/agents/${agentId}/analyze`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-PAYMENT': paymentProof,
        },
        body: JSON.stringify({ message: 'Analyze contract' }),
      });

      if (response.ok) {
        const result = await response.json();
        onSuccess(result);
        setPaymentRequired(null);
      } else {
        throw new Error(`Request failed: ${response.statusText}`);
      }

    } catch (error) {
      console.error('Payment failed:', error);
      alert('Payment failed. Please try again.');
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div>
      {paymentRequired ? (
        <div className="payment-modal">
          <h3>Payment Required</h3>
          <p>Amount: {paymentRequired.maxAmountRequired} USDC</p>
          <p>Agent: {agentId}</p>
          <button onClick={executePayment} disabled={processing}>
            {processing ? 'Processing...' : 'Pay & Continue'}
          </button>
          <button onClick={() => setPaymentRequired(null)}>
            Cancel
          </button>
        </div>
      ) : (
        <button onClick={() => requestResource('Analyze this contract')}>
          Request Analysis
        </button>
      )}
    </div>
  );
}
```

## Testing x402 Integration

### Unit Tests

```python
# test_x402_service.py

import pytest
from app.services.x402_service import X402Service

def test_create_payment_requirements():
    agent = MockAgent(
        agent_id="test-agent",
        price_per_query=Decimal("0.01"),
        payment_token_mint="USDC_MINT",
        payment_wallet="AGENT_WALLET"
    )
    
    requirements = X402Service.create_payment_requirements(
        agent=agent,
        resource_type="test"
    )
    
    assert requirements["maxAmountRequired"] == "0.01"
    assert requirements["asset"] == "USDC_MINT"
    assert requirements["payTo"] == "AGENT_WALLET"
    assert requirements["scheme"] == "exact"

@pytest.mark.asyncio
async def test_payment_verification():
    payment_header = create_test_payment_header()
    
    verification = await PayAIService.verify_payment(
        payment_header=payment_header,
        expected_amount=Decimal("0.01"),
        expected_token="USDC_MINT",
        expected_recipient="AGENT_WALLET"
    )
    
    assert verification.is_valid
    assert verification.amount >= Decimal("0.01")
```

### Integration Tests

```typescript
// test-x402-flow.ts

describe('x402 Payment Flow', () => {
  it('should complete full payment flow', async () => {
    // 1. Request resource without payment
    const response1 = await fetch('/api/agents/test/analyze', {
      method: 'POST',
      body: JSON.stringify({ message: 'test' })
    });
    
    expect(response1.status).toBe(402);
    const payment = await response1.json();
    expect(payment.paymentRequirements).toBeDefined();
    
    // 2. Make payment
    const signature = await makeTestPayment(payment.paymentRequirements);
    
    // 3. Retry with payment proof
    const paymentProof = createPaymentProof(signature);
    const response2 = await fetch('/api/agents/test/analyze', {
      method: 'POST',
      headers: { 'X-PAYMENT': paymentProof },
      body: JSON.stringify({ message: 'test' })
    });
    
    expect(response2.status).toBe(200);
    const result = await response2.json();
    expect(result.result).toBeDefined();
    expect(result.payment_receipt).toBeDefined();
  });
});
```

## Best Practices

### 1. Clear Error Messages

```python
class PaymentError(Exception):
    def __init__(self, code: str, message: str, details: dict = None):
        self.code = code
        self.message = message
        self.details = details or {}
    
    def to_response(self):
        return {
            "error": self.code,
            "message": self.message,
            "details": self.details,
            "help_url": f"https://docs.contractmind.com/errors/{self.code}"
        }

# Usage
raise PaymentError(
    code="INSUFFICIENT_PAYMENT",
    message="Payment amount is below required price",
    details={
        "required": "0.01 USDC",
        "received": "0.008 USDC",
        "shortage": "0.002 USDC"
    }
)
```

### 2. Idempotency

```python
# Prevent duplicate processing of same payment
@cache(ttl=3600)  # Cache for 1 hour
async def process_payment(signature: str):
    # Check if already processed
    existing = await db.query(
        "SELECT * FROM query_records WHERE payment_signature = $1",
        signature
    )
    
    if existing:
        # Already processed - return cached result
        return existing
    
    # Process new payment
    result = await execute_query(...)
    await record_payment(signature, result)
    
    return result
```

### 3. Monitoring and Analytics

```python
from prometheus_client import Counter, Histogram

# Metrics
payments_total = Counter('x402_payments_total', 'Total payments processed')
payments_failed = Counter('x402_payments_failed', 'Failed payments')
payment_amount = Histogram('x402_payment_amount', 'Payment amounts')
verification_time = Histogram('x402_verification_seconds', 'Verification time')

# Track metrics
payments_total.inc()
payment_amount.observe(float(amount))

with verification_time.time():
    result = await verify_payment(...)
```

## Security Considerations

1. **Signature Verification**: Always verify transaction signatures on-chain
2. **Amount Validation**: Ensure payment meets minimum requirements
3. **Token Validation**: Verify correct token mint is used
4. **Recipient Validation**: Confirm payment went to correct address
5. **Replay Protection**: Prevent same payment from being used twice
6. **Rate Limiting**: Limit requests per user/IP
7. **Timeout Handling**: Set reasonable timeouts for confirmations

## Resources

- [x402 Protocol Spec](https://github.com/payai/x402)
- [Solana Pay](https://docs.solanapay.com/)
- [SPL Token Program](https://spl.solana.com/token)
- [PayAI Documentation](https://payai.com/docs)

---

This completes the x402 payment integration for ContractMind on Solana! 🎉
