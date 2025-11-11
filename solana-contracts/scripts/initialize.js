const anchor = require("@coral-xyz/anchor");
const { PublicKey, SystemProgram } = require("@solana/web3.js");

async function main() {
    // Set up provider
    const provider = anchor.AnchorProvider.env();
    anchor.setProvider(provider);

    // Load program
    const programId = new PublicKey("CcfwM8PVtK4QSVsDY5ag1ovhZfvR2gozowLBXvxPzupR");
    const idl = require("../target/idl/contract_mind.json");
    const program = new anchor.Program(idl, programId, provider);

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

    // Configuration - use your wallet as platform wallet
    const platformWallet = provider.wallet.publicKey;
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
        // Check if already initialized
        try {
            const config = await program.account.protocolConfig.fetch(protocolConfigPDA);
            console.log("⚠️  Protocol already initialized!");
            console.log("Current configuration:", config);
            return;
        } catch (e) {
            // Not initialized yet, continue
        }

        // Initialize the protocol
        const tx = await program.methods
            .initializeProtocol(
                platformWallet,
                agentShare,
                platformShare,
                llmShare
            )
            .accounts({
                authority: provider.wallet.publicKey,
                systemProgram: SystemProgram.programId,
            })
            .rpc();

        console.log("✅ Protocol initialized successfully!");
        console.log("Transaction signature:", tx);
        console.log("");
        console.log("🔗 View transaction:");
        console.log(`https://explorer.solana.com/tx/${tx}?cluster=devnet`);
        console.log("");
        console.log("📋 Protocol Config PDA:");
        console.log(protocolConfigPDA.toString());

    } catch (error) {
        console.error("❌ Error initializing protocol:");
        console.error(error);
        process.exit(1);
    }
}

main()
    .then(() => process.exit(0))
    .catch((error) => {
        console.error(error);
        process.exit(1);
    });
