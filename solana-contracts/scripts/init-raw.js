#!/usr/bin/env node

/**
 * Initialize ContractMind Protocol using raw Solana transactions
 * This bypasses Anchor TypeScript SDK issues
 */

const {
    Connection,
    PublicKey,
    Keypair,
    Transaction,
    TransactionInstruction,
    SystemProgram,
    sendAndConfirmTransaction,
} = require("@solana/web3.js");
const fs = require("fs");
const path = require("path");
const borsh = require("@coral-xyz/borsh");

// Instruction discriminator for initialize_protocol
// From IDL: [188, 233, 252, 106, 134, 146, 202, 91]
const INITIALIZE_DISCRIMINATOR = Buffer.from([
    188, 233, 252, 106, 134, 146, 202, 91
]);

async function initialize() {
    console.log("🚀 Initializing ContractMind Protocol\n");

    const RPC_URL = "https://api.devnet.solana.com";
    const PROGRAM_ID = new PublicKey("CcfwM8PVtK4QSVsDY5ag1ovhZfvR2gozowLBXvxPzupR");

    // Load wallet
    const walletPath = path.join(process.env.HOME, ".config/solana/id.json");
    const wallet = Keypair.fromSecretKey(
        new Uint8Array(JSON.parse(fs.readFileSync(walletPath, "utf-8")))
    );

    console.log("📋 Configuration:");
    console.log("  Program ID:", PROGRAM_ID.toString());
    console.log("  Wallet:", wallet.publicKey.toString());
    console.log("");

    // Connect
    const connection = new Connection(RPC_URL, "confirmed");

    // Derive protocol config PDA
    const [protocolConfigPDA, bump] = PublicKey.findProgramAddressSync(
        [Buffer.from("protocol_config")],
        PROGRAM_ID
    );

    console.log("📝 Protocol Config PDA:", protocolConfigPDA.toString());
    console.log("");

    // Check if already initialized
    try {
        const accountInfo = await connection.getAccountInfo(protocolConfigPDA);
        if (accountInfo && accountInfo.data.length > 0) {
            console.log("⚠️  Protocol already initialized!");
            console.log("   Account exists with", accountInfo.data.length, "bytes of data");
            console.log("");
            console.log("✅ Your protocol is ready to use!");
            console.log("   Protocol Config:", protocolConfigPDA.toString());
            return;
        }
    } catch (e) {
        // Continue
    }

    // Revenue configuration
    const platformWallet = wallet.publicKey;
    const agentShare = 70;
    const platformShare = 20;
    const llmShare = 10;

    console.log("💰 Revenue Split:");
    console.log("   Platform Wallet:", platformWallet.toString());
    console.log("   Agent:", agentShare + "%");
    console.log("   Platform:", platformShare + "%");
    console.log("   LLM Providers:", llmShare + "%");
    console.log("");

    // Build instruction data
    // Format: [discriminator(8)] [platform_wallet(32)] [agent_share(1)] [platform_share(1)] [llm_share(1)]
    const instructionData = Buffer.concat([
        INITIALIZE_DISCRIMINATOR,
        platformWallet.toBuffer(),
        Buffer.from([agentShare]),
        Buffer.from([platformShare]),
        Buffer.from([llmShare]),
    ]);

    // Build accounts for the instruction
    const keys = [
        { pubkey: protocolConfigPDA, isSigner: false, isWritable: true },
        { pubkey: wallet.publicKey, isSigner: true, isWritable: true },
        { pubkey: SystemProgram.programId, isSigner: false, isWritable: false },
    ];

    const instruction = new TransactionInstruction({
        keys,
        programId: PROGRAM_ID,
        data: instructionData,
    });

    // Create and send transaction
    const transaction = new Transaction().add(instruction);

    try {
        console.log("⏳ Sending transaction...");

        const signature = await sendAndConfirmTransaction(
            connection,
            transaction,
            [wallet],
            { commitment: "confirmed" }
        );

        console.log("✅ Protocol initialized successfully!\n");
        console.log("📋 Details:");
        console.log("   Transaction:", signature);
        console.log("   Explorer: https://explorer.solana.com/tx/" + signature + "?cluster=devnet");
        console.log("");
        console.log("📍 Protocol Config:");
        console.log("   ", protocolConfigPDA.toString());
        console.log("");
        console.log("💾 Save this for your backend:");
        console.log("   PROTOCOL_CONFIG_ADDRESS=" + protocolConfigPDA.toString());

    } catch (error) {
        console.error("❌ Transaction failed:");
        console.error(error);

        if (error.logs) {
            console.error("\n📜 Program Logs:");
            error.logs.forEach(log => console.error("   ", log));
        }

        process.exit(1);
    }
}

initialize()
    .then(() => {
        console.log("\n🎉 Done!");
        process.exit(0);
    })
    .catch(error => {
        console.error("\n💥 Error:");
        console.error(error);
        process.exit(1);
    });
