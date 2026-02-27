declare global {
    namespace Express {
        interface Request {
            agent?: {
                coco: string;
                permissions: string[];
            };
        }
    }
}
export declare function broadcast(data: any): void;
