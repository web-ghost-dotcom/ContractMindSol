#!/bin/bash

# Deploy ContractMind to Solana Mainnet

echo "🚀 Deploying ContractMind to Solana Mainnet..."
echo "⚠️  WARNING: This will deploy to MAINNET. Costs real SOL!"
echo ""
read -p "Are you sure you want to continue? (yes/no): " CONFIRM

if [ "$CONFIRM" != "yes" ]; then
    echo "Deployment cancelled."
    exit 0
fi

# Check if Anchor is installed
if ! command -v anchor &> /dev/null
then
    echo "❌ Anchor CLI not found. Please install Anchor first."
    exit 1
fi

# Check if Solana CLI is installed
if ! command -v solana &> /dev/null
then
    echo "❌ Solana CLI not found. Please install Solana CLI first."
    exit 1
fi

# Set cluster to mainnet
echo "📡 Setting Solana cluster to mainnet-beta..."
solana config set --url https://api.mainnet-beta.solana.com

# Check wallet balance
echo "💰 Checking wallet balance..."
BALANCE=$(solana balance | awk '{print $1}')
echo "Current balance: $BALANCE SOL"

if (( $(echo "$BALANCE < 5" | bc -l) )); then
    echo "❌ Insufficient balance. You need at least 5 SOL for mainnet deployment."
    echo "Please fund your wallet: $(solana address)"
    exit 1
fi

# Build the program
echo "🔨 Building Anchor program..."
anchor build

# Get the program ID
PROGRAM_ID=$(solana address -k target/deploy/contract_mind-keypair.json)
echo "📝 Program ID: $PROGRAM_ID"

# Update configuration files
echo "📝 Updating configuration files..."
sed -i.bak "s/CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF/$PROGRAM_ID/g" Anchor.toml
sed -i.bak "s/CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF/$PROGRAM_ID/g" programs/contract-mind/src/lib.rs

# Rebuild with correct program ID
echo "🔨 Rebuilding with updated program ID..."
anchor build

# Final confirmation
echo ""
echo "⚠️  FINAL CONFIRMATION"
echo "Program ID: $PROGRAM_ID"
echo "Cluster: Mainnet-Beta"
echo "Estimated cost: ~2-3 SOL"
echo ""
read -p "Deploy now? (yes/no): " FINAL_CONFIRM

if [ "$FINAL_CONFIRM" != "yes" ]; then
    echo "Deployment cancelled."
    exit 0
fi

# Deploy
echo "🚀 Deploying to mainnet..."
anchor deploy --provider.cluster mainnet

# Verify deployment
echo "✅ Verifying deployment..."
solana program show $PROGRAM_ID --url mainnet-beta

echo ""
echo "✨ Mainnet deployment complete!"
echo ""
echo "📋 IMPORTANT - Save these details:"
echo "Program ID: $PROGRAM_ID"
echo "Network: Mainnet-Beta"
echo ""
echo "📋 Next steps:"
echo "1. Update production .env files with program ID"
echo "2. Initialize protocol: anchor run initialize-protocol-mainnet"
echo "3. Verify on Solana Explorer"
echo "4. Set up monitoring and alerts"
echo ""
echo "🔗 Solana Explorer:"
echo "https://explorer.solana.com/address/$PROGRAM_ID"
