const configuredBaseUrl = process.env.NEXT_PUBLIC_REELMAKER_API_URL || "http://localhost:8000";

export const API_BASE_URL = configuredBaseUrl.replace(/\/$/, "");

export function apiUrl(path: string): string {
    return `${API_BASE_URL}${path.startsWith("/") ? path : `/${path}`}`;
}
