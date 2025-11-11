use crate::constants::PROTOCOL_CONFIG_SEED;
use crate::errors::ContractMindError;
use crate::state::{Agent, ProtocolConfig};
use anchor_lang::prelude::*;
use anchor_spl::token::{self, Token, TokenAccount, Transfer};

#[derive(Accounts)]
pub struct DistributeRevenue<'info> {
    #[account(mut)]
    pub agent: Account<'info, Agent>,

    #[account(
        seeds = [PROTOCOL_CONFIG_SEED],
        bump = protocol_config.bump
    )]
    pub protocol_config: Account<'info, ProtocolConfig>,

    /// Agent's token account (source of funds)
    #[account(
        mut,
        constraint = agent_token_account.owner == agent.payment_wallet
    )]
    pub agent_token_account: Account<'info, TokenAccount>,

    /// Platform token account (receives platform share)
    #[account(
        mut,
        constraint = platform_token_account.owner == protocol_config.platform_wallet
    )]
    pub platform_token_account: Account<'info, TokenAccount>,

    /// LLM provider token account (receives LLM share)
    #[account(
        mut,
        constraint = llm_provider_token_account.owner == agent.llm_provider_wallet
    )]
    pub llm_provider_token_account: Account<'info, TokenAccount>,

    /// Authority that can sign transfers (agent owner)
    #[account(
        constraint = authority.key() == agent.payment_wallet @ ContractMindError::Unauthorized
    )]
    pub authority: Signer<'info>,

    pub token_program: Program<'info, Token>,
}

pub fn handler(ctx: Context<DistributeRevenue>, amount: u64) -> Result<()> {
    let protocol_config = &ctx.accounts.protocol_config;

    // Calculate shares
    let platform_amount = (amount as u128)
        .checked_mul(protocol_config.platform_revenue_share as u128)
        .and_then(|v| v.checked_div(100))
        .and_then(|v| u64::try_from(v).ok())
        .ok_or(ContractMindError::ArithmeticOverflow)?;

    let llm_provider_amount = (amount as u128)
        .checked_mul(protocol_config.llm_provider_revenue_share as u128)
        .and_then(|v| v.checked_div(100))
        .and_then(|v| u64::try_from(v).ok())
        .ok_or(ContractMindError::ArithmeticOverflow)?;

    // Agent keeps the rest (should be agent_revenue_share %)

    // Transfer to platform
    if platform_amount > 0 {
        let cpi_accounts = Transfer {
            from: ctx.accounts.agent_token_account.to_account_info(),
            to: ctx.accounts.platform_token_account.to_account_info(),
            authority: ctx.accounts.authority.to_account_info(),
        };

        let cpi_program = ctx.accounts.token_program.to_account_info();
        let cpi_ctx = CpiContext::new(cpi_program, cpi_accounts);

        token::transfer(cpi_ctx, platform_amount)?;

        msg!("Transferred {} to platform", platform_amount);
    }

    // Transfer to LLM provider
    if llm_provider_amount > 0 {
        let cpi_accounts = Transfer {
            from: ctx.accounts.agent_token_account.to_account_info(),
            to: ctx.accounts.llm_provider_token_account.to_account_info(),
            authority: ctx.accounts.authority.to_account_info(),
        };

        let cpi_program = ctx.accounts.token_program.to_account_info();
        let cpi_ctx = CpiContext::new(cpi_program, cpi_accounts);

        token::transfer(cpi_ctx, llm_provider_amount)?;

        msg!("Transferred {} to LLM provider", llm_provider_amount);
    }

    msg!(
        "Revenue distribution complete - Platform: {}, LLM: {}, Agent keeps rest",
        platform_amount,
        llm_provider_amount
    );

    Ok(())
}
