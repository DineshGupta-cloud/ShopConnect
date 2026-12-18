import { useCallback, useEffect, useId, useRef, useState } from "react";
import { CheckCircle2, ClipboardCheck, CreditCard, PackageCheck, RefreshCw, Truck } from "lucide-react";
import { api, authHeaders, errorMessage } from "../../api/client";

type Role = "CUSTOMER" | "SHOPKEEPER";
type Payment = { id:number; amount:string; method:"CASH"|"UPI"; reference:string; status:"PENDING"|"VERIFIED"|"REJECTED"; verification_note:string };
type Item = { id:number; product_name:string; sku:string; unit:string; quantity:string; line_total:string; packed_checked_at:string|null };
type Order = { id:number; order_number:string; status:string; subtotal:string; items:Item[]; payments:Payment[]; verified_paid_total:string; outstanding_amount:string; customer_email?:string; shop_name?:string };
type Props = { accessToken:string; role:Role };

export default function OrderWorkflow({accessToken,role}:Props) {
  const [orders,setOrders]=useState<Order[]>([]);
  const componentId=useId();
  const paymentKeyCounter=useRef(0);
  const [checked,setChecked]=useState<Record<number,number[]>>({});
  const [amount,setAmount]=useState<Record<number,string>>({});
  const [method,setMethod]=useState<Record<number,"CASH"|"UPI">>({});
  const [reference,setReference]=useState<Record<number,string>>({});
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");


  const load=useCallback(async()=>{
    try {
      const response=await api.get(role==="CUSTOMER"?"/orders/":"/shops/me/orders/",{headers:authHeaders(accessToken)});
      setOrders(Array.isArray(response.data)?response.data:response.data.results||[]);
    } catch(e) { setError(errorMessage(e)); }
  },[accessToken,role]);

  useEffect(()=>{
    let active=true;
    api.get(role==="CUSTOMER"?"/orders/":"/shops/me/orders/",{headers:authHeaders(accessToken)})
      .then(response=>{if(active)setOrders(Array.isArray(response.data)?response.data:response.data.results||[]);})
      .catch(e=>{if(active)setError(errorMessage(e));});
    return ()=>{active=false;};
  },[accessToken,role]);

  async function action(_orderId:number,path:string,payload:Record<string,unknown>={}) {
    setBusy(true);setError("");setNotice("");
    try {
      await api.post(path,payload,{headers:authHeaders(accessToken)});
      setNotice("Order updated successfully.");
      await load();
    } catch(e) {setError(errorMessage(e));}
    finally {setBusy(false);}
  }

  async function submitPayment(order:Order) {
    const payMethod=method[order.id]||"UPI";
    await action(order.id,`/orders/${order.id}/payments/`,{
      amount:amount[order.id],method:payMethod,reference:reference[order.id]||"",
      idempotency_key:`web-${componentId}-${order.id}-${paymentKeyCounter.current}`
    });
    setAmount(current=>({...current,[order.id]:""}));
    setReference(current=>({...current,[order.id]:""}));
  }

  return <section className="orders-workspace">
    <div className="dashboard-heading">
      <div><p className="eyebrow">STAGE 4 · ORDER FULFILMENT</p><h2>{role==="CUSTOMER"?"Your orders":"Shop orders"}</h2><p className="muted">Packing, direct payment and parcel handover.</p></div>
      <button className="secondary-button" type="button" disabled={busy} onClick={()=>void load()}><RefreshCw size={15}/> Refresh</button>
    </div>
    {error&&<p className="feedback error" role="alert">{error}</p>}
    {notice&&<p className="feedback success" role="status">{notice}</p>}
    {orders.length===0?<div className="empty-orders">No orders yet. Orders will appear here when a customer submits a shopping list.</div>:
      <div className="order-grid">{orders.map(order=>{
        const itemIds=order.items.map(item=>item.id);
        const selected=checked[order.id]||[];
        const fullyPaid=Number(order.outstanding_amount)<=0;
        return <article className="order-card" key={order.id}>
          <div style={{display:"flex",justifyContent:"space-between",gap:10,alignItems:"center"}}>
            <h3>Order #{order.id}</h3><span className="order-status">{order.status.replaceAll("_"," ")}</span>
          </div>
          <p className="order-meta">{role==="CUSTOMER"?order.shop_name||"Your shop":order.customer_email||"Customer"} · {order.order_number.slice(0,8)}</p>
          <div className="order-lines">{order.items.map(item=><div className="order-line" key={item.id}>
            {role==="SHOPKEEPER"&&order.status==="PROCESSING"?
              <label><input type="checkbox" checked={selected.includes(item.id)} onChange={e=>setChecked(v=>({...v,[order.id]:e.target.checked?[...selected,item.id]:selected.filter(id=>id!==item.id)}))}/><span>{item.product_name} · {item.quantity} {item.unit}</span></label>:
              <span>{item.product_name} · {item.quantity} {item.unit}</span>}
            <strong>₹{item.line_total}</strong>
          </div>)}</div>
          <div className="order-totals"><div>Order total <strong>₹{order.subtotal}</strong></div><div>Verified paid: ₹{order.verified_paid_total}</div><div>Outstanding: ₹{order.outstanding_amount}</div></div>
          {order.payments?.length>0&&<div>{order.payments.map(p=><div className="payment-row" key={p.id}><span>{p.method} · ₹{p.amount}{p.reference? ` · ${p.reference}`:""}</span><strong>{p.status}</strong></div>)}</div>}
          {role==="CUSTOMER"&&order.status==="PACKED"&&Number(order.outstanding_amount)>0&&<div className="order-payment-form">
            <input aria-label="Payment amount" type="number" min="0.01" max={order.outstanding_amount} step="0.01" placeholder={`Amount (max ₹${order.outstanding_amount})`} value={amount[order.id]||""} onChange={e=>setAmount(v=>({...v,[order.id]:e.target.value}))}/>
            <select aria-label="Payment method" value={method[order.id]||"UPI"} onChange={e=>setMethod(v=>({...v,[order.id]:e.target.value as "CASH"|"UPI"}))}><option value="UPI">UPI</option><option value="CASH">Cash</option></select>
            {(method[order.id]||"UPI")==="UPI"&&<input className="wide" placeholder="UPI transaction reference" value={reference[order.id]||""} onChange={e=>setReference(v=>({...v,[order.id]:e.target.value}))}/>}
            <button className="primary-button wide" type="button" disabled={busy||!amount[order.id]||Number(amount[order.id])<=0||((method[order.id]||"UPI")==="UPI"&&!reference[order.id]?.trim())} onClick={()=>void submitPayment(order)}><CreditCard size={15}/> Submit payment record</button>
          </div>}
          <div className="order-actions">
            {role==="SHOPKEEPER"&&order.status==="PENDING"&&<><button className="primary-button" disabled={busy} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/decision/`,{decision:"ACCEPT"})}>Accept order</button><button className="secondary-button" disabled={busy} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/decision/`,{decision:"REJECT"})}>Reject</button></>}
            {role==="SHOPKEEPER"&&order.status==="ACCEPTED"&&<button className="primary-button" disabled={busy} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/start-processing/`)}>Start processing</button>}
            {role==="CUSTOMER"&&order.status==="PENDING"&&<button className="secondary-button" disabled={busy} onClick={()=>void action(order.id,`/orders/${order.id}/cancel/`)}>Cancel order</button>}
            {role==="SHOPKEEPER"&&order.status==="PROCESSING"&&<button className="primary-button" disabled={busy||selected.length!==itemIds.length||itemIds.length===0} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/mark-packed/`,{checked_item_ids:selected})}><PackageCheck size={15}/> Mark packed</button>}
            {role==="SHOPKEEPER"&&order.status==="PACKED"&&order.payments.filter(p=>p.status==="PENDING").map(p=><span key={p.id} className="payment-decision"><button className="secondary-button" disabled={busy} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/payments/${p.id}/decision/`,{decision:"VERIFY"})}><CheckCircle2 size={15}/> Verify ₹{p.amount}</button><button className="secondary-button" disabled={busy} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/payments/${p.id}/decision/`,{decision:"REJECT",note:"Payment not confirmed"})}>Reject</button></span>)}
            {role==="SHOPKEEPER"&&order.status==="PACKED"&&<button className="primary-button" disabled={busy||!fullyPaid} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/handover/`)}><Truck size={15}/> Handover</button>}
            {role==="CUSTOMER"&&order.status==="HANDED_OVER"&&<button className="primary-button" disabled={busy} onClick={()=>void action(order.id,`/orders/${order.id}/parcel-received/`)}><ClipboardCheck size={15}/> Parcel received</button>}
            {role==="SHOPKEEPER"&&order.status==="PARCEL_RECEIVED"&&<button className="primary-button" disabled={busy||!fullyPaid} onClick={()=>void action(order.id,`/shops/me/orders/${order.id}/complete/`)}><CheckCircle2 size={15}/> Complete order</button>}
          </div>
        </article>;
      })}</div>}
  </section>;
}
