import React, { useEffect, useState } from "react";
import {
  Building2,
  ShieldCheck,
  KeyRound,
  Eye,
  EyeOff,
  LogOut,
  Sun,
  Moon,
  AlertCircle,
  ArrowRight,
  ArrowLeft,
  Lock,
  Mail,
  Server,
  Layers,
  CheckCircle2,
} from "lucide-react";
import EnterprisesPage from "./EnterprisesPage";
import { UserProfile, login, request, token, clearAuthToken } from "../api";

interface SystemEnterprisePortalProps {
  theme: "light" | "dark";
  onToggleTheme: () => void;
}

const isSuperAdminUser = (me: UserProfile | null): boolean => {
  if (!me) return false;
  return (
    me.email === "system@gmailexample.com" ||
    me.rank_level === 0 ||
    me.role_key === "system_admin"
  );
};

export default function SystemEnterprisePortal({
  theme,
  onToggleTheme,
}: SystemEnterprisePortalProps) {
  const [systemUser, setSystemUser] = useState<UserProfile | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);

  // Direct Login Dialog Box State
  const [email, setEmail] = useState("system@gmailexample.com");
  const [password, setPassword] = useState("System123@");
  const [showPassword, setShowPassword] = useState(false);
  const [loginLoading, setLoginLoading] = useState(false);
  const [loginError, setLoginError] = useState("");

  const verifySystemUser = async () => {
    setCheckingAuth(true);
    const currentToken = token();
    if (!currentToken) {
      setSystemUser(null);
      setCheckingAuth(false);
      return;
    }

    try {
      const me = await request<UserProfile>("/api/auth/me");
      if (isSuperAdminUser(me)) {
        setSystemUser(me);
      } else {
        setSystemUser(null);
      }
    } catch {
      setSystemUser(null);
    } finally {
      setCheckingAuth(false);
    }
  };

  useEffect(() => {
    verifySystemUser();
  }, []);

  const handleSystemLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError("");
    setLoginLoading(true);

    try {
      await login(email.trim(), password);
      const me = await request<UserProfile>("/api/auth/me");
      if (!isSuperAdminUser(me)) {
        clearAuthToken();
        setLoginError("Access denied: This gateway is restricted strictly to System Super-Administrators (Rank 0).");
        return;
      }
      setSystemUser(me);
    } catch (err) {
      setLoginError((err as Error).message || "Invalid System Super-Admin credentials.");
    } finally {
      setLoginLoading(false);
    }
  };

  const handleLogout = () => {
    clearAuthToken();
    setSystemUser(null);
    setEmail("system@gmailexample.com");
    setPassword("System123@");
  };

  if (checkingAuth) {
    return (
      <main className={`sa-gateway-shell ${theme}-theme`}>
        <div className="ambient-bg-glow ambient-blob-1" />
        <div className="ambient-bg-glow ambient-blob-2" />
        <div className="sa-loading-state">
          <div className="sa-gateway-badge">
            <Building2 size={28} />
          </div>
          <span>Verifying System Gateway Authorization…</span>
        </div>
      </main>
    );
  }

  // 1. If not logged in as system super-admin, show executive Super-Admin Gateway login
  if (!systemUser) {
    return (
      <main className={`sa-gateway-shell ${theme}-theme`}>
        <div className="ambient-bg-glow ambient-blob-1" />
        <div className="ambient-bg-glow ambient-blob-2" />

        {/* Top Utility Bar */}
        <header className="sa-gateway-topbar">
          <a href="/" className="sa-back-link">
            <ArrowLeft size={15} />
            <span>Workspace Login</span>
          </a>

          <button
            type="button"
            className="theme-toggle-btn"
            onClick={onToggleTheme}
            title={`Switch to ${theme === "light" ? "Dark" : "Light"} Theme`}
          >
            {theme === "light" ? <Moon size={14} /> : <Sun size={14} />}
            <span>{theme === "light" ? "Dark Theme" : "Light Theme"}</span>
          </button>
        </header>

        {/* Split Executive Gateway Container */}
        <div className="sa-gateway-split">
          {/* Left Panel: Architecture & Control Overview */}
          <section className="sa-brand-panel">
            <div className="sa-brand-header">
              <div className="sa-gateway-badge">
                <Building2 size={26} />
              </div>
              <div>
                <strong className="sa-brand-title">Atlas Control Plane</strong>
                <span className="sa-brand-sub">Multi-Tenant Enterprise Gateway</span>
              </div>
            </div>

            <div className="sa-hero-block">
              <div className="sa-clearance-pill">
                <ShieldCheck size={13} />
                <span>RANK 0 ROOT GOVERNANCE</span>
              </div>
              <h1 className="sa-hero-heading">
                Centralized control for every <span>enterprise tenant</span>
              </h1>
              <p className="sa-hero-desc">
                Provision isolated organizations, initialize dedicated Qdrant vector spaces, and govern executive access boundaries from a single hardened console.
              </p>
            </div>

            <div className="sa-pillars-list">
              <div className="sa-pillar-item">
                <div className="sa-pillar-icon">
                  <Server size={16} />
                </div>
                <div>
                  <strong>Dedicated Vector Isolation</strong>
                  <span>Per-enterprise Qdrant collections with strict ACL payload enforcement</span>
                </div>
              </div>
              <div className="sa-pillar-item">
                <div className="sa-pillar-icon">
                  <Layers size={16} />
                </div>
                <div>
                  <strong>Instant Tenant Lifecycle</strong>
                  <span>Activate, suspend, or audit connected organizations in real time</span>
                </div>
              </div>
              <div className="sa-pillar-item">
                <div className="sa-pillar-icon">
                  <CheckCircle2 size={16} />
                </div>
                <div>
                  <strong>Zero-Trust Verification</strong>
                  <span>Token-versioned JWT sessions with mandatory Rank 0 verification</span>
                </div>
              </div>
            </div>
          </section>

          {/* Right Panel: Super-Admin Auth Card */}
          <section className="sa-form-panel">
            <div className="sa-form-header">
              <div className="sa-form-eyebrow">
                <KeyRound size={13} />
                <span>SYSTEM SUPER-ADMIN</span>
              </div>
              <h2>Authorize Gateway Access</h2>
              <p>Sign in with your root administrator credentials to manage enterprises.</p>
            </div>

            {loginError && (
              <div className="alert-banner error animated-fade-in" style={{ marginBottom: "18px" }}>
                <AlertCircle size={17} />
                <span>{loginError}</span>
              </div>
            )}

            <form onSubmit={handleSystemLogin} className="sa-login-form">
              <div className="sa-field">
                <label htmlFor="sa-email">Administrator Email</label>
                <div className="sa-input-wrap">
                  <Mail size={16} className="sa-input-icon" />
                  <input
                    id="sa-email"
                    type="email"
                    required
                    autoComplete="username"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="admin@organization.com"
                    className="sa-input"
                  />
                </div>
              </div>

              <div className="sa-field">
                <label htmlFor="sa-password">Master Password</label>
                <div className="sa-input-wrap">
                  <Lock size={16} className="sa-input-icon" />
                  <input
                    id="sa-password"
                    type={showPassword ? "text" : "password"}
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter master password"
                    className="sa-input sa-input-password"
                  />
                  <button
                    type="button"
                    className="sa-eye-btn"
                    onClick={() => setShowPassword(!showPassword)}
                    title={showPassword ? "Hide password" : "Show password"}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                className="sa-submit-btn"
                disabled={loginLoading}
              >
                {loginLoading ? (
                  <>
                    <div className="spinner-dot" />
                    <span>Verifying Clearance…</span>
                  </>
                ) : (
                  <>
                    <span>Enter Enterprise Portal</span>
                    <ArrowRight size={17} />
                  </>
                )}
              </button>

              <div className="sa-security-footer">
                <Lock size={12} />
                <span>Restricted to Rank 0 System Administrators • All attempts are audited</span>
              </div>
            </form>
          </section>
        </div>
      </main>
    );
  }

  // 2. Once logged in as system super-admin: Display dedicated single-tab dashboard
  return (
    <main className={`app-shell ${theme}-theme`}>
      {/* Dedicated Single-Tab Sidebar */}
      <aside className="sidebar" style={{ width: "260px" }}>
        <div className="sidebar-top">
          <div className="brand-mark bg-indigo-600 text-white">
            <Building2 size={20} />
          </div>
          <div className="brand-copy">
            <strong>System Control</strong>
            <span>Enterprise Gateway</span>
          </div>
        </div>

        <div className="workspace-label">
          <span>PORTAL MODULE</span>
          <i />
        </div>

        {/* ONLY ONE TAB: Connected Enterprises */}
        <nav className="sidebar-nav">
          <button className="nav-item active" style={{ width: "100%" }}>
            <Building2 size={18} />
            <span>Connected Enterprises</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="secure-note" style={{ marginBottom: "1rem" }}>
            <ShieldCheck size={14} className="text-indigo-400" />
            <span>Master System Mode Active</span>
          </div>
          <button className="btn-logout" onClick={handleLogout} style={{ width: "100%" }}>
            <LogOut size={16} />
            <span>Exit Portal</span>
          </button>
        </div>
      </aside>

      {/* Main Content Pane with Scroll Container */}
      <div className="app-main-wrapper main-pane">
        {/* Top Header */}
        <header className="top-nav-bar top-header">
          <div className="top-nav-left header-breadcrumbs">
            <div className="breadcrumb">
              <span className="crumb-app" style={{ fontSize: "11px", fontWeight: 700, color: "var(--text-muted)", letterSpacing: "0.5px" }}>SYSTEM GATEWAY</span>
              <span className="sep">/</span>
              <strong className="current-page-title" style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--text)" }}>Connected Enterprises</strong>
            </div>
          </div>

          <div className="top-nav-right-actions header-controls">
            <button
              type="button"
              className="theme-toggle-btn btn-theme-toggle"
              onClick={onToggleTheme}
              title={`Switch to ${theme === "light" ? "Dark" : "Light"} theme`}
            >
              {theme === "light" ? <Moon size={15} /> : <Sun size={15} />}
              <span>{theme === "light" ? "Dark Theme" : "Light Theme"}</span>
            </button>

            <div className="top-user-pill">
              <span className="role-badge" style={{ background: "#4f46e5", color: "#fff" }}>
                SUPER-ADMIN
              </span>
              <span className="user-email-tag">{systemUser.email}</span>
            </div>
          </div>
        </header>

        {/* Content Area with Smooth Scrollable Viewport */}
        <section className="app-content ent-portal-content">
          <EnterprisesPage currentUser={systemUser} />
        </section>
      </div>
    </main>
  );
}

