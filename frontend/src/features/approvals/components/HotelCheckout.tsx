import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../../../api/client";
import { Button } from "../../../components/ui/Button";
import { Input } from "../../../components/ui/Input";

export interface Offer {
  hotel: string; room: string; total: string; currency: string; estimate: string | null;
  taxes_included: boolean; selection: Record<string, unknown>; signature: string;
}
interface Quote {
  id: string; hash: string; amount: number; hotel: string; room: string; arrival: string; departure: string;
  comments: string; currency: string; policies: {from: string; amount: string}[];
}
interface Voucher {reference: string; hotel: string; room: string; arrival: string; departure: string; amount: number}
interface Order { mode: string; key_id: string; order_id: string; amount_paise: number; currency: string; payment_attempt_id: string }
type Callback = {razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string};
type Options = {key: string; order_id: string; amount: number; currency: string; name: string;
  prefill: {name: string}; handler: (payment: Callback) => void; modal: {ondismiss: () => void}};
declare global { interface Window { Razorpay?: new (options: Options) => {open(): void} } }

async function checkoutScript() {
  if (window.Razorpay) return;
  await new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Razorpay Checkout could not load."));
    document.head.appendChild(script);
  });
}

export function HotelVouchers({tripId}: {tripId: string}) {
  const tickets = useQuery({queryKey: ["hotel-vouchers", tripId],
    queryFn: () => apiFetch<Voucher[]>(`/api/trips/${tripId}/hotelbeds/vouchers`, {tripId})});
  return <>{tickets.data?.map(v => <article className="rounded-lg border border-accent bg-surface p-4" key={v.reference}>
    <h3 className="font-bold">Hotelbeds test voucher · {v.reference}</h3>
    <p>{v.hotel} · {v.room}</p><p>{v.arrival} to {v.departure} · ₹{(v.amount / 100).toLocaleString("en-IN")}</p>
  </article>)}</>;
}

export function HotelCheckout({tripId, offer, count, onIssued}: {
  tripId: string; offer: Offer; count: number; onIssued: () => void;
}) {
  const [guests, setGuests] = useState(Array.from({length: count}, () => ({name:"", surname:""})));
  const [quote, setQuote] = useState<Quote>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [paid, setPaid] = useState(false);
  const base = `/api/trips/${tripId}`;
  const post = <T,>(path: string, data: unknown) => apiFetch<T>(base + path, {tripId, method:"POST", body:JSON.stringify(data)});
  async function prepare() {
    setBusy(true); setMessage("");
    try { setQuote(await post<Quote>("/hotelbeds/quote", {selection:offer.selection, signature:offer.signature, guests})); }
    catch (err) { setMessage((err as Error).message); }
    finally { setBusy(false); }
  }
  async function approve() {
    const holder = guests[0];
    if (!quote || !holder) return;
    setBusy(true); setMessage("");
    try {
      await checkoutScript();
      const proposal = `/booking/proposals/${quote.id}`;
      await post(proposal + "/authorize", {proposal_hash:quote.hash, user_authorization_ref:"hotel-checkout", idempotency_key:quote.id});
      const order = await post<Order>(proposal + "/payments/razorpay/order", {idempotency_key:quote.id});
      if (order.mode !== "test" || !order.key_id.startsWith("rzp_test_") || !window.Razorpay) throw new Error("Test checkout unavailable.");
      new window.Razorpay({key:order.key_id, order_id:order.order_id, amount:order.amount_paise, currency:order.currency,
        name:"Travel-Genie sandbox", prefill:{name:holder.name + " " + holder.surname},
        modal:{ondismiss:()=>setBusy(false)}, handler:async payment => {
          setPaid(true); setMessage("Verifying payment and requesting your supplier voucher…");
          try {
            await post("/booking/payments/razorpay/verify", {...payment, payment_attempt_id:order.payment_attempt_id});
            await post(`/hotelbeds/${quote.id}/confirm`, {});
            setMessage("Hotelbeds confirmed your test reservation."); onIssued();
          } catch(err) { setMessage((err as Error).message); }
          finally { setBusy(false); }
        }}).open();
    } catch(err) { setMessage((err as Error).message); setBusy(false); }
  }
  return <section className="space-y-3 rounded-lg border border-border p-4">
    <h3 className="font-semibold">{offer.hotel} · {offer.room}</h3>
    {!quote ? <form className="space-y-3" onSubmit={e=>{e.preventDefault(); void prepare();}}>
      {guests.map((guest,i)=><div className="grid gap-2 sm:grid-cols-2" key={i}>
        {(["name","surname"] as const).map(field=><Input key={field} required maxLength={50}
          label={`Guest ${i+1} ${field === "name" ? "given name" : "surname"}`} value={guest[field]}
          onChange={e=>setGuests(guests.map((g,j)=>i===j?{...g,[field]:e.target.value}:g))}/>)}
      </div>)}
      <Button disabled={busy} type="submit">Check room rate</Button>
    </form> : <div className="space-y-2"><p>{quote.arrival} to {quote.departure} · {count} guests</p>
      <p>{quote.comments}</p>{quote.policies.map((p,i)=><p key={i}>Cancellation from {p.from} · {quote.currency} {p.amount}</p>)}
      <Button disabled={busy || paid} onClick={approve}>Approve and test-pay ₹{(quote.amount/100).toLocaleString("en-IN")}</Button>
    </div>}
    <p role="status">{message}</p>
  </section>;
}
