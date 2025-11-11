import * as anchor from "@coral-xyz/anchor";
import { Program } from "@coral-xyz/anchor";
import { ContractMind } from "../target/types/contract_mind";
import { PublicKey, Keypair } from "@solana/web3.js";

/**
 * Script to initialize the ContractMind protocol on-chain
 * Run with: ts-node scripts/initialize-protocol.ts
 */

async function main() {
    // Configure the client
    const provider = anchor.AnchorProvider.env();
    anchor.setProvider(provider);

    const program = anchor.workspace.ContractMind as Program<ContractMind>;

    console.log("🚀 Initializing ContractMind Protocol...\n");
    console.log("Program ID:", program.programId.toString());
    console.log("Wallet:", provider.wallet.publicKey.toString());
    console.log("Cluster:", provider.connection.rpcEndpoint);
    console.log("");

    // Derive protocol config PDA
    const [protocolConfigPDA] = PublicKey.findProgramAddressSync(
        [Buffer.from("protocol_config")],
        program.programId
    );

    console.log("Protocol Config PDA:", protocolConfigPDA.toString());
    console.log("");

    // Configuration
    const platformWallet = new PublicKey(
        process.env.PLATFORM_WALLET || provider.wallet.publicKey.toString()
    );

    const agentShare = 70;      // 70% to agents
    const platformShare = 20;   // 20% to platform
    const llmShare = 10;        // 10% to LLM providers

    console.log("Configuration:");
    console.log("- Platform Wallet:", platformWallet.toString());
    console.log("- Agent Share:", agentShare + "%");
    console.log("- Platform Share:", platformShare + "%");
    console.log("- LLM Provider Share:", llmShare + "%");
    console.log("");

    try {
        // Initialize the protocol
        const tx = await program.methods
            .initializeProtocol(
                platformWallet,
                agentShare,
                platformShare,
                llmShare
            )
            .accounts({
                protocolConfig: protocolConfigPDA,
                authority: provider.wallet.publicKey,
                systemProgram: anchor.web3.SystemProgram.programId,
            })
            .rpc();

        console.log("✅ Protocol initialized successfully!");
        console.log("Transaction signature:", tx);
        console.log("");
        console.log("🔗 View transaction:");

        const cluster = provider.connection.rpcEndpoint.includes("devnet") ? "devnet" :
            provider.connection.rpcEndpoint.includes("testnet") ? "testnet" : "mainnet";

        console.log(`https://explorer.solana.com/tx/${tx}?cluster=${cluster}`);
        console.log("");
        console.log("📋 Save this Protocol Config address for your .env:");
        console.log(`PROTOCOL_CONFIG_ADDRESS=${protocolConfigPDA.toString()}`);

    } catch (error) {
        console.error("❌ Error initializing protocol:", error);

        if (error.toString().includes("already in use")) {
            console.log("");
            console.log("ℹ️  Protocol appears to be already initialized.");
            console.log("Protocol Config address:", protocolConfigPDA.toString());
        }
    }
}

main()
    .then(() => process.exit(0))
    .catch((error) => {
        console.error(error);
        process.exit(1);
    });
