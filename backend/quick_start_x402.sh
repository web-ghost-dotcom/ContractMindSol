#!/bin/bash

# x402 Quick Start Script
# This script helps you quickly test the x402 payment integration

set -e

echo "🚀 ContractMind x402 Payment Integration - Quick Start"
echo "======================================================"
echo ""

# Check if we're in the backend directory
if [ ! -f "requirements.txt" ]; then
    echo "❌ Error: Please run this script from the backend directory"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ] && [ ! -d "venv-pip" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
else
    echo "✅ Virtual environment found"
    if [ -d "venv" ]; then
        source venv/bin/activate
    else
        source venv-pip/bin/activate
    fi
fi

# Install dependencies
echo ""
echo "📦 Installing dependencies..."
pip install -q --upgrade pip
pip install -q -r requirements.txt

# Check if .env exists
if [ ! -f ".env" ]; then
    echo ""
    echo "⚙️  Creating .env file from example..."
    cp .env.example .env
    echo "✅ .env file created"
    echo "⚠️  Please edit .env and add your API keys:"
    echo "   - GEMINI_API_KEY (or ANTHROPIC_API_KEY / OPENAI_API_KEY)"
    echo "   - Database credentials (user, password, host, dbname)"
    echo ""
    read -p "Press Enter to continue after editing .env..."
else
    echo "✅ .env file exists"
fi

# Check Solana CLI
echo ""
echo "🔍 Checking Solana CLI..."
if command -v solana &> /dev/null; then
    SOLANA_VERSION=$(solana --version | head -n 1)
    echo "✅ Solana CLI installed: $SOLANA_VERSION"
    
    # Check network configuration
    SOLANA_URL=$(solana config get | grep "RPC URL" | awk '{print $3}')
    echo "📡 Current RPC: $SOLANA_URL"
    
    if [[ "$SOLANA_URL" != *"devnet"* ]]; then
        echo "⚠️  Switching to devnet..."
        solana config set --url https://api.devnet.solana.com
    fi
else
    echo "⚠️  Solana CLI not found"
    echo "📥 To install Solana CLI:"
    echo "   sh -c \"\$(curl -sSfL https://release.solana.com/stable/install)\""
    echo ""
    read -p "Continue without Solana CLI? [y/N] " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Test database connection
echo ""
echo "🗄️  Testing database connection..."
python3 -c "
from app.config import settings
print(f'Database: {settings.host}:{settings.port}/{settings.dbname}')
print('✅ Configuration loaded successfully')
" || {
    echo "❌ Failed to load configuration"
    echo "Please check your .env file"
    exit 1
}

# Display configuration summary
echo ""
echo "⚙️  Configuration Summary:"
echo "=========================="
python3 -c "
from app.config import settings
print(f'Environment: {settings.ENVIRONMENT}')
print(f'Debug Mode: {settings.DEBUG}')
print(f'Solana Network: {settings.SOLANA_NETWORK}')
print(f'Solana RPC: {settings.SOLANA_RPC_URL}')
print(f'Program ID: {settings.SOLANA_PROGRAM_ID}')
print(f'x402 Enabled: {settings.X402_ENABLED}')
print(f'Facilitator: {settings.X402_FACILITATOR_URL}')
print(f'LLM Provider: {settings.DEFAULT_LLM_PROVIDER}')
"

echo ""
echo "🎯 Next Steps:"
echo "=============="
echo ""
echo "1. Start the backend server:"
echo "   uvicorn app.main:app --reload --port 8000"
echo ""
echo "2. Test the health endpoint:"
echo "   curl http://localhost:8000/health"
echo ""
echo "3. Test a protected endpoint (should return 402):"
echo "   curl -X POST http://localhost:8000/api/v1/agents/1/query \\"
echo "     -H 'Content-Type: application/json' \\"
echo "     -d '{\"query\":\"What is Solana?\",\"query_type\":\"general\"}'"
echo ""
echo "4. Get agent pricing info (free endpoint):"
echo "   curl http://localhost:8000/api/v1/agents/1/pricing"
echo ""
echo "5. Read the testing guide:"
echo "   cat X402_TESTING_GUIDE.md"
echo ""
echo "6. Check implementation status:"
echo "   cat X402_IMPLEMENTATION_SUMMARY.md"
echo ""

# Offer to start the server
read -p "🚀 Start the server now? [Y/n] " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Nn]$ ]]; then
    echo ""
    echo "🌟 Starting ContractMind Backend..."
    echo "   Access API docs at: http://localhost:8000/docs"
    echo "   Press Ctrl+C to stop"
    echo ""
    uvicorn app.main:app --reload --port 8000
fi
