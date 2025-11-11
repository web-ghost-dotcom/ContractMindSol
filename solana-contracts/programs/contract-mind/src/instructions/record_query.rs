use crate::constants::{
    MAX_QUERY_TYPE_LENGTH, MAX_SIGNATURE_LENGTH, PROTOCOL_CONFIG_SEED, QUERY_RECORD_SEED,
};
use crate::errors::ContractMindError;
use crate::state::{Agent, ProtocolConfig, QueryRecord};
use anchor_lang::prelude::*;

#[derive(Accounts)]
#[instruction(payment_signature: String)]
pub struct RecordQuery<'info> {
    #[account(
        mut,
        constraint = agent.is_active @ ContractMindError::AgentNotActive
    )]
    pub agent: Account<'info, Agent>,

    #[account(
        init,
        payer = user,
        space = QueryRecord::LEN,
        seeds = [
            QUERY_RECORD_SEED,
            agent.key().as_ref(),
            payment_signature.as_bytes()
        ],
        bump
    )]
    pub query_record: Account<'info, QueryRecord>,

    #[account(
        mut,
        seeds = [PROTOCOL_CONFIG_SEED],
        bump = protocol_config.bump
    )]
    pub protocol_config: Account<'info, ProtocolConfig>,

    #[account(mut)]
    pub user: Signer<'info>,

    pub system_program: Program<'info, System>,
}

pub fn handler(
    ctx: Context<RecordQuery>,
    payment_signature: String,
    amount_paid: u64,
    query_type: String,
) -> Result<()> {
    // Validate inputs
    require!(
        payment_signature.len() <= MAX_SIGNATURE_LENGTH,
        ContractMindError::SignatureTooLong
    );

    require!(
        query_type.len() <= MAX_QUERY_TYPE_LENGTH,
        ContractMindError::QueryTypeTooLong
    );

    let agent = &mut ctx.accounts.agent;

    // Validate payment amount
    require!(
        amount_paid >= agent.price_per_query,
        ContractMindError::InsufficientPayment
    );

    let query_record = &mut ctx.accounts.query_record;
    let protocol_config = &mut ctx.accounts.protocol_config;
    let clock = Clock::get()?;

    // Record query details
    query_record.agent = agent.key();
    query_record.user = ctx.accounts.user.key();
    query_record.payment_signature = payment_signature;
    query_record.amount_paid = amount_paid;
    query_record.query_type = query_type;
    query_record.timestamp = clock.unix_timestamp;
    query_record.revenue_distributed = false;
    query_record.bump = ctx.bumps.query_record;

    // Update agent stats
    agent.total_queries = agent
        .total_queries
        .checked_add(1)
        .ok_or(ContractMindError::ArithmeticOverflow)?;

    agent.total_revenue = agent
        .total_revenue
        .checked_add(amount_paid)
        .ok_or(ContractMindError::ArithmeticOverflow)?;

    agent.updated_at = clock.unix_timestamp;

    // Update protocol stats
    protocol_config.total_queries = protocol_config
        .total_queries
        .checked_add(1)
        .ok_or(ContractMindError::ArithmeticOverflow)?;

    msg!(
        "Query recorded - Agent: {}, User: {}, Amount: {}",
        agent.agent_id,
        ctx.accounts.user.key(),
        amount_paid
    );

    Ok(())
}
