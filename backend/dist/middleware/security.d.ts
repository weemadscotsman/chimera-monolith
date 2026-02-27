/**
 * TWAGGER SECURITY MIDDLEWARE
 *
 * Express middleware for comprehensive security:
 * - Helmet-style security headers
 * - Request sanitization
 * - IP-based protection
 * - CORS hardening
 * - Content Security Policy
 */
import type { Request, Response, NextFunction } from 'express';
export declare function securityHeaders(req: Request, res: Response, next: NextFunction): void;
interface SanitizationOptions {
    maxBodySize?: number;
    allowedContentTypes?: string[];
}
export declare function createSanitizationMiddleware(options?: SanitizationOptions): (req: Request, res: Response, next: NextFunction) => Response<any, Record<string, any>> | undefined;
export declare function getClientIp(req: Request): string;
export declare function ipProtectionMiddleware(req: Request, res: Response, next: NextFunction): Response<any, Record<string, any>> | undefined;
interface CorsOptions {
    allowedOrigins?: string[];
    allowedMethods?: string[];
    allowedHeaders?: string[];
    allowCredentials?: boolean;
    maxAge?: number;
}
export declare function createCorsMiddleware(options?: CorsOptions): (req: Request, res: Response, next: NextFunction) => Response<any, Record<string, any>> | undefined;
export declare function requestLogging(req: Request, res: Response, next: NextFunction): void;
export declare function errorHandler(err: Error, req: Request, res: Response, _next: NextFunction): void;
export declare function healthCheck(req: Request, res: Response): void;
export {};
