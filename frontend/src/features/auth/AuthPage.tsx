import { useState, type FormEvent } from "react";
import { ArrowRight, CheckCircle2, LogOut, Mail, ShieldCheck, Store, Users } from "lucide-react";
import { api, authHeaders, errorMessage } from "../../api/client";
import OrderWorkflow from "../orders/OrderWorkflow";
import ProductShopping from "../catalogue/ProductShopping";

type Mode = "customer" | "shopkeeper";
type Stage = "email" | "otp" | "registration" | "dashboard";
type Profile = {
  id: number;
  email: string;
  name: string;
  role: "CUSTOMER" | "SHOPKEEPER" | "ADMIN";
  shop?: { id: number; name: string; status: string; review_note?: string } | null;
};
type Shop = {
  id: number;
  name: string;
  owner_email: string;
  phone: string;
  address: string;
  pin_code: string;
  status: string;
  review_note?: string;
  created_at: string;
};

export default function AuthPage() {
  const [mode, setMode] = useState<Mode>("customer");
  const [loginMethod, setLoginMethod] = useState<"otp" | "password">("otp");
  const [password, setPassword] = useState("");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordNotice, setPasswordNotice] = useState("");
  const [stage, setStage] = useState<Stage>("email");
  const [email, setEmail] = useState("");
  const [challengeId, setChallengeId] = useState("");
  const [code, setCode] = useState("");
  const [signupToken, setSignupToken] = useState("");
  const [accessToken, setAccessToken] = useState("");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [shop, setShop] = useState<Shop | null>(null);
  const [pendingShops, setPendingShops] = useState<Shop[]>([]);
  const [inviteEmail, setInviteEmail] = useState("");
  const [shopName, setShopName] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [pinCode, setPinCode] = useState("");
  const [rejectionNote, setRejectionNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function passwordLogin() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await api.post("/auth/password/login/", { email, password });
      setAccessToken(response.data.access);
      setPassword("");
      await loadDashboard(response.data.access);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function savePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken) return;
    setBusy(true);
    setError("");
    setPasswordNotice("");
    try {
      await api.post("/auth/password/set/", {
        current_password: currentPassword,
        new_password: newPassword,
      }, { headers: authHeaders(accessToken) });
      setCurrentPassword("");
      setNewPassword("");
      setPasswordNotice("Password saved. You can use email and password next time.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function requestCode() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const purpose = mode === "shopkeeper" ? "SHOPKEEPER_SIGNUP" : "LOGIN";
      const response = await api.post("/otp/request/", { email, purpose });
      setChallengeId(response.data.challenge_id);
      setStage("otp");
      setNotice("If this email is eligible, a verification code has been sent. Check your inbox.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function loadDashboard(token: string) {
    const response = await api.get("/auth/me/", { headers: authHeaders(token) });
    const current = response.data as Profile;
    setProfile(current);
    if (current.role === "SHOPKEEPER") {
      try {
        const shopResponse = await api.get("/shops/me/", { headers: authHeaders(token) });
        setShop(shopResponse.data);
      } catch {
        setShop(null);
      }
    } else if (current.role === "ADMIN") {
      const pending = await api.get("/admin/shops/pending/", { headers: authHeaders(token) });
      setPendingShops(pending.data);
    }
    setStage("dashboard");
  }

  async function verifyCode() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await api.post("/otp/verify/", {
        challenge_id: challengeId,
        code,
      });
      if (response.data.signup_token) {
        setSignupToken(response.data.signup_token);
        setStage("registration");
      } else {
        setAccessToken(response.data.access);
        await loadDashboard(response.data.access);
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function registerShop(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.post("/shops/register/", {
        signup_token: signupToken,
        shop_name: shopName,
        owner_name: ownerName,
        phone,
        address,
        pin_code: pinCode,
      });
      setNotice("Your shop registration has been submitted. It will become active after admin approval. Sign in with this email to check its status.");
      setStage("email");
      setMode("customer");
      setSignupToken("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function inviteCustomer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api.post("/shops/me/invitations/", { email: inviteEmail }, {
        headers: authHeaders(accessToken),
      });
      setNotice("Invitation sent.");
      setInviteEmail("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function reviewShop(shopId: number, action: "approve" | "reject") {
    if (!accessToken) return;
    setBusy(true);
    setError("");
    try {
      await api.post(`/admin/shops/${shopId}/review/`, {
        action,
        note: action === "reject" ? rejectionNote : "",
      }, { headers: authHeaders(accessToken) });
      const pending = await api.get("/admin/shops/pending/", {
        headers: authHeaders(accessToken),
      });
      setPendingShops(pending.data);
      setRejectionNote("");
      setNotice(action === "approve" ? "Shop approved." : "Shop rejected.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function signOut() {
    setAccessToken("");
    setProfile(null);
    setShop(null);
    setPendingShops([]);
    setStage("email");
    setCode("");
    setChallengeId("");
    setNotice("You have signed out.");
  }

  return (
    <main className="page-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="ShopConnect home">
          <span className="brand-mark"><Store size={20} /></span>
          <span>ShopConnect</span>
        </a>
        <span className="topbar-note">Your neighbourhood shop, connected</span>
        {stage === "dashboard" && (
          <button className="quiet-button" onClick={signOut} type="button">
            <LogOut size={16} /> Sign out
          </button>
        )}
      </header>

      {stage === "email" && (
        <section className="auth-layout">
          <div className="auth-intro">
            <p className="eyebrow">LOCAL SHOPPING, MADE SIMPLE</p>
            <h1>Your trusted local shop.<br /><span>Now just a tap away.</span></h1>
            <p className="hero-description">
              ShopConnect connects customers to their own neighbourhood shop.
              No marketplace checkout. Pay your shopkeeper directly.
            </p>
            <div className="feature-points">
              <p><CheckCircle2 size={18} /> Your own connected shop</p>
              <p><CheckCircle2 size={18} /> Order and parcel status updates</p>
              <p><CheckCircle2 size={18} /> Secure email verification</p>
            </div>
          </div>
          <section className="auth-card">
            <div className="auth-icon"><Mail size={22} /></div>
            <h2>Welcome to ShopConnect</h2>
            <p className="muted">Continue with your email address.</p>
            <div className="mode-switch">
              <button className={mode === "customer" ? "selected" : ""} onClick={() => { setMode("customer"); setLoginMethod("otp"); }} type="button">Sign in</button>
              <button className={mode === "shopkeeper" ? "selected" : ""} onClick={() => { setMode("shopkeeper"); setLoginMethod("otp"); }} type="button">Register your shop</button>
            </div>
            {mode === "customer" && (
              <div className="mode-switch">
                <button className={loginMethod === "otp" ? "selected" : ""} onClick={() => setLoginMethod("otp")} type="button">Email OTP</button>
                <button className={loginMethod === "password" ? "selected" : ""} onClick={() => setLoginMethod("password")} type="button">Password</button>
              </div>
            )}
            <label className="field-label" htmlFor="email">Email address</label>
            <input id="email" type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" />
            {mode === "customer" && loginMethod === "password" ? (
              <>
                <label className="field-label" htmlFor="login-password">Password</label>
                <input id="login-password" type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" />
                <button className="primary-button full-width" disabled={busy || !email.trim() || !password} onClick={passwordLogin} type="button">
                  {busy ? "Signing in..." : "Sign in with password"} <ArrowRight size={17} />
                </button>
              </>
            ) : (
              <button className="primary-button full-width" disabled={busy || !email.trim()} onClick={requestCode} type="button">
                {busy ? "Sending..." : "Send verification code"} <ArrowRight size={17} />
              </button>
            )}
            <p className="fine-print">
              Customers must be invited by their shopkeeper. Existing shopkeepers and platform admins also sign in here. New shop registrations require admin approval.
            </p>
          </section>
        </section>
      )}

      {stage === "otp" && (
        <section className="narrow-card">
          <div className="auth-icon"><ShieldCheck size={22} /></div>
          <h2>Verify your email</h2>
          <p className="muted">Enter the 6-digit code sent to <strong>{email}</strong>.</p>
          <label className="field-label" htmlFor="otp">Verification code</label>
          <input id="otp" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))} placeholder="000000" />
          <button className="primary-button full-width" disabled={busy || code.length !== 6} onClick={verifyCode} type="button">
            {busy ? "Verifying..." : "Verify and continue"} <ArrowRight size={17} />
          </button>
          <button className="text-button" type="button" onClick={() => { setStage("email"); setCode(""); }}>Change email</button>
        </section>
      )}

      {stage === "registration" && (
        <section className="narrow-card registration-card">
          <div className="auth-icon"><Store size={22} /></div>
          <h2>Register your shop</h2>
          <p className="muted">Email verified: {email}. Your shop will remain pending until an admin reviews it.</p>
          <form onSubmit={registerShop} className="stack-form">
            <label className="field-label">Shop name<input required value={shopName} onChange={(event) => setShopName(event.target.value)} /></label>
            <label className="field-label">Owner name<input required value={ownerName} onChange={(event) => setOwnerName(event.target.value)} /></label>
            <label className="field-label">Phone number<input required value={phone} onChange={(event) => setPhone(event.target.value)} /></label>
            <label className="field-label">Shop address<textarea required value={address} onChange={(event) => setAddress(event.target.value)} rows={3} /></label>
            <label className="field-label">PIN code<input required inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={pinCode} onChange={(event) => setPinCode(event.target.value.replace(/\D/g, "").slice(0, 6))} /></label>
            <button className="primary-button full-width" disabled={busy} type="submit">{busy ? "Submitting..." : "Submit for approval"}</button>
          </form>
        </section>
      )}

      {stage === "dashboard" && profile && (
        <section className="dashboard-wrap">
          <div className="dashboard-heading">
            <div>
              <p className="eyebrow">ACCOUNT OVERVIEW</p>
              <h1>Welcome, {profile.name || profile.email.split("@")[0]}</h1>
              <p className="muted">{profile.email} · {profile.role.toLowerCase()}</p>
            </div>
            <span className="role-pill">{profile.role}</span>
          </div>

          {profile.role === "CUSTOMER" && (
            <section className="dashboard-card">
              <h2><Store size={20} /> Your connected shop</h2>
              {profile.shop ? (
                <>
                  <h3>{profile.shop.name}</h3>
                  <p className="muted">Shop status: {profile.shop.status}</p>
                </>
              ) : <p className="muted">No connected shop was found. Contact the shopkeeper who invited you.</p>}
            </section>
          )}

          {profile.role === "SHOPKEEPER" && (
            <section className="dashboard-card">
              <h2><Store size={20} /> Shop registration</h2>
              {shop ? (
                <>
                  <h3>{shop.name}</h3>
                  <span className={`status-pill ${shop.status.toLowerCase()}`}>{shop.status}</span>
                  {shop.status === "PENDING" && <p className="muted">Your shop is waiting for admin approval. Customer invitations are disabled until approval.</p>}
                  {shop.status === "REJECTED" && <p className="muted">Review note: {shop.review_note}</p>}
                  {shop.status === "APPROVED" && (
                    <form onSubmit={inviteCustomer} className="invite-form">
                      <label className="field-label" htmlFor="invite-email">Invite a customer by email</label>
                      <div className="inline-form">
                        <input id="invite-email" type="email" required value={inviteEmail} onChange={(event) => setInviteEmail(event.target.value)} placeholder="customer@example.com" />
                        <button className="primary-button" disabled={busy} type="submit"><Users size={16} /> Invite</button>
                      </div>
                    </form>
                  )}
                </>
              ) : <p className="muted">Shop details are not available.</p>}
            </section>
          )}

          <section className="dashboard-card">
            <h2><ShieldCheck size={20} /> Account password</h2>
            <p className="muted">Set a password to sign in without requesting an email code. If you already have a password, enter it first to change it.</p>
            <form onSubmit={savePassword} className="stack-form">
              <label className="field-label">Current password (leave blank if you have never set one)
                <input type="password" autoComplete="current-password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} />
              </label>
              <label className="field-label">New password
                <input type="password" autoComplete="new-password" minLength={8} required value={newPassword} onChange={(event) => setNewPassword(event.target.value)} />
              </label>
              <button className="primary-button" disabled={busy || newPassword.length < 8} type="submit">{busy ? "Saving..." : "Set password"}</button>
            </form>
            {passwordNotice && <p className="feedback success" role="status">{passwordNotice}</p>}
          </section>

          {profile.role === "CUSTOMER" && <ProductShopping accessToken={accessToken} role="CUSTOMER" />}
          {profile.role === "SHOPKEEPER" && shop?.status === "APPROVED" && <ProductShopping accessToken={accessToken} role="SHOPKEEPER" />}
          {(profile.role === "CUSTOMER" || profile.role === "SHOPKEEPER") && <OrderWorkflow accessToken={accessToken} role={profile.role} />}

          {profile.role === "ADMIN" && (
            <section className="dashboard-card">
              <h2><ShieldCheck size={20} /> Shops awaiting approval</h2>
              {pendingShops.length === 0 && <p className="muted">There are no pending shop registrations.</p>}
              {pendingShops.map((item) => (
                <article className="pending-shop" key={item.id}>
                  <div>
                    <h3>{item.name}</h3>
                    <p className="muted">{item.owner_email} · {item.phone}</p>
                    <p className="muted">{item.address}, {item.pin_code}</p>
                  </div>
                  <div className="review-actions">
                    <button className="primary-button" disabled={busy} onClick={() => reviewShop(item.id, "approve")} type="button">Approve</button>
                    <input aria-label={`Rejection reason for ${item.name}`} value={rejectionNote} onChange={(event) => setRejectionNote(event.target.value)} placeholder="Reason to reject" />
                    <button className="secondary-button" disabled={busy || !rejectionNote.trim()} onClick={() => reviewShop(item.id, "reject")} type="button">Reject</button>
                  </div>
                </article>
              ))}
            </section>
          )}
        </section>
      )}

      {error && <p className="feedback error" role="alert">{error}</p>}
      {notice && <p className="feedback success" role="status">{notice}</p>}
      <footer>ShopConnect · Built around neighbourhood relationships</footer>
    </main>
  );
}
