use crate::constants::PROTOCOL_CONFIG_SEED;
use crate::errors::ContractMindError;
use crate::state::ProtocolConfig;
use anchor_lang::prelude::*;

#[derive(Accounts)]
pub struct InitializeProtocol<'info> {
    #[account(
        init,
        payer = authority,
        space = ProtocolConfig::LEN,
        seeds = [PROTOCOL_CONFIG_SEED],
        bump
    )]
    pub protocol_config: Account<'info, ProtocolConfig>,

    #[account(mut)]
    pub authority: Signer<'info>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<InitializeProtocol>,
    platform_wallet: Pubkey,
    agent_revenue_share: u8,
    platform_revenue_share: u8,
    llm_provider_revenue_share: u8,
) -> Result<()> {
    // Validate revenue shares sum to 100
    require!(
        agent_revenue_share + platform_revenue_share + llm_provider_revenue_share == 100,
        ContractMindError::InvalidRevenueShare
    );

    let protocol_config = &mut ctx.accounts.protocol_config;

    protocol_config.authority = ctx.accounts.authority.key();
    protocol_config.platform_wallet = platform_wallet;
    protocol_config.agent_revenue_share = agent_revenue_share;
    protocol_config.platform_revenue_share = platform_revenue_share;
    protocol_config.llm_provider_revenue_share = llm_provider_revenue_share;
    protocol_config.total_agents = 0;
    protocol_config.total_queries = 0;
    protocol_config.bump = ctx.bumps.protocol_config;

    msg!(
        "Protocol initialized with platform wallet: {}",
        platform_wallet
    );
    msg!(
        "Revenue split - Agent: {}%, Platform: {}%, LLM: {}%",
        agent_revenue_share,
        platform_revenue_share,
        llm_provider_revenue_share
    );

    Ok(())
}
