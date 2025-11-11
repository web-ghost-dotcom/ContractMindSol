import * as anchor from "@coral-xyz/anchor";
import { Program } from "@coral-xyz/anchor";
import { ContractMind } from "../target/types/contract_mind";
import { PublicKey, Keypair, SystemProgram, LAMPORTS_PER_SOL } from "@solana/web3.js";
import { TOKEN_PROGRAM_ID, createMint, createAccount, mintTo, getAccount } from "@solana/spl-token";
import { expect } from "chai";

describe("contract-mind", () => {
    const provider = anchor.AnchorProvider.env();
    anchor.setProvider(provider);

    const program = anchor.workspace.ContractMind as Program<ContractMind>;

    // Test keypairs
    let platformWallet: Keypair;
    let agentOwner: Keypair;
    let llmProviderWallet: Keypair;
    let user: Keypair;

    // Token related
    let tokenMint: PublicKey;
    let agentTokenAccount: PublicKey;
    let platformTokenAccount: PublicKey;
    let llmProviderTokenAccount: PublicKey;
    let userTokenAccount: PublicKey;

    // PDAs
    let protocolConfigPDA: PublicKey;
    let agentPDA: PublicKey;

    before(async () => {
        // Initialize keypairs
        platformWallet = Keypair.generate();
        agentOwner = Keypair.generate();
        llmProviderWallet = Keypair.generate();
        user = Keypair.generate();

        // Airdrop SOL for testing
        await provider.connection.requestAirdrop(
            platformWallet.publicKey,
            2 * LAMPORTS_PER_SOL
        );
        await provider.connection.requestAirdrop(
            agentOwner.publicKey,
            2 * LAMPORTS_PER_SOL
        );
        await provider.connection.requestAirdrop(
            llmProviderWallet.publicKey,
            2 * LAMPORTS_PER_SOL
        );
        await provider.connection.requestAirdrop(
            user.publicKey,
            2 * LAMPORTS_PER_SOL
        );

        // Wait for airdrops to complete
        await new Promise(resolve => setTimeout(resolve, 1000));

        // Create test token mint (simulating USDC)
        tokenMint = await createMint(
            provider.connection,
            agentOwner,
            agentOwner.publicKey,
            null,
            6 // USDC decimals
        );

        // Create token accounts
        agentTokenAccount = await createAccount(
            provider.connection,
            agentOwner,
            tokenMint,
            agentOwner.publicKey
        );

        platformTokenAccount = await createAccount(
            provider.connection,
            platformWallet,
            tokenMint,
            platformWallet.publicKey
        );

        llmProviderTokenAccount = await createAccount(
            provider.connection,
            llmProviderWallet,
            tokenMint,
            llmProviderWallet.publicKey
        );

        userTokenAccount = await createAccount(
            provider.connection,
            user,
            tokenMint,
            user.publicKey
        );

        // Mint tokens to user for testing payments
        await mintTo(
            provider.connection,
            user,
            tokenMint,
            userTokenAccount,
            agentOwner,
            1000000000 // 1000 USDC
        );

        // Derive PDAs
        [protocolConfigPDA] = PublicKey.findProgramAddressSync(
            [Buffer.from("protocol_config")],
            program.programId
        );
    });

    describe("Protocol Initialization", () => {
        it("Initializes the protocol with correct revenue split", async () => {
            const tx = await program.methods
                .initializeProtocol(
                    platformWallet.publicKey,
                    70, // agent share
                    20, // platform share
                    10  // LLM provider share
                )
                .accounts({
                    protocolConfig: protocolConfigPDA,
                    authority: provider.wallet.publicKey,
                    systemProgram: SystemProgram.programId,
                })
                .rpc();

            console.log("Protocol initialized:", tx);

            // Verify protocol config
            const config = await program.account.protocolConfig.fetch(protocolConfigPDA);
            expect(config.agentRevenueShare).to.equal(70);
            expect(config.platformRevenueShare).to.equal(20);
            expect(config.llmProviderRevenueShare).to.equal(10);
            expect(config.totalAgents.toNumber()).to.equal(0);
            expect(config.totalQueries.toNumber()).to.equal(0);
        });

        it("Fails to initialize with invalid revenue split", async () => {
            const [invalidPDA] = PublicKey.findProgramAddressSync(
                [Buffer.from("invalid")],
                program.programId
            );

            try {
                await program.methods
                    .initializeProtocol(
                        platformWallet.publicKey,
                        60, // doesn't sum to 100
                        20,
                        10
                    )
                    .accounts({
                        protocolConfig: invalidPDA,
                        authority: provider.wallet.publicKey,
                        systemProgram: SystemProgram.programId,
                    })
                    .rpc();

                expect.fail("Should have thrown error");
            } catch (error: any) {
                // Check for custom error or constraint violation
                expect(
                    error.toString().includes("InvalidRevenueShare") ||
                    error.toString().includes("constraint") ||
                    error.error?.errorCode?.code === "InvalidRevenueShare"
                ).to.be.true;
            }
        });
    });

    describe("Agent Registration", () => {
        it("Registers a new agent successfully", async () => {
            const config = await program.account.protocolConfig.fetch(protocolConfigPDA);

            [agentPDA] = PublicKey.findProgramAddressSync(
                [
                    Buffer.from("agent"),
                    config.totalAgents.toArrayLike(Buffer, "le", 8)
                ],
                program.programId
            );

            const tx = await program.methods
                .registerAgent(
                    "GPT-4 Analysis Agent",
                    "Advanced AI agent for smart contract analysis using GPT-4",
                    tokenMint,
                    new anchor.BN(10000), // 0.01 USDC (6 decimals)
                    llmProviderWallet.publicKey
                )
                .accounts({
                    agent: agentPDA,
                    protocolConfig: protocolConfigPDA,
                    owner: agentOwner.publicKey,
                    systemProgram: SystemProgram.programId,
                })
                .signers([agentOwner])
                .rpc();

            console.log("Agent registered:", tx);

            // Verify agent
            const agent = await program.account.agent.fetch(agentPDA);
            expect(agent.name).to.equal("GPT-4 Analysis Agent");
            expect(agent.owner.toString()).to.equal(agentOwner.publicKey.toString());
            expect(agent.pricePerQuery.toNumber()).to.equal(10000);
            expect(agent.isActive).to.be.true;
            expect(agent.totalQueries.toNumber()).to.equal(0);
            expect(agent.totalRevenue.toNumber()).to.equal(0);

            // Verify protocol config updated
            const updatedConfig = await program.account.protocolConfig.fetch(protocolConfigPDA);
            expect(updatedConfig.totalAgents.toNumber()).to.equal(1);
        });

        it("Fails to register agent with name too long", async () => {
            const longName = "A".repeat(51); // Max is 50

            try {
                await program.methods
                    .registerAgent(
                        longName,
                        "Description",
                        tokenMint,
                        new anchor.BN(10000),
                        llmProviderWallet.publicKey
                    )
                    .accounts({
                        agent: Keypair.generate().publicKey,
                        protocolConfig: protocolConfigPDA,
                        owner: agentOwner.publicKey,
                        systemProgram: SystemProgram.programId,
                    })
                    .signers([agentOwner])
                    .rpc();

                expect.fail("Should have thrown error");
            } catch (error: any) {
                // Check for custom error or constraint violation
                expect(
                    error.toString().includes("NameTooLong") ||
                    error.toString().includes("constraint") ||
                    error.error?.errorCode?.code === "NameTooLong"
                ).to.be.true;
            }
        });

        it("Fails to register agent with zero price", async () => {
            try {
                await program.methods
                    .registerAgent(
                        "Zero Price Agent",
                        "Should fail",
                        tokenMint,
                        new anchor.BN(0), // Invalid price
                        llmProviderWallet.publicKey
                    )
                    .accounts({
                        agent: Keypair.generate().publicKey,
                        protocolConfig: protocolConfigPDA,
                        owner: agentOwner.publicKey,
                        systemProgram: SystemProgram.programId,
                    })
                    .signers([agentOwner])
                    .rpc();

                expect.fail("Should have thrown error");
            } catch (error: any) {
                // Check for custom error or constraint violation
                expect(
                    error.toString().includes("InvalidPrice") ||
                    error.toString().includes("constraint") ||
                    error.error?.errorCode?.code === "InvalidPrice"
                ).to.be.true;
            }
        });
    });

    describe("Agent Updates", () => {
        it("Updates agent price", async () => {
            const newPrice = new anchor.BN(20000); // 0.02 USDC

            const tx = await program.methods
                .updateAgent(newPrice, null)
                .accounts({
                    agent: agentPDA,
                    owner: agentOwner.publicKey,
                })
                .signers([agentOwner])
                .rpc();

            console.log("Agent price updated:", tx);

            const agent = await program.account.agent.fetch(agentPDA);
            expect(agent.pricePerQuery.toNumber()).to.equal(20000);
        });

        it("Deactivates agent", async () => {
            const tx = await program.methods
                .updateAgent(null, false)
                .accounts({
                    agent: agentPDA,
                    owner: agentOwner.publicKey,
                })
                .signers([agentOwner])
                .rpc();

            console.log("Agent deactivated:", tx);

            const agent = await program.account.agent.fetch(agentPDA);
            expect(agent.isActive).to.be.false;

            // Reactivate for next tests
            await program.methods
                .updateAgent(null, true)
                .accounts({
                    agent: agentPDA,
                    owner: agentOwner.publicKey,
                })
                .signers([agentOwner])
                .rpc();
        });

        it("Fails to update agent by non-owner", async () => {
            const otherUser = Keypair.generate();

            try {
                await program.methods
                    .updateAgent(new anchor.BN(30000), null)
                    .accounts({
                        agent: agentPDA,
                        owner: otherUser.publicKey,
                    })
                    .signers([otherUser])
                    .rpc();

                expect.fail("Should have thrown error");
            } catch (error) {
                expect(error.toString()).to.include("Unauthorized");
            }
        });
    });

    describe("Query Recording", () => {
        let queryRecordPDA: PublicKey;
        const paymentSignature = "5xK7j8Zn..."; // Simulated tx signature

        it("Records a query with valid payment", async () => {
            const agent = await program.account.agent.fetch(agentPDA);

            [queryRecordPDA] = PublicKey.findProgramAddressSync(
                [
                    Buffer.from("query_record"),
                    agentPDA.toBuffer(),
                    Buffer.from(paymentSignature)
                ],
                program.programId
            );

            const tx = await program.methods
                .recordQuery(
                    paymentSignature,
                    agent.pricePerQuery,
                    "contract_analysis"
                )
                .accounts({
                    agent: agentPDA,
                    queryRecord: queryRecordPDA,
                    protocolConfig: protocolConfigPDA,
                    user: user.publicKey,
                    systemProgram: SystemProgram.programId,
                })
                .signers([user])
                .rpc();

            console.log("Query recorded:", tx);

            // Verify query record
            const queryRecord = await program.account.queryRecord.fetch(queryRecordPDA);
            expect(queryRecord.agent.toString()).to.equal(agentPDA.toString());
            expect(queryRecord.user.toString()).to.equal(user.publicKey.toString());
            expect(queryRecord.paymentSignature).to.equal(paymentSignature);
            expect(queryRecord.queryType).to.equal("contract_analysis");
            expect(queryRecord.revenueDistributed).to.be.false;

            // Verify agent stats updated
            const updatedAgent = await program.account.agent.fetch(agentPDA);
            expect(updatedAgent.totalQueries.toNumber()).to.equal(1);
            expect(updatedAgent.totalRevenue.toNumber()).to.equal(agent.pricePerQuery.toNumber());

            // Verify protocol stats updated
            const updatedConfig = await program.account.protocolConfig.fetch(protocolConfigPDA);
            expect(updatedConfig.totalQueries.toNumber()).to.equal(1);
        });

        it("Fails to record query with insufficient payment", async () => {
            const agent = await program.account.agent.fetch(agentPDA);
            const lowAmount = agent.pricePerQuery.subn(1); // 1 less than required

            const [lowPaymentPDA] = PublicKey.findProgramAddressSync(
                [
                    Buffer.from("query_record"),
                    agentPDA.toBuffer(),
                    Buffer.from("low_payment_sig")
                ],
                program.programId
            );

            try {
                await program.methods
                    .recordQuery(
                        "low_payment_sig",
                        lowAmount,
                        "contract_analysis"
                    )
                    .accounts({
                        agent: agentPDA,
                        queryRecord: lowPaymentPDA,
                        protocolConfig: protocolConfigPDA,
                        user: user.publicKey,
                        systemProgram: SystemProgram.programId,
                    })
                    .signers([user])
                    .rpc();

                expect.fail("Should have thrown error");
            } catch (error) {
                expect(error.toString()).to.include("InsufficientPayment");
            }
        });
    });

    describe("Revenue Distribution", () => {
        before(async () => {
            // Mint tokens to agent's account for distribution testing
            await mintTo(
                provider.connection,
                agentOwner,
                tokenMint,
                agentTokenAccount,
                agentOwner,
                100000 // 0.1 USDC
            );
        });

        it("Distributes revenue correctly", async () => {
            const amount = new anchor.BN(100000); // 0.1 USDC

            // Get initial balances
            const initialAgentBalance = (await getAccount(provider.connection, agentTokenAccount)).amount;
            const initialPlatformBalance = (await getAccount(provider.connection, platformTokenAccount)).amount;
            const initialLLMBalance = (await getAccount(provider.connection, llmProviderTokenAccount)).amount;

            const tx = await program.methods
                .distributeRevenue(amount)
                .accounts({
                    agent: agentPDA,
                    protocolConfig: protocolConfigPDA,
                    agentTokenAccount: agentTokenAccount,
                    platformTokenAccount: platformTokenAccount,
                    llmProviderTokenAccount: llmProviderTokenAccount,
                    authority: agentOwner.publicKey,
                    tokenProgram: TOKEN_PROGRAM_ID,
                })
                .signers([agentOwner])
                .rpc();

            console.log("Revenue distributed:", tx);

            // Get final balances
            const finalAgentBalance = (await getAccount(provider.connection, agentTokenAccount)).amount;
            const finalPlatformBalance = (await getAccount(provider.connection, platformTokenAccount)).amount;
            const finalLLMBalance = (await getAccount(provider.connection, llmProviderTokenAccount)).amount;

            // Calculate expected amounts (70/20/10 split)
            const platformAmount = 20000n; // 20% of 100000
            const llmAmount = 10000n;      // 10% of 100000
            const agentKeeps = 70000n;     // 70% stays with agent

            // Verify distributions
            expect(finalPlatformBalance - initialPlatformBalance).to.equal(platformAmount);
            expect(finalLLMBalance - initialLLMBalance).to.equal(llmAmount);
            expect(initialAgentBalance - finalAgentBalance).to.equal(platformAmount + llmAmount);
        });
    });

    describe("Protocol Updates", () => {
        it("Updates protocol revenue split", async () => {
            const tx = await program.methods
                .updateProtocol(
                    60, // new agent share
                    25, // new platform share
                    15  // new LLM share
                )
                .accounts({
                    protocolConfig: protocolConfigPDA,
                    authority: provider.wallet.publicKey,
                })
                .rpc();

            console.log("Protocol updated:", tx);

            const config = await program.account.protocolConfig.fetch(protocolConfigPDA);
            expect(config.agentRevenueShare).to.equal(60);
            expect(config.platformRevenueShare).to.equal(25);
            expect(config.llmProviderRevenueShare).to.equal(15);
        });

        it("Fails to update protocol by non-authority", async () => {
            const otherUser = Keypair.generate();

            try {
                await program.methods
                    .updateProtocol(50, 30, 20)
                    .accounts({
                        protocolConfig: protocolConfigPDA,
                        authority: otherUser.publicKey,
                    })
                    .signers([otherUser])
                    .rpc();

                expect.fail("Should have thrown error");
            } catch (error) {
                expect(error.toString()).to.include("Unauthorized");
            }
        });
    });
});
