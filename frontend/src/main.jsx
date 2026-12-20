import React from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const AUTH = import.meta.env.VITE_AUTH_API || "http://localhost:8001";
const PRODUCTS = import.meta.env.VITE_PRODUCT_API || "http://localhost:8002";
const ORDERS = import.meta.env.VITE_ORDER_API || "http://localhost:8003";

function App() {
  const [email,setEmail]=React.useState("dev@example.com");
  const [password,setPassword]=React.useState("ChangeMe123!");
  const [token,setToken]=React.useState("");
  const [products,setProducts]=React.useState([]);
  const [message,setMessage]=React.useState("Register or sign in to start.");
  const [busy,setBusy]=React.useState(false);
  async function request(url,options={}) {
    const r=await fetch(url,{...options,headers:{"Content-Type":"application/json",...(token?{Authorization:`Bearer ${token}`} : {}),...(options.headers||{})}});
    const body=await r.json().catch(()=>({}));
    if(!r.ok) throw new Error(body.detail||`Request failed (${r.status})`);
    return body;
  }
  async function auth(path) {
    setBusy(true);
    try {
      const result=await request(`${AUTH}/auth/${path}`,{method:"POST",body:JSON.stringify({email,password})});
      if(result.access_token){setToken(result.access_token);setMessage(`Signed in as ${result.user.email}`);}
      else setMessage(`Account created for ${result.email}. Now sign in.`);
    } catch(e){setMessage(e.message)} finally{setBusy(false)}
  }
  async function loadProducts(){
    setBusy(true);
    try{setProducts(await request(`${PRODUCTS}/products`));setMessage("Catalogue loaded.");}
    catch(e){setMessage(e.message)}finally{setBusy(false)}
  }
  async function buy(p){
    setBusy(true);
    try{const result=await request(`${ORDERS}/orders`,{method:"POST",body:JSON.stringify({items:[{product_id:p.id,quantity:1}]})});setMessage(`Order #${result.id}: ${result.status} — ${result.total.toFixed(2)}`);}
    catch(e){setMessage(e.message)}finally{setBusy(false)}
  }
  return <main>
    <header><div className="brand">☁ CloudMart</div><span>Enterprise commerce demo</span></header>
    <section className="hero"><p className="eyebrow">MICROSERVICES • AWS EKS LAB</p><h1>Commerce, built<br/>for scale.</h1><p>Four independent services. Isolated data. Secure APIs. Event-driven payments.</p></section>
    <section className="panel">
      <h2>Account</h2><div className="auth">
        <input value={email} onChange={e=>setEmail(e.target.value)} placeholder="Email"/>
        <input type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="Password"/>
        <button disabled={busy} onClick={()=>auth("register")}>Register</button>
        <button className="secondary" disabled={busy} onClick={()=>auth("login")}>Sign in</button>
      </div>
      <p className="status">{message}</p>
    </section>
    <section className="panel">
      <div className="section-head"><h2>Product catalogue</h2><button onClick={loadProducts} disabled={busy}>Load products</button></div>
      <div className="products">{products.map(p=><article key={p.id}><div className="product-icon">▦</div><h3>{p.name}</h3><p>{p.description}</p><strong>${p.price.toFixed(2)}</strong><small>{p.stock} in stock</small><button disabled={!token||busy||p.stock<1} onClick={()=>buy(p)}>Place order</button></article>)}</div>
      {!products.length&&<p className="muted">Load the catalogue to see available products.</p>}
    </section>
    <footer>CloudMart • Built as an EKS platform engineering interview project</footer>
  </main>
}
createRoot(document.getElementById("root")).render(<App/>);
