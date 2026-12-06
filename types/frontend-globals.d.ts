interface Error {
  status?: number;
}

interface Window {
  API_BASE_URL: string | null;
  authenticatedFetch: typeof fetch;
  getAdminSession: () => unknown;
  api: Record<string, unknown>;
}

interface RequestInit {
  duplex?: "half" | "full";
}
