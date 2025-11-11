/**
 * Payment Modal - X402 Payment Confirmation
 * Shows payment details before wallet popup
 */

'use client';

import { Lock, AlertCircle, X } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

export interface PaymentRequirement {
    amount: string;
    recipient: string;
    token: string;
    facilitator?: string;
    nonce: string;
    resource: string;
    description?: string;
}

interface PaymentModalProps {
    isOpen: boolean;
    requirement: PaymentRequirement | null;
    onApprove: () => void;
    onCancel: () => void;
    isProcessing?: boolean;
}

export default function PaymentModal({
    isOpen,
    requirement,
    onApprove,
    onCancel,
    isProcessing = false,
}: PaymentModalProps) {
    if (!requirement) return null;

    const formatTokenAddress = (address: string) => {
        return `${address.slice(0, 4)}...${address.slice(-4)}`;
    };

    return (
        <AnimatePresence>
            {isOpen && (
                <>
                    {/* Backdrop */}
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        exit={{ opacity: 0 }}
                        className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50"
                        onClick={onCancel}
                    />

                    {/* Modal */}
                    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
                        <motion.div
                            initial={{ opacity: 0, scale: 0.95, y: 20 }}
                            animate={{ opacity: 1, scale: 1, y: 0 }}
                            exit={{ opacity: 0, scale: 0.95, y: 20 }}
                            transition={{ type: 'spring', duration: 0.3 }}
                            className="relative w-full max-w-md bg-black border border-white/10 rounded-xl shadow-2xl overflow-hidden"
                            onClick={(e) => e.stopPropagation()}
                        >
                            {/* Header */}
                            <div className="flex items-center justify-between p-6 border-b border-white/10">
                                <div className="flex items-center gap-3">
                                    <div className="flex items-center justify-center w-10 h-10 bg-white/5 border border-white/10 rounded-lg">
                                        <Lock className="w-5 h-5 text-white" />
                                    </div>
                                    <div>
                                        <h2 className="text-lg font-semibold text-white">
                                            Payment Required
                                        </h2>
                                        <p className="text-xs text-gray-400">
                                            X402 Protocol
                                        </p>
                                    </div>
                                </div>
                                <button
                                    onClick={onCancel}
                                    disabled={isProcessing}
                                    className="p-2 text-gray-400 hover:text-white hover:bg-white/5 rounded-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                                >
                                    <X className="w-5 h-5" />
                                </button>
                            </div>

                            {/* Content */}
                            <div className="p-6 space-y-4">
                                {/* Warning */}
                                <div className="flex items-start gap-3 p-4 bg-yellow-500/5 border border-yellow-500/20 rounded-lg">
                                    <AlertCircle className="w-5 h-5 text-yellow-400 flex-shrink-0 mt-0.5" />
                                    <div>
                                        <p className="text-sm font-medium text-yellow-400">
                                            This action requires payment
                                        </p>
                                        <p className="text-xs text-gray-400 mt-1">
                                            You will be prompted to approve the transaction in your wallet
                                        </p>
                                    </div>
                                </div>

                                {/* Payment Details */}
                                <div className="space-y-3">
                                    <div className="flex justify-between items-center py-3 border-b border-white/10">
                                        <span className="text-sm text-gray-400">Amount</span>
                                        <span className="text-sm font-semibold text-white">
                                            {requirement.amount} USDC
                                        </span>
                                    </div>

                                    <div className="flex justify-between items-center py-3 border-b border-white/10">
                                        <span className="text-sm text-gray-400">Recipient</span>
                                        <span className="text-sm font-mono text-white">
                                            {formatTokenAddress(requirement.recipient)}
                                        </span>
                                    </div>

                                    <div className="flex justify-between items-center py-3 border-b border-white/10">
                                        <span className="text-sm text-gray-400">Token</span>
                                        <span className="text-sm font-mono text-white">
                                            {formatTokenAddress(requirement.token)}
                                        </span>
                                    </div>

                                    <div className="flex justify-between items-center py-3">
                                        <span className="text-sm text-gray-400">Network</span>
                                        <span className="text-sm text-white">Solana Devnet</span>
                                    </div>
                                </div>

                                {/* Info */}
                                <div className="p-4 bg-white/5 border border-white/10 rounded-lg">
                                    <p className="text-xs text-gray-400 leading-relaxed">
                                        Payment will be processed through the X402 protocol.
                                        Transaction fees are covered by the facilitator.
                                        Only confirm if you trust this website.
                                    </p>
                                </div>
                            </div>

                            {/* Actions */}
                            <div className="flex gap-3 p-6 border-t border-white/10 bg-white/[0.02]">
                                <button
                                    onClick={onCancel}
                                    disabled={isProcessing}
                                    className="flex-1 px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white font-medium hover:bg-white/10 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                                >
                                    Cancel
                                </button>
                                <button
                                    onClick={onApprove}
                                    disabled={isProcessing}
                                    className="flex-1 px-4 py-3 bg-white text-black rounded-lg font-semibold hover:bg-gray-200 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                                >
                                    {isProcessing ? (
                                        <span className="flex items-center justify-center gap-2">
                                            <span className="inline-block w-4 h-4 border-2 border-black/20 border-t-black rounded-full animate-spin" />
                                            Processing...
                                        </span>
                                    ) : (
                                        'Pay with Wallet'
                                    )}
                                </button>
                            </div>
                        </motion.div>
                    </div>
                </>
            )}
        </AnimatePresence>
    );
}
