import { useState } from "react";
import { HotelCheckout, HotelVouchers, type Offer } from "./HotelCheckout";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../../../api/client";

import { BedDouble, Search } from "lucide-react";
import { Card } from "../../../components/ui/Card";
import { Button } from "../../../components/ui/Button";
import { Input } from "../../../components/ui/Input";

interface HotelOffers {
  currency: string;
  offers: Offer[];
}

export function SupplierHotelSearch({ tripId, limit, currency, travellers }: { tripId: string; limit: number; currency: string; travellers: number }) {
  const cache = useQueryClient();
  const [chosen, setChosen] = useState<Offer>();
  const saved = Number(localStorage.getItem("tg_hotel_budget"));
  const [budget, setBudget] = useState(Math.floor(Math.min(limit, saved > 0 ? saved : limit * 0.35)));
  const [search, setSearch] = useState<number | null>(null);
  const results = useQuery({
    queryKey: ["hotelbeds", tripId, search],
    enabled: search !== null,
    retry: false,
    queryFn: () => apiFetch<HotelOffers>(`/api/trips/${tripId}/hotelbeds/availability?budget=${search}`, { tripId }),
  });
  return <Card className="my-4 space-y-4">
    <h2 className="flex items-center gap-2 font-display text-xl font-bold"><BedDouble className="h-5 w-5 text-accent" aria-hidden />Hotelbeds sandbox availability</h2>
    <form className="flex flex-wrap items-end gap-3" onSubmit={event => {
      event.preventDefault(); setChosen(undefined);
      if (budget === search) void results.refetch();
      else setSearch(budget);
    }}>
      <Input label={`Full stay budget (${currency})`} className="max-w-48" type="number" required min={1} max={limit}
        value={budget || ""} onChange={event => { setChosen(undefined); setSearch(null); setBudget(Number(event.target.value)); }} />
      <Button type="submit" disabled={results.isFetching}><Search className="h-4 w-4" aria-hidden />Search sandbox hotels</Button>
    </form>
    <div aria-live="polite">{results.isFetching ? "Checking supplier rates…" : results.isError ? results.error.message
      : results.data?.offers.length === 0 ? "No qualifying sandbox rates for this stay and budget."
      : results.data?.offers.map((offer, index) => <p className="mt-2 rounded-lg border border-border bg-surface-muted/60 p-3 text-sm" key={index}>{offer.hotel} · {offer.room} · {offer.currency} {offer.total} for the stay · {offer.estimate === null ? "Exchange rate unavailable; budget unverified" : offer.currency !== results.data.currency ? `About ${results.data.currency} ${offer.estimate}` : "Within budget"} · {offer.taxes_included ? "Taxes included" : "Final taxes and fees unconfirmed"} <Button size="sm" variant="secondary" disabled={!offer.estimate || currency !== "INR"} onClick={()=>setChosen(offer)}>Select hotel</Button></p>)}</div>
    {chosen && <HotelCheckout key={chosen.signature} tripId={tripId} offer={chosen} count={travellers} onIssued={()=>{void cache.invalidateQueries({queryKey:["hotel-vouchers",tripId]});}}/>}
    <HotelVouchers tripId={tripId}/>
  </Card>;
}
