use crate::constants::{AGENT_SEED, MAX_DESCRIPTION_LENGTH, MAX_NAME_LENGTH, PROTOCOL_CONFIG_SEED};
use crate::errors::ContractMindError;
use crate::state::{Agent, ProtocolConfig};
use anchor_lang::prelude::*;

#[derive(Accounts)]
#[instruction(name: String)]
pub struct RegisterAgent<'info> {
    #[account(
        init,
        payer = owner,
        space = Agent::LEN,
        seeds = [
            AGENT_SEED,
            protocol_config.total_agents.to_le_bytes().as_ref()
        ],
        bump
    )]
    pub agent: Account<'info, Agent>,

    #[account(
        mut,
        seeds = [PROTOCOL_CONFIG_SEED],
        bump = protocol_config.bump
    )]
    pub protocol_config: Account<'info, ProtocolConfig>,

    #[account(mut)]
    pub owner: Signer<'info>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<RegisterAgent>,
    name: String,
    description: String,
    payment_token_mint: Pubkey,
    price_per_query: u64,
    llm_provider_wallet: Pubkey,
) -> Result<()> {
    // Validate inputs
    require!(
        name.len() <= MAX_NAME_LENGTH,
        ContractMindError::NameTooLong
    );

    require!(
        description.len() <= MAX_DESCRIPTION_LENGTH,
        ContractMindError::DescriptionTooLong
    );

    require!(price_per_query > 0, ContractMindError::InvalidPrice);

    let agent = &mut ctx.accounts.agent;
    let protocol_config = &mut ctx.accounts.protocol_config;
    let clock = Clock::get()?;

    // Set agent data
    agent.agent_id = protocol_config.total_agents;
    agent.owner = ctx.accounts.owner.key();
    agent.name = name;
    agent.description = description;
    agent.payment_wallet = ctx.accounts.owner.key(); // Owner's wallet receives payments
    agent.payment_token_mint = payment_token_mint;
    agent.price_per_query = price_per_query;
    agent.llm_provider_wallet = llm_provider_wallet;
    agent.success_rate = 100; // Start with 100% success rate
    agent.total_queries = 0;
    agent.total_revenue = 0;
    agent.is_active = true;
    agent.created_at = clock.unix_timestamp;
    agent.updated_at = clock.unix_timestamp;
    agent.bump = ctx.bumps.agent;

    // Increment total agents
    protocol_config.total_agents = protocol_config
        .total_agents
        .checked_add(1)
        .ok_or(ContractMindError::ArithmeticOverflow)?;

    msg!(
        "Agent registered - ID: {}, Name: {}, Price: {}",
        agent.agent_id,
        agent.name,
        agent.price_per_query
    );

    Ok(())
}
