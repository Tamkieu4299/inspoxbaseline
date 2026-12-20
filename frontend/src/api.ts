import type {
  BlogPost,
  BrandData,
  Category,
  Collection,
  EditorialItem,
  HomeContentAdmin,
  HomeData,
  Media,
  Page,
  PageNav,
  Product,
  QuizNavItem,
  ShopQuiz,
  ShopQuizPublic,
  OrderAdmin,
  OrderCreated,
  OrderPublic,
  SitePublic,
  SiteSettings,
  TenantAdmin,
  AdminUserRecord,
} from "./types";

const API_BASE = import.meta.env.VITE_API_URL || "";

/** FastAPI rejects "" for optional int FKs (e.g. collection_id). */
export function sanitizeAdminProductBody(body: unknown): unknown {
  if (!body || typeof body !== "object" || Array.isArray(body)) return body;
  const o = { ...(body as Record<string, unknown>) };
  for (const key of ["collection_id", "category_id"] as const) {
    const v = o[key];
    if (v === "" || v === undefined || v === null) {
      o[key] = null;
      continue;
    }
    if (typeof v === "string" && !v.trim()) {
      o[key] = null;
    }
  }
  return o;
}

const langQ = (lang?: string) => (lang ? `lang=${encodeURIComponent(lang)}` : "");

function tenantFromIpPort(host: string, port: string): string | null {
  if (!/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) return null;
  if (port === "3001") return "baseline";
  if (port === "3000") return "shop1";
  return null;
}

const HOST_TENANT: Record<string, string> = {
  "baselineclub.vn": "baseline",
  "www.baselineclub.vn": "baseline",
};

export const tenantSlug = (): string => {
  const host = (window.location.hostname || "").trim();
  const mapped = HOST_TENANT[host.toLowerCase()];
  if (mapped) return mapped;
  const port = (window.location.port || "").trim();
  const fromIp = tenantFromIpPort(host, port);
  if (fromIp) return fromIp;

  const explicit = (import.meta.env.VITE_TENANT_SLUG || "").trim();
  if (explicit) return explicit;

  const first = host.split(".")[0] || "";
  if (/^[a-z][a-z0-9-]*$/.test(first) && !["www", "localhost"].includes(first)) {
    return first;
  }
  return "shop1";
};

