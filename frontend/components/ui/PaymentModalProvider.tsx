/**
 * Global Payment Modal Provider
 * Subscribes to paymentModalManager and renders modal
 */

'use client';

import { useEffect, useState } from 'react';
import PaymentModal from '@/components/ui/PaymentModal';
import { paymentModalManager } from '@/lib/paymentModalManager';

export default function PaymentModalProvider() {
    const [state, setState] = useState(() => paymentModalManager.getState());

    useEffect(() => {
        const unsubscribe = paymentModalManager.subscribe(setState);
        return () => {
            unsubscribe();
        };
    }, []);

    const handleApprove = () => {
        paymentModalManager.approve();
    };

    const handleCancel = () => {
        paymentModalManager.cancel();
    };

    return (
        <PaymentModal
            isOpen={state.isOpen}
            requirement={state.requirement}
            onApprove={handleApprove}
            onCancel={handleCancel}
            isProcessing={state.isProcessing}
        />
    );
}
