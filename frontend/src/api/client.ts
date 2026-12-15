const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/v1";
const REFRESH_STORAGE_KEY = "inventory_refresh_token";

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: "Bearer";
  expires_in: number;
}

export interface User {
  user_id: number;
  fname: string;
  lname: string;
  email: string;
  created_at: string;
  updated_at: string;
}

export interface Inventory {
  inventory_id: number;
  owner_id: number;
  created_at: string;
}

export interface Category {
  category_id: number;
  inventory_id: number;
  category_name: string;
  category_description: string | null;
  created_at: string;
}

export type QuantityUnit = "count" | "kg" | "g" | "ml" | "l";

export interface Item {
  item_id: number;
  inventory_id: number;
  category_id: number;
  name: string;
  quantity: number;
  unit: QuantityUnit;
  comment: string | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export type Permission = "read" | "edit";

export interface Share {
  share_id: number;
  inventory_id: number;
  user_id: number;
  email: string;
  permission: Permission;
  custom_name: string | null;
  shared_at: string;
  updated_at: string;
}

export interface Paginated<T> {
  data: T[];
  page: number;
  limit: number;
  total: number;
}

export class ApiError extends Error {
  status: number;
  code: string;
  details: Array<{ field: string; issue: string }>;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Array<{ field: string; issue: string }> = []
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let accessToken: string | null = null;
let refreshPromise: Promise<TokenPair> | null = null;

export function getStoredRefreshToken(): string | null {
  return sessionStorage.getItem(REFRESH_STORAGE_KEY);
}

export function setTokens(pair: TokenPair | null): void {
  if (pair === null) {
    accessToken = null;
    sessionStorage.removeItem(REFRESH_STORAGE_KEY);
    return;
  }
  accessToken = pair.access_token;
  sessionStorage.setItem(REFRESH_STORAGE_KEY, pair.refresh_token);
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body?.error) {
      return new ApiError(
        res.status,
        body.error.code ?? "ERROR",
        body.error.message ?? res.statusText,
        body.error.details ?? []
      );
    }
  } catch {
    // Non-JSON error body
  }
  return new ApiError(res.status, "HTTP_ERROR", res.statusText || "Request failed");
}

async function refreshSession(): Promise<TokenPair> {
  const stored = getStoredRefreshToken();
  if (!stored) {
    throw new ApiError(401, "UNAUTHENTICATED", "Session expired");
  }

  if (!refreshPromise) {
    refreshPromise = (async () => {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: stored }),
      });
      if (!res.ok) {
        setTokens(null);
        throw await parseError(res);
      }
      const pair: TokenPair = await res.json();
      setTokens(pair);
      return pair;
    })().finally(() => {
      refreshPromise = null;
    });
  }

  return refreshPromise;
}

async function request<T>(
  path: string,
  options: RequestInit & { auth?: boolean; retryOn401?: boolean } = {}
): Promise<T> {
  const { auth = true, retryOn401 = true, headers, ...fetchOptions } = options;

  if (auth && !accessToken && getStoredRefreshToken()) {
    await refreshSession();
  }

  const reqHeaders = new Headers(headers);
  if (fetchOptions.body && !reqHeaders.has("Content-Type")) {
    reqHeaders.set("Content-Type", "application/json");
  }
  if (auth && accessToken) {
    reqHeaders.set("Authorization", `Bearer ${accessToken}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...fetchOptions,
    headers: reqHeaders,
  });

  if (res.status === 401 && auth && retryOn401 && getStoredRefreshToken()) {
    await refreshSession();
    return request<T>(path, { ...options, retryOn401: false });
  }

  if (!res.ok) {
    throw await parseError(res);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export const api = {
  async signup(payload: {
    fname: string;
    lname: string;
    email: string;
    password: string;
  }): Promise<TokenPair> {
    const pair = await request<TokenPair>("/auth/signup", {
      method: "POST",
      auth: false,
      body: JSON.stringify(payload),
    });
    setTokens(pair);
    return pair;
  },

  async login(payload: { email: string; password: string }): Promise<TokenPair> {
    const pair = await request<TokenPair>("/auth/login", {
      method: "POST",
      auth: false,
      body: JSON.stringify(payload),
    });
    setTokens(pair);
    return pair;
  },

  async logout(): Promise<void> {
    const rt = getStoredRefreshToken();
    try {
      if (rt && accessToken) {
        await request<void>("/auth/logout", {
          method: "POST",
          retryOn401: false,
          body: JSON.stringify({ refresh_token: rt }),
        });
      }
    } finally {
      setTokens(null);
    }
  },

  restoreSession(): Promise<TokenPair> {
    return refreshSession();
  },

  getMe(): Promise<User> {
    return request<User>("/users/me");
  },

  getMyInventory(): Promise<Inventory> {
    return request<Inventory>("/users/me/inventory");
  },

  listCategories(inventoryId: number, page = 1, limit = 50): Promise<Paginated<Category>> {
    return request<Paginated<Category>>(
      `/inventories/${inventoryId}/categories?page=${page}&limit=${limit}`
    );
  },

  createCategory(
    inventoryId: number,
    payload: { category_name: string; category_description: string | null }
  ): Promise<Category> {
    return request<Category>(`/inventories/${inventoryId}/categories`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateCategory(
    categoryId: number,
    payload: { category_name: string; category_description: string | null }
  ): Promise<Category> {
    return request<Category>(`/categories/${categoryId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  deleteCategory(categoryId: number): Promise<void> {
    return request<void>(`/categories/${categoryId}`, { method: "DELETE" });
  },

  listItems(categoryId: number, page = 1, limit = 20, q = ""): Promise<Paginated<Item>> {
    const params = new URLSearchParams({
      page: String(page),
      limit: String(limit),
    });
    if (q.trim()) {
      params.set("q", q.trim());
    }
    return request<Paginated<Item>>(`/categories/${categoryId}/items?${params.toString()}`);
  },

  createItem(
    categoryId: number,
    payload: { name: string; quantity: number; unit: QuantityUnit; comment: string | null }
  ): Promise<Item> {
    return request<Item>(`/categories/${categoryId}/items`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateItem(
    itemId: number,
    payload: {
      name: string;
      quantity: number;
      unit: QuantityUnit;
      comment: string | null;
      category_id: number;
      version: number;
    }
  ): Promise<Item> {
    return request<Item>(`/items/${itemId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  deleteItem(itemId: number): Promise<void> {
    return request<void>(`/items/${itemId}`, { method: "DELETE" });
  },

  listShares(role: "owner" | "recipient", page = 1, limit = 50): Promise<Paginated<Share>> {
    return request<Paginated<Share>>(`/users/me/shares?role=${role}&page=${page}&limit=${limit}`);
  },

  createShare(payload: { email: string; permission: Permission }): Promise<Share> {
    return request<Share>("/users/me/shares", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  updateShare(shareId: number, payload: { permission: Permission }): Promise<Share> {
    return request<Share>(`/shares/${shareId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  renameShare(shareId: number, payload: { custom_name: string | null }): Promise<Share> {
    return request<Share>(`/shares/${shareId}/name`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  deleteShare(shareId: number): Promise<void> {
    return request<void>(`/shares/${shareId}`, { method: "DELETE" });
  },
};
