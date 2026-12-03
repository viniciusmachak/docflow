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
  document.getElementById("auth-email").focus();
}

// ---------- Login / sign-up ----------
let mode = "login";
const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const submit = document.getElementById("auth-submit");
const errorBox = document.getElementById("auth-error");
const emailInput = document.getElementById("auth-email");
const passwordInput = document.getElementById("auth-password");

function setMode(next) {
  mode = next;
  tabLogin.setAttribute("aria-selected", String(mode === "login"));
  tabRegister.setAttribute("aria-selected", String(mode === "register"));
  submit.textContent = t(mode === "login" ? "auth.login" : "auth.register");
  passwordInput.autocomplete = mode === "login" ? "current-password" : "new-password";
  document.getElementById("password-hint").hidden = mode === "login";
  clearAuthError();
}
tabLogin.addEventListener("click", () => setMode("login"));
tabRegister.addEventListener("click", () => setMode("register"));

document.getElementById("auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = emailInput.value.trim();
  const password = passwordInput.value;
  clearAuthError();

  if (!email || !password) return showAuthError(t("auth.missingFields"), !email ? emailInput : passwordInput);
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return showAuthError(t("auth.invalidEmail"), emailInput);
  if (mode === "register" && password.length < 8) {
    return showAuthError(t("auth.shortPassword"), passwordInput);
  }

  submit.disabled = true;
  try {
    if (mode === "register") await api.register(email, password);
    const { access_token } = await api.login(email, password);
    auth.token = access_token;
    passwordInput.value = "";
    if (!location.hash) location.hash = "#/documentos";
    await showApp();
  } catch (error) {
    showAuthError(error.message, error.code === "email_taken" ? emailInput : null);
  } finally {
    submit.disabled = false;
  }
});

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
  emailInput.classList.remove("invalid");
  passwordInput.classList.remove("invalid");
}

document.getElementById("logout").addEventListener("click", () => {
  auth.token = null;
  showLogin();
});

setUnauthorizedHandler(() => {
  toast(t("auth.sessionExpired"), "error");
  showLogin();
});

// ---------- Language ----------
document.querySelectorAll("[data-lang]").forEach((button) => {
  button.addEventListener("click", () => setLanguage(button.dataset.lang));
});
onLanguageChange(() => {
  setMode(mode);
  if (!appView.hidden) route(); // re-render the current screen in the new language
});

window.addEventListener("hashchange", () => { if (auth.token) route(); });

// Hide the sign-up tab when the server has registration turned off.
async function applyAuthConfig() {
  try {
    const { allow_registration } = await api.authConfig();
    document.querySelector("#login-view .tabs").hidden = !allow_registration;
    if (!allow_registration && mode === "register") setMode("login");
  } catch { /* keep the tabs; the server still rejects sign-ups if disabled */ }
}

applyStaticTranslations();
setMode("login");
applyAuthConfig();
if (auth.token) showApp();
else showLogin();
