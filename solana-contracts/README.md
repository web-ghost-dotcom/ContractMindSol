# ContractMind Solana Contracts

Solana smart contracts (programs) for ContractMind's pay-per-use AI agent marketplace with x402 payment protocol integration.

## Overview

This Anchor-based Solana program implements:

- **Agent Registry**: On-chain registration and management of AI agents
- **Pay-Per-Use Model**: x402 HTTP payment protocol for micro-transactions
- **Revenue Distribution**: Automatic splitting of payments between agents, platform, and LLM providers
- **Query Tracking**: On-chain records of all AI queries and payments

## Architecture

### Programs

1. **contract-mind**: Main program handling agent registration, query recording, and revenue distribution

### Key Accounts

- **ProtocolConfig**: Global protocol settings and revenue split configuration
- **Agent**: Individual AI agent registration with pricing and stats
- **QueryRecord**: Record of each query/payment transaction

### Revenue Split

Default configuration:
- **70%** to AI Agent operators
- **20%** to Platform
- **10%** to LLM Providers (Gemini/Claude/OpenAI)

## Prerequisites

- Rust 1.70+
- Solana CLI 1.16+
- Anchor 0.29+
- Node.js 18+
- Yarn or npm

## Installation

```bash
# Install Anchor
cargo install --git https://github.com/coral-xyz/anchor --tag v0.29.0 anchor-cli

# Install dependencies
yarn install

# Build the program
anchor build
```

## Configuration

Create a `.env` file:

```env
# Wallet
ANCHOR_WALLET=~/.config/solana/id.json

# Platform configuration
PLATFORM_WALLET=YourPlatformWalletAddress

# Revenue split (must sum to 100)
AGENT_REVENUE_SHARE=70
PLATFORM_REVENUE_SHARE=20
LLM_PROVIDER_REVENUE_SHARE=10
```

## Development

### Build

```bash
anchor build
```

### Test

```bash
# Run all tests
anchor test

# Run specific test file
anchor test -- --grep "Agent Registration"
```

### Deploy to Devnet

```bash
# Set cluster to devnet
solana config set --url https://api.devnet.solana.com

# Request airdrop if needed
solana airdrop 2

# Deploy
./scripts/deploy-devnet.sh
```

### Initialize Protocol

After deployment, initialize the protocol:

```bash
ts-node scripts/initialize-protocol.ts
```

## Usage Examples

### Register an Agent

```typescript
import * as anchor from "@coral-xyz/anchor";
import { Program } from "@coral-xyz/anchor";
import { ContractMind } from "./target/types/contract_mind";

const program = anchor.workspace.ContractMind as Program<ContractMind>;

// Derive agent PDA
const [agentPDA] = PublicKey.findProgramAddressSync(
  [
    Buffer.from("agent"),
    new anchor.BN(0).toArrayLike(Buffer, "le", 8) // First agent (ID 0)
  ],
  program.programId
);

// Register agent
await program.methods
  .registerAgent(
    "GPT-4 Analysis Agent",
    "Advanced AI for smart contract analysis",
    usdcMint,                    // Payment token (USDC)
    new anchor.BN(10000),        // 0.01 USDC (6 decimals)
    llmProviderWallet            // OpenAI wallet
  )
  .accounts({
    agent: agentPDA,
    protocolConfig: protocolConfigPDA,
    owner: ownerWallet.publicKey,
    systemProgram: SystemProgram.programId,
  })
  .signers([ownerWallet])
  .rpc();
```

### Record a Query (After Payment)

```typescript
// After user pays via x402 and you verify the payment on-chain
const paymentSignature = "5xK7j8Zn..."; // Actual Solana tx signature

const [queryRecordPDA] = PublicKey.findProgramAddressSync(
  [
    Buffer.from("query_record"),
    agentPDA.toBuffer(),
    Buffer.from(paymentSignature)
  ],
  program.programId
);

await program.methods
  .recordQuery(
    paymentSignature,
    new anchor.BN(10000),  // Amount paid (matches agent price)
    "contract_analysis"     // Query type
  )
  .accounts({
    agent: agentPDA,
    queryRecord: queryRecordPDA,
    protocolConfig: protocolConfigPDA,
    user: userWallet.publicKey,
    systemProgram: SystemProgram.programId,
  })
  .signers([userWallet])
  .rpc();
```

### Distribute Revenue

```typescript
// Agent owner distributes accumulated revenue
await program.methods
  .distributeRevenue(
    new anchor.BN(100000)  // 0.1 USDC to distribute
  )
  .accounts({
    agent: agentPDA,
    protocolConfig: protocolConfigPDA,
    agentTokenAccount: agentUsdcAccount,
    platformTokenAccount: platformUsdcAccount,
    llmProviderTokenAccount: llmProviderUsdcAccount,
    authority: agentOwner.publicKey,
    tokenProgram: TOKEN_PROGRAM_ID,
  })
  .signers([agentOwner])
  .rpc();
```

## Testing

The test suite covers:

✅ Protocol initialization  
✅ Agent registration and validation  
✅ Agent updates and deactivation  
✅ Query recording with payment verification  
✅ Revenue distribution calculations  
✅ Authorization and access control  
✅ Error cases and edge conditions  

Run tests:

```bash
anchor test
```

## Deployment

### Devnet

```bash
./scripts/deploy-devnet.sh
ts-node scripts/initialize-protocol.ts
```

### Mainnet

```bash
# ⚠️ CAUTION: Deploys to mainnet with real SOL
./scripts/deploy-mainnet.sh
ANCHOR_PROVIDER_URL=https://api.mainnet-beta.solana.com ts-node scripts/initialize-protocol.ts
```

## Program Addresses

### Devnet
```
Program ID: [Will be generated on deployment]
Protocol Config: [Derived PDA]
```

### Mainnet
```
Program ID: [To be deployed]
Protocol Config: [Derived PDA]
```

## Integration with Backend

The backend verifies payments and calls `recordQuery` after successful x402 payment:

```python
# After x402 payment verification
async def record_query_on_chain(
    agent_id: str,
    payment_signature: str,
    amount: int,
    query_type: str,
):
    # Call Solana program via solana-py or similar
    # This creates permanent on-chain record
    pass
```

## Security Considerations

1. **Payment Verification**: Always verify SPL token transfers on-chain before recording queries
2. **Authorization**: Only agent owners can update their agents
3. **Revenue Split**: Enforced on-chain - must sum to 100%
4. **Price Validation**: Minimum price enforced to prevent free queries
5. **Reentrancy**: Protected via Anchor's account constraints

## Gas Costs

Approximate costs on Solana:

- Register Agent: ~0.002 SOL
- Record Query: ~0.001 SOL  
- Distribute Revenue: ~0.001 SOL (+ SPL transfer fees)
- Update Agent: ~0.0005 SOL

Total typical interaction: < $0.01 USD

## Troubleshooting

### "Account already in use"
Protocol already initialized. Check existing PDA address.

### "Insufficient payment"
Payment amount is less than agent's `price_per_query`.

### "Unauthorized"
Attempting to modify agent without being the owner.

### Low SOL balance
Request devnet airdrop: `solana airdrop 2`

## Contributing

1. Fork the repository
2. Create feature branch
3. Add tests for new features
4. Ensure `anchor test` passes
5. Submit pull request

## License

MIT License - See LICENSE file for details

## Resources

- [Anchor Documentation](https://www.anchor-lang.com/)
- [Solana Cookbook](https://solanacookbook.com/)
- [x402 Payment Protocol](https://github.com/payai/x402)
- [SPL Token Program](https://spl.solana.com/token)
