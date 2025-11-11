use crate::errors::ContractMindError;
use crate::state::Agent;
use anchor_lang::prelude::*;

#[derive(Accounts)]
pub struct DeactivateAgent<'info> {
    #[account(
        mut,
        has_one = owner @ ContractMindError::Unauthorized
    )]
    pub agent: Account<'info, Agent>,

    pub owner: Signer<'info>,
}

pub fn handler(ctx: Context<DeactivateAgent>) -> Result<()> {
    let agent = &mut ctx.accounts.agent;
    let clock = Clock::get()?;

    agent.is_active = false;
    agent.updated_at = clock.unix_timestamp;

    msg!("Agent {} deactivated", agent.agent_id);

    Ok(())
}