const tenantHeader = (): Record<string, string> => ({ "X-Tenant": tenantSlug() });

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (!headers.has("X-Tenant")) headers.set("X-Tenant", tenantSlug());
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `${res.status} ${res.statusText}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  getHome: (lang?: string) => request<HomeData>(`/api/home?${langQ(lang)}`),
  getCollections: (lang?: string) => request<Collection[]>(`/api/collections?${langQ(lang)}`),
  getCollection: (slug: string, lang?: string) =>
    request<Collection>(`/api/collections/${slug}?${langQ(lang)}`),
  getProducts: (params?: Record<string, string | undefined>) => {
    const qs = params ? `?${new URLSearchParams(Object.entries(params).filter(([, v]) => v).map(([k, v]) => [k, v as string])).toString()}` : "";
    return request<import("./types").ProductListPage>(`/api/products${qs}`);
  },
  getProductBrands: (params?: { category?: string }) => {
    const qs = params?.category ? `?category=${encodeURIComponent(params.category)}` : "";
    return request<string[]>(`/api/products/brands${qs}`);
  },
  getProduct: (slug: string, lang?: string) =>
    request<Product>(`/api/products/${slug}?${langQ(lang)}`),
  getCategories: (lang?: string) => request<Category[]>(`/api/categories?${langQ(lang)}`),
  getBrand: (lang?: string) => request<BrandData>(`/api/brand?${langQ(lang)}`),
  getMedia: () => request<Media[]>("/api/media"),
  getPages: (lang?: string) => request<PageNav[]>(`/api/pages?${langQ(lang)}`),
  getPage: (slug: string, lang?: string) => request<Page>(`/api/pages/${slug}?${langQ(lang)}`),
  getBlogPosts: (
    lang?: string,
    params?: { q?: string; category?: string; product_slug?: string },
  ) => {
    const qs = new URLSearchParams();
    const lq = langQ(lang);
    if (lq) lq.split("&").forEach((p) => {
      const [k, v] = p.split("=");
      if (k) qs.set(k, v || "");
    });
    if (params?.q) qs.set("q", params.q);
    if (params?.category) qs.set("category", params.category);
    if (params?.product_slug) qs.set("product_slug", params.product_slug);
    return request<BlogPost[]>(`/api/blog-posts?${qs.toString()}`);
  },
  getBlogPost: (slug: string, lang?: string) =>
    request<BlogPost>(`/api/blog-posts/${slug}?${langQ(lang)}`),
  getSite: (lang?: string) => request<SitePublic>(`/api/site?${langQ(lang)}`),
  getQuizzes: (lang?: string) => request<QuizNavItem[]>(`/api/quizzes?${langQ(lang)}`),
  getQuiz: (slug: string, lang?: string) =>
    request<ShopQuizPublic>(`/api/quizzes/${encodeURIComponent(slug)}?${langQ(lang)}`),
  createOrder: (body: {
    customer_name: string;
    customer_phone: string;
    shipping_address: string;
    customer_email?: string | null;
    note?: string | null;
    items: { product_id: number; quantity: number; color?: string | null; size?: string | null }[];
  }) =>
    request<OrderCreated>(`/api/orders`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...tenantHeader() },
      body: JSON.stringify(body),
    }),
  lookupOrder: (phone: string, orderNumber: string) =>
    request<OrderPublic>(
      `/api/orders/lookup?phone=${encodeURIComponent(phone)}&order_number=${encodeURIComponent(orderNumber)}`,
    ),
  getAuctions: (lang?: string) =>
    request<import("./types").AuctionLotSummary[]>(`/api/auctions?${langQ(lang)}`),
  getAuction: (productSlug: string, lang?: string) =>
    request<import("./types").AuctionLotDetail>(
      `/api/auctions/${encodeURIComponent(productSlug)}?${langQ(lang)}`,
    ),
  placeBid: (
    productSlug: string,
    body: {
      amount: number;
      bidder_name: string;
      bidder_phone: string;
      bidder_email?: string | null;
    },
  ) =>
    request<import("./types").AuctionBidPlaced>(`/api/auctions/${encodeURIComponent(productSlug)}/bids`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...tenantHeader() },
      body: JSON.stringify(body),
    }),
};

const adminToken = () => sessionStorage.getItem("inspo_admin_token") || "";

const adminTenantSlug = () => sessionStorage.getItem("inspo_admin_tenant") || tenantSlug();

function adminHeaders(token?: string): Record<string, string> {
  const t = token || adminToken();
  return {
    "Content-Type": "application/json",
    "X-Tenant": adminTenantSlug(),
    ...(t ? { Authorization: `Bearer ${t}` } : {}),
  };
}

function adminFormHeaders(): Record<string, string> {
  const t = adminToken();
  return { "X-Tenant": adminTenantSlug(), ...(t ? { Authorization: `Bearer ${t}` } : {}) };
}

export interface AdminUserProfile {
  id: number;
  username: string;
  tenant_id: number;
  is_super_admin: boolean;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  tenant: { id: number; slug: string; name: string };
  user: AdminUserProfile;
  accessible_tenants: { id: number; slug: string; name: string }[];
}

export interface MeResponse {
  user: AdminUserProfile;
  tenant: { id: number; slug: string; name: string };
  accessible_tenants: { id: number; slug: string; name: string }[];
}

export interface TamHubSyncStatus {
  enabled: boolean;
  interval_seconds: number;
  sync_inventory_to_inspo: boolean;
  env_interval_seconds: number;
  state_path: string;
  last_run_at: string | null;
  last_finished_at: string | null;
  last_status: string;
  last_error: string | null;
  last_duration_ms: number | null;
  last_reason: string | null;
  running: boolean;
  tenants: Record<string, { status: string; at?: string; message?: string }>;
  recent_errors: { at: string; reason: string; message: string }[];
}

const ADMIN_PROFILE_KEY = "inspo_admin_profile";

function saveAdminProfile(user: AdminUserProfile) {
  sessionStorage.setItem(ADMIN_PROFILE_KEY, JSON.stringify(user));
}

export function getAdminProfile(): AdminUserProfile | null {
  try {
    const raw = sessionStorage.getItem(ADMIN_PROFILE_KEY);
    return raw ? (JSON.parse(raw) as AdminUserProfile) : null;
  } catch {
    return null;
  }
}

export const adminApi = {
  setToken(token: string) {
    sessionStorage.setItem("inspo_admin_token", token);
  },
  getToken: adminToken,
  clearToken() {
    sessionStorage.removeItem("inspo_admin_token");
    sessionStorage.removeItem(ADMIN_PROFILE_KEY);
  },
  setTenant(slug: string) {
    sessionStorage.setItem("inspo_admin_tenant", slug);
  },
  getTenant: adminTenantSlug,
  clearTenant() {
    sessionStorage.removeItem("inspo_admin_tenant");
  },
  login: async (username: string, password: string): Promise<LoginResponse> => {
    const res = await fetch(`${API_BASE}/api/admin/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!res.ok) throw new Error(await res.text());
    const data = (await res.json()) as LoginResponse;
    saveAdminProfile(data.user);
    return data;
  },
  testAuth: async () => {
    const me = await request<MeResponse>("/api/admin/auth/me", { headers: adminHeaders() });
    saveAdminProfile(me.user);
    return me;
  },

  getCollections: () => request<Collection[]>(`/api/admin/collections`, { headers: adminHeaders() }),
  createCollection: (body: unknown) =>
    request<Collection>(`/api/admin/collections`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateCollection: (id: number, body: unknown) =>
    request<Collection>(`/api/admin/collections/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  deleteCollection: (id: number) =>
    request(`/api/admin/collections/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getProducts: () => request<Product[]>(`/api/admin/products`, { headers: adminHeaders() }),
  createProduct: (body: unknown) =>
    request<Product>(`/api/admin/products`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(sanitizeAdminProductBody(body)),
    }),
  updateProduct: (id: number, body: unknown) =>
    request<Product>(`/api/admin/products/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(sanitizeAdminProductBody(body)),
    }),
  deleteProduct: (id: number) =>
    request(`/api/admin/products/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getCategories: () => request<Category[]>(`/api/admin/categories`, { headers: adminHeaders() }),
  createCategory: (body: unknown) =>
    request<Category>(`/api/admin/categories`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateCategory: (id: number, body: unknown) =>
    request<Category>(`/api/admin/categories/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  deleteCategory: (id: number) =>
    request(`/api/admin/categories/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getMedia: () => request<Media[]>(`/api/admin/media`, { headers: adminHeaders() }),
  uploadMedia: async (file: File | Blob, name?: string) => {
    const form = new FormData();
    const uploadFile =
      file instanceof File ? file : new File([file], name || "image.jpg", { type: file.type || "image/jpeg" });
    form.append("file", uploadFile);
    const res = await fetch(`${API_BASE}/api/admin/media/upload`, {
      method: "POST",
      headers: adminFormHeaders(),
      body: form,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  replaceMedia: async (id: number, file: File | Blob) => {
    const form = new FormData();
    const uploadFile =
      file instanceof File ? file : new File([file], "crop.jpg", { type: file.type || "image/jpeg" });
    form.append("file", uploadFile);
    const res = await fetch(`${API_BASE}/api/admin/media/${id}`, {
      method: "PUT",
      headers: adminFormHeaders(),
      body: form,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
  deleteMedia: (id: number) =>
    request(`/api/admin/media/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getHome: () => request<HomeContentAdmin>(`/api/admin/home`, { headers: adminHeaders() }),
  updateHome: (body: unknown) =>
    request<HomeContentAdmin>(`/api/admin/home`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),

  getEditorial: () => request<EditorialItem[]>(`/api/admin/editorial`, { headers: adminHeaders() }),
  createEditorial: (body: unknown) =>
    request<EditorialItem>(`/api/admin/editorial`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateEditorial: (id: number, body: unknown) =>
    request<EditorialItem>(`/api/admin/editorial/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  deleteEditorial: (id: number) =>
    request(`/api/admin/editorial/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getPages: () => request<Page[]>(`/api/admin/pages`, { headers: adminHeaders() }),
  createPage: (body: unknown) =>
    request<Page>(`/api/admin/pages`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updatePage: (id: number, body: unknown) =>
    request<Page>(`/api/admin/pages/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  deletePage: (id: number) =>
    request(`/api/admin/pages/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getQuizzes: () => request<ShopQuiz[]>(`/api/admin/quizzes`, { headers: adminHeaders() }),
  createQuiz: (body: unknown) =>
    request<ShopQuiz>(`/api/admin/quizzes`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateQuiz: (id: number, body: unknown) =>
    request<ShopQuiz>(`/api/admin/quizzes/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  deleteQuiz: (id: number) =>
    request(`/api/admin/quizzes/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getBlogPosts: () => request<BlogPost[]>(`/api/admin/blog-posts`, { headers: adminHeaders() }),
  createBlogPost: (body: unknown) =>
    request<BlogPost>(`/api/admin/blog-posts`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateBlogPost: (id: number, body: unknown) =>
    request<BlogPost>(`/api/admin/blog-posts/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  deleteBlogPost: (id: number) =>
    request(`/api/admin/blog-posts/${id}`, { method: "DELETE", headers: adminHeaders() }),

  getSite: () => request<SiteSettings>(`/api/admin/site`, { headers: adminHeaders() }),
  updateSite: (body: unknown) =>
    request<SiteSettings>(`/api/admin/site`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),

  getOrders: (status?: string) => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return request<OrderAdmin[]>(`/api/admin/orders${qs}`, { headers: adminHeaders() });
  },
  getOrder: (id: number) => request<OrderAdmin>(`/api/admin/orders/${id}`, { headers: adminHeaders() }),
  updateOrderStatus: (id: number, status: string) =>
    request<OrderAdmin>(`/api/admin/orders/${id}`, {
      method: "PATCH",
      headers: adminHeaders(),
      body: JSON.stringify({ status }),
    }),
  exportOrdersCsv: async () => {
    const res = await fetch(`${API_BASE}/api/admin/orders/export.csv`, { headers: adminHeaders() });
    if (!res.ok) throw new Error(await res.text());
    return res.blob();
  },

  getTenants: () => request<TenantAdmin[]>(`/api/admin/tenants`, { headers: adminHeaders() }),
  createTenant: (body: unknown) =>
    request<TenantAdmin>(`/api/admin/tenants`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateTenant: (id: number, body: unknown) =>
    request<TenantAdmin>(`/api/admin/tenants/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  resetTenantPassword: (id: number, password: string) =>
    request(`/api/admin/tenants/${id}/reset-password`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify({ password }),
    }),

  getAdminUsers: () => request<AdminUserRecord[]>(`/api/admin/users`, { headers: adminHeaders() }),
  createAdminUser: (body: { username: string; is_super_admin?: boolean; tenant_ids?: number[] }) =>
    request<{ user: AdminUserRecord; generated_password: string }>(`/api/admin/users`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateAdminUser: (id: number, body: { is_active?: boolean; is_super_admin?: boolean; tenant_ids?: number[] }) =>
    request<AdminUserRecord>(`/api/admin/users/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  resetAdminUserPassword: (id: number) =>
    request<{ user: AdminUserRecord; generated_password: string }>(`/api/admin/users/${id}/reset-password`, {
      method: "POST",
      headers: adminHeaders(),
    }),

  getAnalytics: (days = 30) =>
    request<import("./types").AnalyticsDashboard>(
      `/api/admin/analytics?days=${encodeURIComponent(String(days))}`,
      { headers: adminHeaders() },
    ),

  getTamHubSync: () => request<TamHubSyncStatus>(`/api/admin/tamhub-sync`, { headers: adminHeaders() }),
  updateTamHubSync: (body: {
    enabled?: boolean;
    interval_seconds?: number;
    sync_inventory_to_inspo?: boolean;
  }) =>
    request<TamHubSyncStatus>(`/api/admin/tamhub-sync`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  runTamHubSync: () =>
    request<{ ok: boolean; message: string }>(`/api/admin/tamhub-sync/run`, {
      method: "POST",
      headers: adminHeaders(),
    }),

  getAuctionLots: () =>
    request<import("./types").AuctionLotAdmin[]>(`/api/admin/auctions`, { headers: adminHeaders() }),
  createAuctionLot: (body: unknown) =>
    request<import("./types").AuctionLotAdmin>(`/api/admin/auctions`, {
      method: "POST",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  updateAuctionLot: (id: number, body: unknown) =>
    request<import("./types").AuctionLotAdmin>(`/api/admin/auctions/${id}`, {
      method: "PUT",
      headers: adminHeaders(),
      body: JSON.stringify(body),
    }),
  getAuctionBids: (lotId: number) =>
    request<import("./types").AuctionBidAdmin[]>(`/api/admin/auctions/${lotId}/bids`, {
      headers: adminHeaders(),
    }),
  closeAuctionLot: (lotId: number) =>
    request<import("./types").AuctionLotAdmin>(`/api/admin/auctions/${lotId}/close`, {
      method: "POST",
      headers: adminHeaders(),
    }),
};
