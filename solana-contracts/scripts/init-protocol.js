#!/usr/bin/env node

/**
 * Simple initialization script for ContractMind Protocol
 * Uses the deployed program on devnet
 */

const anchor = require("@coral-xyz/anchor");
const { Connection, PublicKey, Keypair } = require("@solana/web3.js");
const fs = require("fs");
const path = require("path");

async function initialize() {
    console.log("🚀 Initializing ContractMind Protocol on Devnet\n");

    // Configuration
    const RPC_URL = "https://api.devnet.solana.com";
    const PROGRAM_ID = new PublicKey("CcfwM8PVtK4QSVsDY5ag1ovhZfvR2gozowLBXvxPzupR");

    // Load wallet
    const walletPath = path.join(process.env.HOME, ".config/solana/id.json");
    const walletKeypair = Keypair.fromSecretKey(
        new Uint8Array(JSON.parse(fs.readFileSync(walletPath, "utf-8")))
    );

    console.log("📋 Configuration:");
    console.log("  RPC:", RPC_URL);
    console.log("  Program ID:", PROGRAM_ID.toString());
    console.log("  Wallet:", walletKeypair.publicKey.toString());
    console.log("");

    // Set up connection and provider
    const connection = new Connection(RPC_URL, "confirmed");
    const wallet = new anchor.Wallet(walletKeypair);
    const provider = new anchor.AnchorProvider(connection, wallet, {
        commitment: "confirmed",
    });

    // Load IDL
    const idlPath = path.join(__dirname, "../target/idl/contract_mind.json");
    const idl = JSON.parse(fs.readFileSync(idlPath, "utf-8"));

    // Create program instance
    const program = new anchor.Program(idl, PROGRAM_ID, provider);

    // Derive protocol config PDA
    const [protocolConfigPDA, bump] = PublicKey.findProgramAddressSync(
        [Buffer.from("protocol_config")],
        PROGRAM_ID
    );

    console.log("📝 Protocol Config PDA:", protocolConfigPDA.toString());
    console.log("   Bump:", bump);
    console.log("");

    // Check if already initialized
    try {
        const accountInfo = await connection.getAccountInfo(protocolConfigPDA);
        if (accountInfo) {
            console.log("⚠️  Protocol already initialized!");
            console.log("   Account exists with", accountInfo.data.length, "bytes");

            try {
                const configData = await program.account.protocolConfig.fetch(protocolConfigPDA);
                console.log("\n📊 Current Configuration:");
                console.log("   Authority:", configData.authority.toString());
                console.log("   Platform Wallet:", configData.platformWallet.toString());
                console.log("   Agent Share:", configData.agentRevenueShare + "%");
                console.log("   Platform Share:", configData.platformRevenueShare + "%");
                console.log("   LLM Share:", configData.llmProviderRevenueShare + "%");
                console.log("   Total Agents:", configData.totalAgents.toString());
                console.log("   Total Queries:", configData.totalQueries.toString());
            } catch (e) {
                console.log("   (Could not decode account data)");
            }
            return;
        }
    } catch (e) {
        // Account doesn't exist, continue with initialization
    }

    // Revenue split configuration
    const platformWallet = walletKeypair.publicKey; // Use deployer wallet as platform wallet
    const agentShare = 70;
    const platformShare = 20;
    const llmShare = 10;

    console.log("💰 Revenue Split Configuration:");
    console.log("   Platform Wallet:", platformWallet.toString());
    console.log("   Agent Revenue:", agentShare + "%");
    console.log("   Platform Revenue:", platformShare + "%");
    console.log("   LLM Provider Revenue:", llmShare + "%");
    console.log("");

    try {
        console.log("⏳ Sending initialization transaction...");

        const tx = await program.methods
            .initializeProtocol(
                platformWallet,
                agentShare,
                platformShare,
                llmShare
            )
            .accounts({
                authority: walletKeypair.publicKey,
            })
            .rpc();

        console.log("✅ Protocol initialized successfully!");
        console.log("");
        console.log("📋 Transaction Details:");
        console.log("   Signature:", tx);
        console.log("   Explorer:", `https://explorer.solana.com/tx/${tx}?cluster=devnet`);
        console.log("");
        console.log("📍 Protocol Config Address:");
        console.log("   ", protocolConfigPDA.toString());
        console.log("");
        console.log("💾 Add this to your .env files:");
        console.log("   PROTOCOL_CONFIG_ADDRESS=" + protocolConfigPDA.toString());

    } catch (error) {
        console.error("❌ Initialization failed:");

        if (error.logs) {
            console.error("\n📜 Program Logs:");
            error.logs.forEach(log => console.error("   ", log));
        }

        console.error("\n🔍 Error Details:");
        console.error(error);

        process.exit(1);
    }
}

// Run the script
initialize()
    .then(() => {
        console.log("\n🎉 Done!");
        process.exit(0);
    })
    .catch((error) => {
        console.error("\n💥 Fatal Error:");
        console.error(error);
        process.exit(1);
    });
