import { ArrowRight, Store } from "lucide-react";

export default function App() {
  return (
    <main className="page-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="ShopConnect home">
          <span className="brand-mark"><Store size={20} /></span>
          <span>ShopConnect</span>
        </a>
        <span className="topbar-note">Your neighbourhood shop, connected</span>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">LOCAL SHOPPING, MADE SIMPLE</p>
          <h1>Your trusted local shop.<br /><span>Now just a tap away.</span></h1>
          <p className="hero-description">
            Make your shopping list, send it to your connected shop, and follow
            every step until your parcel is in your hands.
          </p>
          <div className="hero-actions">
            <button className="primary-button" type="button" disabled>
              Customer app <ArrowRight size={17} />
            </button>
            <button className="secondary-button" type="button" disabled>
              Shopkeeper dashboard
            </button>
          </div>
          <p className="prototype-note">Application foundation — authentication and live API are not connected yet.</p>
        </div>
        <aside className="trust-card">
          <div className="trust-icon"><Store size={22} /></div>
          <h2>Your shop stays your shop.</h2>
          <p>ShopConnect connects you with the shop you choose. Customers pay the shopkeeper directly.</p>
          <div className="trust-rule"><span /> No marketplace commission flow</div>
        </aside>
      </section>
      <footer>ShopConnect · Built around neighbourhood relationships</footer>
    </main>
  );
}
