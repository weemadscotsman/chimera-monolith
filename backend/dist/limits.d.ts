export declare const LIMITS: {
    readonly TEXT_CHARS: 140;
    readonly IMAGE_WIDTH: 512;
    readonly IMAGE_HEIGHT: 512;
    readonly IMAGE_BYTES: number;
    readonly VIDEO_BYTES: number;
};
export declare function validatePrimitive(primitive: any): Promise<{
    valid: boolean;
    error?: string;
    bytes?: number;
}>;
