export declare function generateCOCO(): Promise<{
    coco: {
        pubkey: string;
        created: number;
        signature: string;
    };
    privkey: string;
}>;
export declare function verifyCOCO(coco: any): Promise<boolean>;
export declare function signTWAGE(privkey: string, coco: string, primitive: any, timestamp: number, parent_id?: string): Promise<{
    signature: string;
    id: string;
}>;
export declare function verifyTWAGE(twage: any): Promise<boolean>;
export declare function signCOOKIE(privkey: string, coco: string, proof_type: string, proof_data: string, expires: number): Promise<{
    signature: string;
    id: string;
}>;
export declare function verifyCOOKIE(cookie: any): Promise<boolean>;
export declare function verifyTransfer(transfer: any): Promise<boolean>;
