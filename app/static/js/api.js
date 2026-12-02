// Thin client for the DocFlow AI API. The JWT is kept in localStorage.

const TOKEN_KEY = "docflow_token";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export const auth = {
  get token() { return localStorage.getItem(TOKEN_KEY); },
  set token(value) {
    if (value) localStorage.setItem(TOKEN_KEY, value);
    else localStorage.removeItem(TOKEN_KEY);
  },
};

let onUnauthorized = () => {};
export function setUnauthorizedHandler(handler) { onUnauthorized = handler; }

async function send(path, { method = "GET", json, form, body } = {}) {
  const headers = {};
  if (auth.token) headers.Authorization = `Bearer ${auth.token}`;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = form;
  }

  let response;
  try {
    response = await fetch(path, { method, headers, body });
  } catch {
    throw new ApiError("Não foi possível conectar ao servidor.", 0);
  }

  if (response.status === 401 && auth.token) {
    auth.token = null;
    onUnauthorized();
  }
  if (!response.ok) throw new ApiError(await errorMessage(response), response.status);
  return response;
}

async function errorMessage(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map((e) => `${e.loc.slice(1).join(".")}: ${e.msg}`).join("; ");
    }
  } catch { /* not JSON */ }
  return `Erro ${response.status}`;
}

async function json(path, options) {
  const response = await send(path, options);
  return response.status === 204 ? null : response.json();
}

export const api = {
  register: (email, password) => json("/auth/register", { method: "POST", json: { email, password } }),
  // OAuth2 password flow expects form-encoded fields.
  login: (email, password) =>
    json("/auth/login", { method: "POST", form: new URLSearchParams({ username: email, password }) }),
  me: () => json("/auth/me"),

  listDocuments: () => json("/documents?limit=100"),
  getDocument: (id) => json(`/documents/${id}`),
  uploadDocument: (file) => {
    const form = new FormData();
    form.append("file", file);
    return json("/documents/upload", { method: "POST", form });
  },
  deleteDocument: (id) => json(`/documents/${id}`, { method: "DELETE" }),
  extract: (id) => json(`/documents/${id}/extract`, { method: "POST" }),
  getExtraction: (id) => json(`/documents/${id}/extraction`),
  saveExtraction: (id, data) => json(`/documents/${id}/extraction`, { method: "PUT", json: { data } }),

  listTemplates: () => json("/templates"),
  generate: (templateName, data, outputFormat) =>
    json("/documents/generate", {
      method: "POST",
      json: { template_name: templateName, data, output_format: outputFormat },
    }),
  listGenerated: () => json("/documents/generated?limit=100"),

  executeAgent: (request, documentIds) =>
    json("/agents/execute", { method: "POST", json: { request, document_ids: documentIds } }),
  listTasks: () => json("/agents/tasks?limit=100"),
  getTask: (id) => json(`/agents/tasks/${id}`),
  reviewTask: (id, approved, comment) =>
    json(`/agents/tasks/${id}/approve`, { method: "POST", json: { approved, comment } }),

  /** Fetch a protected file and open (preview) or save it in the browser. */
  async openFile(path, filename, { inline = false } = {}) {
    const response = await send(path);
    const url = URL.createObjectURL(await response.blob());
    if (inline) {
      window.open(url, "_blank", "noopener");
    } else {
      const link = Object.assign(document.createElement("a"), { href: url, download: filename });
      link.click();
    }
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  },
};
