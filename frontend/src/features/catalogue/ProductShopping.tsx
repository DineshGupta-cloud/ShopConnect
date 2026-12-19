import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, authHeaders, errorMessage } from "../../api/client";

type Role = "CUSTOMER" | "SHOPKEEPER";
type Product = {
  id: number; sku: string; name: string; description: string; category: string;
  unit: string; price: string; stock_quantity: string; in_stock: boolean; is_active: boolean;
};
type ListItem = { id: number; product: number; product_name: string; sku: string; unit: string; quantity: string; current_unit_price: string; in_stock: boolean };
type ShoppingList = { id: number; title: string; status: string; item_count: number; items: ListItem[] };

type Props = { accessToken: string; role: Role };

export default function ProductShopping({ accessToken, role }: Props) {
  const [products, setProducts] = useState<Product[]>([]);
  const [lists, setLists] = useState<ShoppingList[]>([]);
  const [selectedList, setSelectedList] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const [category, setCategory] = useState("Grocery");
  const [unit, setUnit] = useState("piece");
  const [price, setPrice] = useState("");
  const [description, setDescription] = useState("");
  const [stock, setStock] = useState("");
  const [quantities, setQuantities] = useState<Record<number, string>>({});
  const [listTitle, setListTitle] = useState("My shopping list");

  const headers = authHeaders(accessToken);
  const load = useCallback(async () => {
    setError("");
    try {
      if (role === "SHOPKEEPER") {
        const response = await api.get("/shops/me/products/", { headers });
        setProducts(response.data);
      } else {
        const [catalogue, shoppingLists] = await Promise.all([
          api.get("/catalogue/", { headers }),
          api.get("/shopping-lists/", { headers }),
        ]);
        setProducts(catalogue.data);
        setLists(shoppingLists.data);
        setSelectedList(current => current || String(shoppingLists.data.find((item: ShoppingList) => item.status === "ACTIVE")?.id || ""));
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [accessToken, role]);

  useEffect(() => { void load(); }, [load]);

  async function createProduct(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await api.post("/shops/me/products/", {
        sku, name, category, unit, price, description,
      }, { headers });
      const created = response.data as Product;
      if (Number(stock) > 0) {
        await api.post(`/shops/me/products/${created.id}/stock-adjustments/`, {
          delta: stock, reason: "Opening stock",
        }, { headers });
      }
      setSku(""); setName(""); setPrice(""); setDescription(""); setStock("");
      setNotice("Product added to your catalogue.");
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  async function createList() {
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await api.post("/shopping-lists/", { title: listTitle }, { headers });
      setLists(current => [response.data, ...current]);
      setSelectedList(String(response.data.id));
      setNotice("Shopping list created.");
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  async function addToList(product: Product) {
    if (!selectedList) { setError("Create or select a shopping list first."); return; }
    const quantity = quantities[product.id] || "1";
    setBusy(true); setError(""); setNotice("");
    try {
      await api.post(`/shopping-lists/${selectedList}/items/`, {
        product: product.id, quantity,
      }, { headers });
      setNotice(`${product.name} added to your list.`);
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  async function submitList() {
    if (!selectedList) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await api.post(`/shopping-lists/${selectedList}/submit/`, {}, { headers });
      setNotice(`Order #${response.data.id} submitted. Your shopping list remains saved.`);
      await load();
    } catch (err) { setError(errorMessage(err)); }
    finally { setBusy(false); }
  }

  return <section className="dashboard-card">
    <div className="dashboard-heading">
      <div>
        <p className="eyebrow">{role === "SHOPKEEPER" ? "SHOP MANAGEMENT" : "YOUR SHOP"}</p>
        <h2>{role === "SHOPKEEPER" ? "Product catalogue" : "Shop catalogue & shopping list"}</h2>
        <p className="muted">{role === "SHOPKEEPER" ? "Add products and opening stock for your shop." : "Browse products from your connected neighbourhood shop."}</p>
      </div>
      <button className="secondary-button" type="button" disabled={busy} onClick={() => void load()}>Refresh</button>
    </div>

    {role === "SHOPKEEPER" && <>
      <form onSubmit={createProduct} className="stack-form">
        <h3>Add a product</h3>
        <div className="inline-form">
          <label className="field-label">SKU<input required value={sku} onChange={e => setSku(e.target.value)} placeholder="RICE-001" /></label>
          <label className="field-label">Product name<input required value={name} onChange={e => setName(e.target.value)} placeholder="Basmati Rice" /></label>
        </div>
        <div className="inline-form">
          <label className="field-label">Category<input value={category} onChange={e => setCategory(e.target.value)} /></label>
          <label className="field-label">Unit<input required value={unit} onChange={e => setUnit(e.target.value)} placeholder="kg, litre, piece" /></label>
        </div>
        <div className="inline-form">
          <label className="field-label">Price (₹)<input required type="number" min="0.01" step="0.01" value={price} onChange={e => setPrice(e.target.value)} /></label>
          <label className="field-label">Opening stock<input type="number" min="0" step="0.001" value={stock} onChange={e => setStock(e.target.value)} /></label>
        </div>
        <label className="field-label">Description<input value={description} onChange={e => setDescription(e.target.value)} /></label>
        <button className="primary-button" disabled={busy || !sku.trim() || !name.trim() || !price}>Add product</button>
      </form>
      <h3>Your products ({products.length})</h3>
      {products.length === 0 ? <p className="muted">No products yet. Add your first product above.</p> :
        <div className="order-lines">{products.map(product => <div className="order-line" key={product.id}>
          <span><strong>{product.name}</strong><br /><small>{product.sku} · {product.category} · Stock: {product.stock_quantity} {product.unit}</small></span>
          <strong>₹{product.price}</strong>
        </div>)}</div>}
    </>}

    {role === "CUSTOMER" && <>
      <div className="stack-form">
        <h3>Shopping list</h3>
        <div className="inline-form">
          <label className="field-label">Select list
            <select value={selectedList} onChange={e => setSelectedList(e.target.value)}>
              <option value="">Choose a list</option>
              {lists.filter(item => item.status === "ACTIVE").map(item => <option key={item.id} value={item.id}>{item.title} ({item.item_count} items)</option>)}
            </select>
          </label>
          <label className="field-label">New list name<input value={listTitle} onChange={e => setListTitle(e.target.value)} /></label>
          <button className="secondary-button" type="button" disabled={busy || !listTitle.trim()} onClick={() => void createList()}>Create list</button>
        </div>
      </div>
      <h3>Available products ({products.length})</h3>
      {products.length === 0 ? <p className="muted">Your shop has not added any products yet. Ask your shopkeeper to add products.</p> :
        <div className="order-lines">{products.map(product => <div className="order-line" key={product.id}>
          <span><strong>{product.name}</strong><br /><small>{product.category} · {product.unit} · {product.in_stock ? "In stock" : "Out of stock"}</small></span>
          <strong>₹{product.price}</strong>
          <input aria-label={`Quantity for ${product.name}`} type="number" min="0.001" step="0.001" value={quantities[product.id] || "1"} onChange={e => setQuantities(v => ({ ...v, [product.id]: e.target.value }))} />
          <button className="secondary-button" type="button" disabled={busy || !product.in_stock || !selectedList} onClick={() => void addToList(product)}>Add</button>
        </div>)}</div>}
      {selectedList && <div className="stack-form">
        <h3>Items in your selected list</h3>
        {lists.find(item => String(item.id) === selectedList)?.items?.length ? lists.find(item => String(item.id) === selectedList)!.items.map(item => <div className="order-line" key={item.id}>
          <span>{item.product_name} · {item.quantity} {item.unit}</span><strong>₹{item.current_unit_price}</strong>
        </div>) : <p className="muted">Your list is empty.</p>}
        <button className="primary-button" type="button" disabled={busy || !(lists.find(item => String(item.id) === selectedList)?.items?.length)} onClick={() => void submitList()}>Submit shopping list as order</button>
        <p className="fine-print">Submitting creates a separate order snapshot. Your saved shopping list remains unchanged.</p>
      </div>}
    </>}
    {error && <p className="feedback error" role="alert">{error}</p>}
    {notice && <p className="feedback success" role="status">{notice}</p>}
  </section>;
}
