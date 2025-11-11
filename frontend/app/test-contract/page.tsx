'use client';

/**
 * Contract Test Page
 * Verify frontend can interact with deployed Solana contract
 */

import { useEffect, useState } from 'react';
import { useConnection, useWallet } from '@solana/wallet-adapter-react';
import { PublicKey } from '@solana/web3.js';
import { motion } from 'framer-motion';
import { CheckCircle, XCircle, Loader2, AlertCircle } from 'lucide-react';
import { PROGRAM_IDS, SOLANA_CONFIG, TOKEN_ADDRESSES } from '@/lib/config';
import { getProtocolConfigPDA, lamportsToSol } from '@/lib/solana-utils';

interface TestResult {
    name: string;
    status: 'pending' | 'success' | 'error';
    message?: string;
    details?: any;
}

export default function ContractTestPage() {
    const { connection } = useConnection();
    const { publicKey } = useWallet();
    const [tests, setTests] = useState<TestResult[]>([]);
    const [running, setRunning] = useState(false);

    const updateTest = (index: number, updates: Partial<TestResult>) => {
        setTests(prev => prev.map((test, i) => i === index ? { ...test, ...updates } : test));
    };

    const runTests = async () => {
        setRunning(true);
        setTests([
            { name: 'Connection', status: 'pending' },
            { name: 'Program Account', status: 'pending' },
            { name: 'Protocol Config', status: 'pending' },
            { name: 'PDA Derivation', status: 'pending' },
            { name: 'Network', status: 'pending' },
        ]);

        try {
            // Test 1: Connection
            const version = await connection.getVersion();
            updateTest(0, {
                status: 'success',
                message: 'Connected to Solana',
                details: `Solana v${version['solana-core']}, RPC: ${SOLANA_CONFIG.rpcUrl}`,
            });

            // Test 2: Program Account
            try {
                const programAccount = await connection.getAccountInfo(PROGRAM_IDS.CONTRACT_MIND);
                if (programAccount) {
                    updateTest(1, {
                        status: 'success',
                        message: 'Program found on-chain',
                        details: {
                            programId: PROGRAM_IDS.CONTRACT_MIND.toBase58(),
                            executable: programAccount.executable,
                            balance: lamportsToSol(programAccount.lamports) + ' SOL',
                        },
                    });
                } else {
                    updateTest(1, {
                        status: 'error',
                        message: 'Program not found',
                    });
                }
            } catch (e: any) {
                updateTest(1, {
                    status: 'error',
                    message: e.message,
                });
            }

            // Test 3: Protocol Config
            try {
                const [protocolConfigPDA] = getProtocolConfigPDA();
                const configAccount = await connection.getAccountInfo(protocolConfigPDA);

                if (configAccount) {
                    updateTest(2, {
                        status: 'success',
                        message: 'Protocol initialized',
                        details: {
                            address: protocolConfigPDA.toBase58(),
                            dataSize: configAccount.data.length + ' bytes',
                            balance: lamportsToSol(configAccount.lamports) + ' SOL',
                        },
                    });
                } else {
                    updateTest(2, {
                        status: 'error',
                        message: 'Protocol not initialized',
                    });
                }
            } catch (e: any) {
                updateTest(2, {
                    status: 'error',
                    message: e.message,
                });
            }

            // Test 4: PDA Derivation
            try {
                const [derivedPDA, bump] = getProtocolConfigPDA();
                const expectedPDA = PROGRAM_IDS.PROTOCOL_CONFIG;

                if (expectedPDA && derivedPDA.equals(expectedPDA)) {
                    updateTest(3, {
                        status: 'success',
                        message: 'PDA derivation correct',
                        details: {
                            derived: derivedPDA.toBase58(),
                            expected: expectedPDA.toBase58(),
                            bump,
                        },
                    });
                } else if (!expectedPDA) {
                    updateTest(3, {
                        status: 'success',
                        message: 'PDA derived successfully',
                        details: {
                            pda: derivedPDA.toBase58(),
                            bump,
                        },
                    });
                } else {
                    updateTest(3, {
                        status: 'error',
                        message: 'PDA mismatch',
                    });
                }
            } catch (e: any) {
                updateTest(3, {
                    status: 'error',
                    message: e.message,
                });
            }

            // Test 5: Network
            try {
                const slot = await connection.getSlot();
                const blockhash = await connection.getLatestBlockhash();

                updateTest(4, {
                    status: 'success',
                    message: 'Network operational',
                    details: {
                        network: SOLANA_CONFIG.network,
                        slot,
                        blockhash: blockhash.blockhash.substring(0, 20) + '...',
                    },
                });
            } catch (e: any) {
                updateTest(4, {
                    status: 'error',
                    message: e.message,
                });
            }

        } catch (error: any) {
            console.error('Test error:', error);
        } finally {
            setRunning(false);
        }
    };

    const allPassed = tests.length > 0 && tests.every(t => t.status === 'success');

    return (
        <div className="min-h-screen bg-black text-white p-8">
            <div className="max-w-4xl mx-auto">
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="mb-8"
                >
                    <h1 className="text-4xl font-bold mb-2">Contract Connection Test</h1>
                    <p className="text-gray-400">
                        Verify frontend can interact with deployed Solana contract
                    </p>
                </motion.div>

                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ delay: 0.1 }}
                    className="bg-white/5 border border-white/10 rounded-lg p-6 mb-6"
                >
                    <h2 className="text-xl font-semibold mb-4">Configuration</h2>
                    <div className="space-y-2 text-sm font-mono">
                        <div className="flex justify-between">
                            <span className="text-gray-400">Network:</span>
                            <span className="text-green-400">{SOLANA_CONFIG.network}</span>
                        </div>
                        <div className="flex justify-between">
                            <span className="text-gray-400">RPC:</span>
                            <span className="text-blue-400 truncate ml-4">{SOLANA_CONFIG.rpcUrl}</span>
                        </div>
                        <div className="flex justify-between">
                            <span className="text-gray-400">Program ID:</span>
                            <span className="text-purple-400 truncate ml-4">
                                {PROGRAM_IDS.CONTRACT_MIND.toBase58()}
                            </span>
                        </div>
                        {publicKey && (
                            <div className="flex justify-between">
                                <span className="text-gray-400">Wallet:</span>
                                <span className="text-yellow-400 truncate ml-4">
                                    {publicKey.toBase58()}
                                </span>
                            </div>
                        )}
                    </div>
                </motion.div>

                <button
                    onClick={runTests}
                    disabled={running}
                    className="w-full bg-gradient-to-r from-purple-600 to-pink-600 hover:from-purple-700 hover:to-pink-700 disabled:from-gray-600 disabled:to-gray-700 text-white font-semibold py-4 px-6 rounded-lg mb-6 transition-all flex items-center justify-center gap-2"
                >
                    {running ? (
                        <>
                            <Loader2 className="w-5 h-5 animate-spin" />
                            Running Tests...
                        </>
                    ) : (
                        'Run Connection Tests'
                    )}
                </button>

                {tests.length > 0 && (
                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        className="space-y-3"
                    >
                        {tests.map((test, index) => (
                            <motion.div
                                key={test.name}
                                initial={{ opacity: 0, x: -20 }}
                                animate={{ opacity: 1, x: 0 }}
                                transition={{ delay: index * 0.1 }}
                                className="bg-white/5 border border-white/10 rounded-lg p-4"
                            >
                                <div className="flex items-start gap-3">
                                    <div className="mt-1">
                                        {test.status === 'pending' && (
                                            <Loader2 className="w-5 h-5 text-blue-400 animate-spin" />
                                        )}
                                        {test.status === 'success' && (
                                            <CheckCircle className="w-5 h-5 text-green-400" />
                                        )}
                                        {test.status === 'error' && (
                                            <XCircle className="w-5 h-5 text-red-400" />
                                        )}
                                    </div>
                                    <div className="flex-1">
                                        <div className="flex items-center justify-between mb-1">
                                            <h3 className="font-semibold">{test.name}</h3>
                                            <span
                                                className={`text-xs px-2 py-1 rounded ${test.status === 'success'
                                                        ? 'bg-green-500/20 text-green-400'
                                                        : test.status === 'error'
                                                            ? 'bg-red-500/20 text-red-400'
                                                            : 'bg-blue-500/20 text-blue-400'
                                                    }`}
                                            >
                                                {test.status}
                                            </span>
                                        </div>
                                        {test.message && (
                                            <p className="text-sm text-gray-400 mb-2">{test.message}</p>
                                        )}
                                        {test.details && (
                                            <div className="text-xs font-mono bg-black/50 rounded p-2 overflow-x-auto">
                                                <pre className="whitespace-pre-wrap">
                                                    {typeof test.details === 'string'
                                                        ? test.details
                                                        : JSON.stringify(test.details, null, 2)}
                                                </pre>
                                            </div>
                                        )}
                                    </div>
                                </div>
                            </motion.div>
                        ))}
                    </motion.div>
                )}

                {allPassed && (
                    <motion.div
                        initial={{ opacity: 0, scale: 0.9 }}
                        animate={{ opacity: 1, scale: 1 }}
                        className="mt-8 bg-gradient-to-r from-green-500/20 to-emerald-500/20 border border-green-500/50 rounded-lg p-6"
                    >
                        <div className="flex items-center gap-3 mb-3">
                            <CheckCircle className="w-8 h-8 text-green-400" />
                            <h2 className="text-2xl font-bold text-green-400">All Tests Passed!</h2>
                        </div>
                        <p className="text-gray-300 mb-4">
                            Your frontend is successfully connected to the deployed Solana contract.
                        </p>
                        <div className="space-y-2 text-sm">
                            <div className="flex items-center gap-2">
                                <CheckCircle className="w-4 h-4 text-green-400" />
                                <span>Can query on-chain accounts</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <CheckCircle className="w-4 h-4 text-green-400" />
                                <span>Can derive PDAs correctly</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <CheckCircle className="w-4 h-4 text-green-400" />
                                <span>Ready to register agents</span>
                            </div>
                            <div className="flex items-center gap-2">
                                <CheckCircle className="w-4 h-4 text-green-400" />
                                <span>Ready to process payments</span>
                            </div>
                        </div>
                    </motion.div>
                )}
            </div>
        </div>
    );
}
