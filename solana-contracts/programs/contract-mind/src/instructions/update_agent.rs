use crate::errors::ContractMindError;
use crate::state::Agent;
use anchor_lang::prelude::*;

#[derive(Accounts)]
pub struct UpdateAgent<'info> {
    #[account(
        mut,
        has_one = owner @ ContractMindError::Unauthorized
    )]
    pub agent: Account<'info, Agent>,

    pub owner: Signer<'info>,
}

pub fn handler(
    ctx: Context<UpdateAgent>,
    price_per_query: Option<u64>,
    is_active: Option<bool>,
) -> Result<()> {
    let agent = &mut ctx.accounts.agent;
    let clock = Clock::get()?;

    // Update price if provided
    if let Some(price) = price_per_query {
        require!(price > 0, ContractMindError::InvalidPrice);
        agent.price_per_query = price;
        msg!("Agent {} price updated to {}", agent.agent_id, price);
    }

    // Update active status if provided
    if let Some(active) = is_active {
        agent.is_active = active;
        msg!("Agent {} active status set to {}", agent.agent_id, active);
    }

    agent.updated_at = clock.unix_timestamp;

    Ok(())
}
