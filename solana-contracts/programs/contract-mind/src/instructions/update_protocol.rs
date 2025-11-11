use crate::constants::PROTOCOL_CONFIG_SEED;
use crate::errors::ContractMindError;
use crate::state::ProtocolConfig;
use anchor_lang::prelude::*;

#[derive(Accounts)]
pub struct UpdateProtocol<'info> {
    #[account(
        mut,
        seeds = [PROTOCOL_CONFIG_SEED],
        bump = protocol_config.bump,
        has_one = authority @ ContractMindError::Unauthorized
    )]
    pub protocol_config: Account<'info, ProtocolConfig>,

    pub authority: Signer<'info>,
}

pub fn handler(
    ctx: Context<UpdateProtocol>,
    agent_revenue_share: Option<u8>,
    platform_revenue_share: Option<u8>,
    llm_provider_revenue_share: Option<u8>,
) -> Result<()> {
    let protocol_config = &mut ctx.accounts.protocol_config;

    // Update values if provided
    if let Some(agent_share) = agent_revenue_share {
        protocol_config.agent_revenue_share = agent_share;
    }

    if let Some(platform_share) = platform_revenue_share {
        protocol_config.platform_revenue_share = platform_share;
    }

    if let Some(llm_share) = llm_provider_revenue_share {
        protocol_config.llm_provider_revenue_share = llm_share;
    }

    // Validate total equals 100
    require!(
        protocol_config.agent_revenue_share
            + protocol_config.platform_revenue_share
            + protocol_config.llm_provider_revenue_share
            == 100,
        ContractMindError::InvalidRevenueShare
    );

    msg!(
        "Protocol updated - Agent: {}%, Platform: {}%, LLM: {}%",
        protocol_config.agent_revenue_share,
        protocol_config.platform_revenue_share,
        protocol_config.llm_provider_revenue_share
    );

    Ok(())
}
