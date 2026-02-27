export declare function createPairing(): {
    id: `${string}-${string}-${string}-${string}-${string}`;
    xrpAmount: number;
    destinationTag: number;
    expiresAt: number;
};
export declare function markPaid(pairId: string, txHash: string): void;
