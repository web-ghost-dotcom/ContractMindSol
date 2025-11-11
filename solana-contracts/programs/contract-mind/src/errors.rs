use anchor_lang::prelude::*;

#[error_code]
pub enum ContractMindError {
    #[msg("Agent name is too long (max 50 characters)")]
    NameTooLong,

    #[msg("Agent description is too long (max 200 characters)")]
    DescriptionTooLong,

    #[msg("Agent is not active")]
    AgentNotActive,

    #[msg("Invalid revenue share percentages (must sum to 100)")]
    InvalidRevenueShare,

    #[msg("Price per query must be greater than 0")]
    InvalidPrice,

    #[msg("Payment amount is less than required price")]
    InsufficientPayment,

    #[msg("Unauthorized: Only agent owner can perform this action")]
    Unauthorized,

    #[msg("Query type string is too long (max 50 characters)")]
    QueryTypeTooLong,

    #[msg("Payment signature string is too long (max 100 characters)")]
    SignatureTooLong,

    #[msg("Arithmetic overflow occurred")]
    ArithmeticOverflow,

    #[msg("Invalid token mint address")]
    InvalidTokenMint,
}
