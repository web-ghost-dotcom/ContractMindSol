#!/bin/bash

# Deploy ContractMind to Solana Devnet

echo "🚀 Deploying ContractMind to Solana Devnet..."

# Check if Anchor is installed
if ! command -v anchor &> /dev/null
then
    echo "❌ Anchor CLI not found. Please install Anchor first."
    echo "Visit: https://www.anchor-lang.com/docs/installation"
    exit 1
fi

# Check if Solana CLI is installed
if ! command -v solana &> /dev/null
then
    echo "❌ Solana CLI not found. Please install Solana CLI first."
    echo "Visit: https://docs.solana.com/cli/install-solana-cli-tools"
    exit 1
fi

# Set cluster to devnet
echo "📡 Setting Solana cluster to devnet..."
solana config set --url https://api.devnet.solana.com

# Check wallet balance
echo "💰 Checking wallet balance..."
BALANCE=$(solana balance | awk '{print $1}')
echo "Current balance: $BALANCE SOL"

if (( $(echo "$BALANCE < 2" | bc -l) )); then
    echo "⚠️  Low balance detected. Requesting airdrop..."
    solana airdrop 2
    sleep 5
fi

# Build the program
echo "🔨 Building Anchor program..."
anchor build

# Get the program ID
PROGRAM_ID=$(solana address -k target/deploy/contract_mind-keypair.json)
echo "📝 Program ID: $PROGRAM_ID"

# Update Anchor.toml with correct program ID
echo "📝 Updating Anchor.toml with program ID..."
sed -i.bak "s/CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF/$PROGRAM_ID/g" Anchor.toml

# Update lib.rs with correct program ID
echo "📝 Updating lib.rs with program ID..."
sed -i.bak "s/CM1NDm7ndk8ZYbEPxtZ8x4o2paymNjTP6RqYoUzwGmLF/$PROGRAM_ID/g" programs/contract-mind/src/lib.rs

# Rebuild with correct program ID
echo "🔨 Rebuilding with updated program ID..."
anchor build

# Deploy
echo "🚀 Deploying to devnet..."
anchor deploy

# Verify deployment
echo "✅ Verifying deployment..."
solana program show $PROGRAM_ID

echo ""
echo "✨ Deployment complete!"
echo ""
echo "📋 Next steps:"
echo "1. Save your program ID: $PROGRAM_ID"
echo "2. Update your frontend .env with: NEXT_PUBLIC_PROGRAM_ID=$PROGRAM_ID"
echo "3. Update your backend .env with: SOLANA_PROGRAM_ID=$PROGRAM_ID"
echo "4. Initialize the protocol with: anchor run initialize-protocol"
echo ""
echo "🔗 View on Solana Explorer:"
echo "https://explorer.solana.com/address/$PROGRAM_ID?cluster=devnet"
