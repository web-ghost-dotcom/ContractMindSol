/**
 * Payment Modal Manager - Singleton for controlling payment modal state
 * Allows apiClient to trigger modal from non-React context
 */

import { PaymentRequirement } from '@/components/ui/PaymentModal';

type ModalState = {
    isOpen: boolean;
    requirement: PaymentRequirement | null;
    isProcessing: boolean;
};

type ModalListener = (state: ModalState) => void;

class PaymentModalManager {
    private listeners: Set<ModalListener> = new Set();
    private state: ModalState = {
        isOpen: false,
        requirement: null,
        isProcessing: false,
    };

    private resolveCallback: ((approved: boolean) => void) | null = null;

    /**
     * Subscribe to modal state changes
     */
    subscribe(listener: ModalListener) {
        this.listeners.add(listener);
        // Immediately call with current state
        listener(this.state);
        return () => this.listeners.delete(listener);
    }

    /**
     * Get current state
     */
    getState(): ModalState {
        return { ...this.state };
    }

    /**
     * Request payment approval from user
     * Returns a promise that resolves when user approves/cancels
     */
    async requestApproval(requirement: PaymentRequirement): Promise<boolean> {
        return new Promise((resolve) => {
            this.resolveCallback = resolve;
            this.updateState({
                isOpen: true,
                requirement,
                isProcessing: false,
            });
        });
    }

    /**
     * User approved payment
     */
    approve() {
        if (this.resolveCallback) {
            this.updateState({ ...this.state, isProcessing: true });
            this.resolveCallback(true);
            this.resolveCallback = null;
        }
    }

    /**
     * User cancelled payment
     */
    cancel() {
        if (this.resolveCallback) {
            this.resolveCallback(false);
            this.resolveCallback = null;
        }
        this.close();
    }

    /**
     * Close modal (called after payment completes)
     */
    close() {
        this.updateState({
            isOpen: false,
            requirement: null,
            isProcessing: false,
        });
    }

    /**
     * Update state and notify listeners
     */
    private updateState(newState: Partial<ModalState>) {
        this.state = { ...this.state, ...newState };
        this.listeners.forEach(listener => listener(this.state));
    }
}

// Singleton instance
export const paymentModalManager = new PaymentModalManager();
