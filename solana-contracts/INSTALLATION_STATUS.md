# ContractMind Solana - Installation Instructions

## Current Status

You're in the process of setting up the Solana development environment. Here's what's happening:

### ✅ Completed
- [x] Rust installed (cargo available)
- [x] Solana CLI installed (v1.18.20)
- [x] Node.js and npm working
- [x] Project dependencies installed (205 packages)

### ⏳ In Progress
- [ ] Anchor CLI installation (currently building from source - takes 5-10 minutes)

## Quick Install Steps

### Option 1: Wait for Current Installation (Recommended)

The Anchor CLI is currently being compiled from source. This is running in the background and will take about 5-10 minutes.

**To check progress:**
```bash
# Check if installation completed
which avm

# Once AVM is installed, install Anchor 0.29.0
avm install 0.29.0
avm use 0.29.0
```

### Option 2: Install Pre-built Binary (Faster)

If you want to skip the compile time, you can install a pre-built binary:

```bash
# Cancel the current installation (Ctrl+C if visible)

# Install via AVM pre-built
cargo install --git https://github.com/coral-xyz/anchor avm --locked --force
avm install latest
avm use latest
```

### Option 3: Use Docker (Alternative)

If installations are problematic, use Docker:

```bash
# Pull Anchor Docker image
docker pull projectserum/build:latest

# Run tests in Docker
docker run -it -v $(pwd):/workspace projectserum/build:latest bash
cd /workspace/solana-contracts
anchor test
```

## What to Do Next

### Once Anchor is Installed

1. **Verify Installation**
   ```bash
   anchor --version
   # Should show: anchor-cli 0.29.0 or similar
   ```

2. **Generate Solana Wallet**
   ```bash
   solana-keygen new --outfile ~/.config/solana/id.json
   ```

3. **Configure for Devnet**
   ```bash
   solana config set --url https://api.devnet.solana.com
   ```

4. **Get Devnet SOL**
   ```bash
   solana airdrop 2
   ```

5. **Build and Test**
   ```bash
   cd /Users/mac/Desktop/CODE/ContractMindInfraSol/solana-contracts
   anchor build
   anchor test
   ```

## Troubleshooting

### If Anchor Installation Fails

**Error: "failed to compile"**
```bash
# Try installing specific version
cargo install --git https://github.com/coral-xyz/anchor anchor-cli --tag v0.29.0 --locked
```

**Error: "linker errors"**
```bash
# Update Rust
rustup update stable

# Install build dependencies (macOS)
xcode-select --install
```

### If Tests Fail

**Error: "validator not running"**
```bash
# Ensure you have enough disk space (need ~10GB)
df -h

# Clean and rebuild
anchor clean
anchor build
anchor test
```

**Error: "insufficient funds"**
```bash
# Request more devnet SOL
solana airdrop 2

# Check balance
solana balance
```

## Current Installation Progress

You can check the installation progress by running:

```bash
# Check if AVM installed
ls ~/.cargo/bin/ | grep avm

# Check cargo build status
ps aux | grep cargo
```

## Estimated Time

- **Anchor CLI compilation**: 5-10 minutes (currently in progress)
- **Wallet setup**: 2 minutes
- **First build**: 3-5 minutes
- **Running tests**: 1-2 minutes

**Total**: ~15-20 minutes from now

## Alternative: Test Contract Logic Without Anchor

While waiting, you can review the contract logic:

```bash
cd /Users/mac/Desktop/CODE/ContractMindInfraSol/solana-contracts/programs/contract-mind/src

# Review main program
cat lib.rs

# Review instructions
cat instructions/register_agent.rs
cat instructions/record_query.rs
cat instructions/distribute_revenue.rs
```

## When Everything is Ready

You'll be able to run:

```bash
cd /Users/mac/Desktop/CODE/ContractMindInfraSol/solana-contracts
anchor test
```

And see output like:

```
  contract-mind
    Protocol Initialization
      ✔ Initializes the protocol with correct revenue split (150ms)
    Agent Registration
      ✔ Registers a new agent successfully (200ms)
    Query Recording
      ✔ Records a query with valid payment (180ms)
    Revenue Distribution
      ✔ Distributes revenue correctly (220ms)

  15 passing (2s)
```

## Need Help?

- **Check installation status**: Run commands in "Current Installation Progress" section
- **Skip compilation**: Use Option 2 (pre-built binary)
- **Use Docker**: Use Option 3 (containerized environment)

## Next Steps After Installation

1. Complete the installation (wait or use alternative method)
2. Set up Solana wallet and devnet
3. Build contracts: `anchor build`
4. Run tests: `anchor test`
5. Deploy to devnet: `./scripts/deploy-devnet.sh`
6. Proceed with backend integration

---

**Current Status**: ⏳ Waiting for Anchor CLI installation to complete (~5-10 minutes)

**What You Can Do Now**: 
- ☕ Take a coffee break
- 📖 Read the documentation in `SOLANA_QUICKSTART.md`
- 🔍 Review the contract code in `programs/contract-mind/src/`
- ⏭️ Skip to backend integration planning

The installation will complete automatically in the background!
