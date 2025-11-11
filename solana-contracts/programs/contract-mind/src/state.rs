use anchor_lang::prelude::*;

/// Protocol-level configuration
#[account]
pub struct ProtocolConfig {
    /// Authority that can update protocol settings
    pub authority: Pubkey,

    /// Platform wallet receiving platform revenue
    pub platform_wallet: Pubkey,

    /// Revenue share for agents (percentage)
    pub agent_revenue_share: u8,

    /// Revenue share for platform (percentage)
    pub platform_revenue_share: u8,

    /// Revenue share for LLM providers (percentage)
    pub llm_provider_revenue_share: u8,

    /// Total number of registered agents
    pub total_agents: u64,

    /// Total queries processed
    pub total_queries: u64,

    /// Bump seed for PDA
    pub bump: u8,
}

impl ProtocolConfig {
    pub const LEN: usize = 8 + // discriminator
        32 + // authority
        32 + // platform_wallet
        1 + // agent_revenue_share
        1 + // platform_revenue_share
        1 + // llm_provider_revenue_share
        8 + // total_agents
        8 + // total_queries
        1; // bump
}

/// Individual AI Agent configuration
#[account]
pub struct Agent {
    /// Unique agent ID (derived from counter)
    pub agent_id: u64,

    /// Agent owner's wallet
    pub owner: Pubkey,

    /// Agent name (max 50 chars)
    pub name: String,

    /// Agent description (max 200 chars)
    pub description: String,

    /// Wallet receiving x402 payments
    pub payment_wallet: Pubkey,

    /// SPL token mint accepted for payment
    pub payment_token_mint: Pubkey,

    /// Price per query in token's base units
    pub price_per_query: u64,

    /// LLM provider wallet (Gemini/Claude/OpenAI)
    pub llm_provider_wallet: Pubkey,

    /// Success rate (0-100)
    pub success_rate: u8,

    /// Total queries processed
    pub total_queries: u64,

    /// Total revenue earned (in token base units)
    pub total_revenue: u64,

    /// Whether agent is currently active
    pub is_active: bool,

    /// Timestamp of registration
    pub created_at: i64,

    /// Last update timestamp
    pub updated_at: i64,

    /// Bump seed for PDA
    pub bump: u8,
}

impl Agent {
    pub const LEN: usize = 8 + // discriminator
        8 + // agent_id
        32 + // owner
        4 + 50 + // name (String with length prefix)
        4 + 200 + // description (String with length prefix)
        32 + // payment_wallet
        32 + // payment_token_mint
        8 + // price_per_query
        32 + // llm_provider_wallet
        1 + // success_rate
        8 + // total_queries
        8 + // total_revenue
        1 + // is_active
        8 + // created_at
        8 + // updated_at
        1; // bump
}

/// Record of a query/payment
#[account]
pub struct QueryRecord {
    /// Agent that processed the query
    pub agent: Pubkey,

    /// User who made the query
    pub user: Pubkey,

    /// Payment transaction signature
    pub payment_signature: String,

    /// Amount paid
    pub amount_paid: u64,

    /// Type of query
    pub query_type: String,

    /// Timestamp
    pub timestamp: i64,

    /// Whether revenue was distributed
    pub revenue_distributed: bool,

    /// Bump seed for PDA
    pub bump: u8,
}

impl QueryRecord {
    pub const LEN: usize = 8 + // discriminator
        32 + // agent
        32 + // user
        4 + 100 + // payment_signature (String with length prefix)
        8 + // amount_paid
        4 + 50 + // query_type (String with length prefix)
        8 + // timestamp
        1 + // revenue_distributed
        1; // bump
}
