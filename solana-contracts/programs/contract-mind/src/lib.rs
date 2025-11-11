use anchor_lang::prelude::*;

declare_id!("CcfwM8PVtK4QSVsDY5ag1ovhZfvR2gozowLBXvxPzupR");

pub mod constants;
pub mod errors;
pub mod instructions;
pub mod state;

use instructions::*;

#[program]
pub mod contract_mind {
    use super::*;

    /// Initialize the protocol configuration
    pub fn initialize_protocol(
        ctx: Context<InitializeProtocol>,
        platform_wallet: Pubkey,
        agent_revenue_share: u8,
        platform_revenue_share: u8,
        llm_provider_revenue_share: u8,
    ) -> Result<()> {
        instructions::initialize_protocol::handler(
            ctx,
            platform_wallet,
            agent_revenue_share,
            platform_revenue_share,
            llm_provider_revenue_share,
        )
    }

    /// Register a new AI agent
    pub fn register_agent(
        ctx: Context<RegisterAgent>,
        name: String,
        description: String,
        payment_token_mint: Pubkey,
        price_per_query: u64,
        llm_provider_wallet: Pubkey,
    ) -> Result<()> {
        instructions::register_agent::handler(
            ctx,
            name,
            description,
            payment_token_mint,
            price_per_query,
            llm_provider_wallet,
        )
    }

    /// Update agent pricing and configuration
    pub fn update_agent(
        ctx: Context<UpdateAgent>,
        price_per_query: Option<u64>,
        is_active: Option<bool>,
    ) -> Result<()> {
        instructions::update_agent::handler(ctx, price_per_query, is_active)
    }

    /// Record a successful payment and query
    pub fn record_query(
        ctx: Context<RecordQuery>,
        payment_signature: String,
        amount_paid: u64,
        query_type: String,
    ) -> Result<()> {
        instructions::record_query::handler(ctx, payment_signature, amount_paid, query_type)
    }

    /// Distribute revenue from agent wallet to platform and LLM provider
    pub fn distribute_revenue(ctx: Context<DistributeRevenue>, amount: u64) -> Result<()> {
        instructions::distribute_revenue::handler(ctx, amount)
    }

    /// Deactivate an agent (only owner can call)
    pub fn deactivate_agent(ctx: Context<DeactivateAgent>) -> Result<()> {
        instructions::deactivate_agent::handler(ctx)
    }

    /// Update protocol configuration (only authority)
    pub fn update_protocol(
        ctx: Context<UpdateProtocol>,
        agent_revenue_share: Option<u8>,
        platform_revenue_share: Option<u8>,
        llm_provider_revenue_share: Option<u8>,
    ) -> Result<()> {
        instructions::update_protocol::handler(
            ctx,
            agent_revenue_share,
            platform_revenue_share,
            llm_provider_revenue_share,
        )
    }
}
