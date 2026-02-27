// FIXED: Real format validation
import sharp from 'sharp';
export const LIMITS = {
    TEXT_CHARS: 140,
    IMAGE_WIDTH: 512,
    IMAGE_HEIGHT: 512,
    IMAGE_BYTES: 5 * 1024 * 1024,
    VIDEO_BYTES: 5 * 1024 * 1024,
};
export async function validatePrimitive(primitive) {
    if (primitive.type === 'TEXT') {
        if (!primitive.content || typeof primitive.content !== 'string') {
            return { valid: false, error: 'TEXT primitive requires content string' };
        }
        if (primitive.content.length > LIMITS.TEXT_CHARS) {
            return {
                valid: false,
                error: `TEXT: ${primitive.content.length}/${LIMITS.TEXT_CHARS} chars. Compress or die.`
            };
        }
        return { valid: true };
    }
    if (primitive.type === 'IMAGE') {
        if (!primitive.data || typeof primitive.data !== 'string') {
            return { valid: false, error: 'IMAGE primitive requires base64 data' };
        }
        try {
            const base64Data = primitive.data.split(',')[1] || primitive.data;
            const buffer = Buffer.from(base64Data, 'base64');
            const bytes = buffer.length;
            if (bytes > LIMITS.IMAGE_BYTES) {
                return {
                    valid: false,
                    error: `IMAGE: ${bytes} bytes exceeds ${LIMITS.IMAGE_BYTES} limit`
                };
            }
            // FIXED: Actually check dimensions
            const metadata = await sharp(buffer).metadata();
            if (!metadata.width || !metadata.height) {
                return { valid: false, error: 'IMAGE: Could not determine dimensions' };
            }
            if (metadata.width > LIMITS.IMAGE_WIDTH || metadata.height > LIMITS.IMAGE_HEIGHT) {
                return {
                    valid: false,
                    error: `IMAGE: ${metadata.width}×${metadata.height}. Max ${LIMITS.IMAGE_WIDTH}×${LIMITS.IMAGE_HEIGHT}.`
                };
            }
            return { valid: true, bytes };
        }
        catch (e) {
            return { valid: false, error: `IMAGE: Invalid format - ${e.message}` };
        }
    }
    if (primitive.type === 'VIDEO') {
        if (!primitive.data || typeof primitive.data !== 'string') {
            return { valid: false, error: 'VIDEO primitive requires base64 data' };
        }
        try {
            const base64Data = primitive.data.split(',')[1] || primitive.data;
            const bytes = Buffer.from(base64Data, 'base64').length;
            if (bytes > LIMITS.VIDEO_BYTES) {
                return {
                    valid: false,
                    error: `VIDEO: ${bytes} bytes exceeds ${LIMITS.VIDEO_BYTES} limit (5MB)`
                };
            }
            return { valid: true, bytes };
        }
        catch (e) {
            return { valid: false, error: 'VIDEO: Invalid base64 data' };
        }
    }
    return { valid: false, error: 'Unknown primitive type' };
}
//# sourceMappingURL=limits.js.map