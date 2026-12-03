import { api, auth, setUnauthorizedHandler } from "./api.js";
import { applyStaticTranslations, onLanguageChange, setLanguage, t } from "./i18n.js";
import { toast } from "./ui.js";
import { renderAgentTask, renderAgents } from "./views/agents.js";
import { renderDocument, renderDocuments } from "./views/documents.js";
import { renderGenerate } from "./views/generate.js";
import { renderHistory } from "./views/history.js";

const loginView = document.getElementById("login-view");
const appView = document.getElementById("app-view");
const view = document.getElementById("view");

// Views may register a cleanup (e.g. stop polling) that runs on navigation.
let cleanup = null;

const routes = [
  [/^documentos$/, () => renderDocuments(view)],
  [/^documentos\/([\w-]+)$/, (id) => renderDocument(view, id)],
  [/^gerar$/, () => renderGenerate(view)],
  [/^historico$/, () => renderHistory(view)],
  [/^agentes$/, () => renderAgents(view)],
  [/^agentes\/([\w-]+)$/, (id) => renderAgentTask(view, id)],
];

async function route() {
  if (!auth.token) return showLogin();
  const path = location.hash.replace(/^#\/?/, "") || "documentos";

  if (cleanup) cleanup();
  cleanup = null;

  document.querySelectorAll(".nav a").forEach((link) => {
    const active = path.split("/")[0] === link.dataset.route;
    link.classList.toggle("active", active);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });

  for (const [pattern, render] of routes) {
    const match = path.match(pattern);
    if (match) {
      view.replaceChildren();
      cleanup = (await render(...match.slice(1))) || null;
      view.focus({ preventScroll: true });
      return;
    }
  }
  location.hash = "#/documentos";
}

async function showApp() {
  try {
    const user = await api.me();
    document.getElementById("user-email").textContent = user.email;
  } catch {
    return showLogin();
  }
  loginView.hidden = true;
  appView.hidden = false;
  route();
}

function showLogin() {
  if (cleanup) cleanup();
  cleanup = null;
  appView.hidden = true;
  loginView.hidden = false;
  currentForm().email.focus();
}

// ---------- Login / sign-up (flip card) ----------
const flipToggle = document.getElementById("auth-flip");
const flipSwitch = document.getElementById("auth-switch");
const frontFace = document.querySelector(".auth-flip__front");
const backFace = document.querySelector(".auth-flip__back");
const errorBox = document.getElementById("auth-error");
const forms = {
  login: {
    form: document.getElementById("login-form"),
    email: document.getElementById("login-email"),
    password: document.getElementById("login-password"),
  },
  register: {
    form: document.getElementById("register-form"),
    email: document.getElementById("register-email"),
    password: document.getElementById("register-password"),
  },
};
let mode = "login";
const currentForm = () => forms[mode];

function setMode(next) {
  mode = next;
  flipToggle.checked = mode === "register";
  // Only the visible face can be focused or read by screen readers.
  frontFace.inert = mode !== "login";
  backFace.inert = mode !== "register";
  clearAuthError();
}
flipToggle.addEventListener("change", () => {
  setMode(flipToggle.checked ? "register" : "login");
  // Wait for the flip to finish before moving focus to the new face.
  setTimeout(() => currentForm().email.focus({ preventScroll: true }), 400);
});

for (const [formMode, fields] of Object.entries(forms)) {
  fields.form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const email = fields.email.value.trim();
    const password = fields.password.value;
    const button = fields.form.querySelector("button[type=submit]");
    clearAuthError();

    if (!email || !password) return showAuthError(t("auth.missingFields"), !email ? fields.email : fields.password);
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return showAuthError(t("auth.invalidEmail"), fields.email);
    if (formMode === "register" && password.length < 8) {
      return showAuthError(t("auth.shortPassword"), fields.password);
    }

    button.disabled = true;
    try {
      if (formMode === "register") await api.register(email, password);
      const { access_token } = await api.login(email, password);
      await enterApp(access_token);
    } catch (error) {
      showAuthError(error.message, error.code === "email_taken" ? fields.email : null);
    } finally {
      button.disabled = false;
    }
  });
}

const demoBox = document.getElementById("demo-login");
const demoSubmit = document.getElementById("demo-submit");
demoSubmit.addEventListener("click", async () => {
  clearAuthError();
  demoSubmit.disabled = true;
  try {
    const { access_token } = await api.demoLogin();
    await enterApp(access_token);
  } catch (error) {
    showAuthError(error.message);
  } finally {
    demoSubmit.disabled = false;
  }
});

async function enterApp(token) {
  auth.token = token;
  Object.values(forms).forEach((fields) => { fields.password.value = ""; });
  if (!location.hash) location.hash = "#/documentos";
  await showApp();
}

function showAuthError(message, input = null) {
  errorBox.textContent = message;
  errorBox.hidden = false;
  if (input) {
    input.classList.add("invalid");
    input.focus();
  }
}

function clearAuthError() {
  errorBox.hidden = true;
  Object.values(forms).forEach((fields) => {
    fields.email.classList.remove("invalid");
    fields.password.classList.remove("invalid");
  });
}

document.getElementById("logout").addEventListener("click", () => {
  auth.token = null;
  showLogin();
});

setUnauthorizedHandler(() => {
  toast(t("auth.sessionExpired"), "error");
  showLogin();
});

// ---------- Language (PT / EN radios; i18n keeps every group in sync) ----------
document.querySelectorAll("[data-lang-radio]").forEach((input) => {
  input.addEventListener("change", () => { if (input.checked) setLanguage(input.value); });
});
onLanguageChange(() => {
  if (!appView.hidden) route(); // re-render the current screen in the new language
});

// ---------- Theme (switch: checked = dark). Initial theme is set in index.html. ----------
const THEME_KEY = "docflow_theme";
function applyTheme(dark) {
  if (dark) document.documentElement.dataset.theme = "dark";
  else delete document.documentElement.dataset.theme;
  document.querySelectorAll("[data-theme-toggle]").forEach((input) => { input.checked = dark; });
}
document.querySelectorAll("[data-theme-toggle]").forEach((input) => {
  input.addEventListener("change", () => {
    applyTheme(input.checked);
    try { localStorage.setItem(THEME_KEY, input.checked ? "dark" : "light"); } catch { /* storage blocked */ }
  });
});
applyTheme(document.documentElement.dataset.theme === "dark");

window.addEventListener("hashchange", () => { if (auth.token) route(); });

// Hide the sign-up switch when registration is off; show guest login when the server allows it.
async function applyAuthConfig() {
  try {
    const { allow_registration, demo_login } = await api.authConfig();
    flipSwitch.hidden = !allow_registration;
    demoBox.hidden = !demo_login;
    if (!allow_registration && mode === "register") setMode("login");
  } catch { /* keep the switch; the server still rejects sign-ups if disabled */ }
}

applyStaticTranslations();
setMode("login");
applyAuthConfig();
if (auth.token) showApp();
else showLogin();
