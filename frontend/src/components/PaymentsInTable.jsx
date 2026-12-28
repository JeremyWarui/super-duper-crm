// Money paid in, newest first: a code a payer reported is confirmed against the M-Pesa statement or
// rejected with a reason, and each paid one has a receipt.
import { useState } from "react";
import { exportPaymentsIn, rowsOf, useDecidePaymentIn, usePaymentsInPages, usePaymentsInTotals } from "@/api/hooks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ReasonForm } from "@/components/ui/confirm";
import { ErrorText } from "@/components/ui/error-text";
import { Input } from "@/components/ui/input";
import { LoadMore } from "@/components/ui/load-more";
import { StatTiles } from "@/components/ui/stat-tiles";
import { EmptyRow, Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { FilterPills } from "@/components/ui/tabs";
import { formatDay, formatKES, formatNumber } from "@/lib/format";
import { useDebounced } from "@/lib/useDebounced";

const LABEL = { pending: "Waiting for the phone", paid: "Paid", to_confirm: "To confirm", failed: "Failed", rejected: "Rejected" };
const TONE = { pending: "stone", paid: "ok", to_confirm: "warn", failed: "bad", rejected: "bad" };
const FILTERS = { "To confirm": "to_confirm", Paid: "paid", All: "" };

/** The campaign's list; `onReceipt` opens a paid row's receipt. */
export default function PaymentsInTable({ campaignId, onReceipt }) {
  const [view, setView] = useState("To confirm");
  const [search, setSearch] = useState("");
  const q = useDebounced(search.trim(), 300);
  const status = FILTERS[view];
  const list = usePaymentsInPages(campaignId, { status, q });
  const totals = usePaymentsInTotals(campaignId, q).data;
  const decide = useDecidePaymentIn(campaignId);
  const [rejecting, setRejecting] = useState(null);
  const [reason, setReason] = useState("");
  const [failed, setFailed] = useState(null);
  const rows = rowsOf(list.data);
  return (
    <>
      {totals && (
        <StatTiles min={150} tiles={[
          ["Received", formatKES(totals.paid_kes), `${formatNumber(totals.paid)} paid`],
          ["To confirm", formatKES(totals.to_confirm_kes), `${formatNumber(totals.to_confirm)} waiting`],
        ]} />
      )}
      <Card variant="outline" className="min-w-0 gap-3" role="region" aria-label="Payments in">
        <div className="flex flex-wrap items-center gap-3">
          <FilterPills label="Show" options={Object.keys(FILTERS)} value={view} onChange={setView} />
          <Input type="search" aria-label="Search contributions" placeholder="Name, phone or code" value={search} onChange={(e) => setSearch(e.target.value)} className="max-w-xs" />
          <Button size="sm" variant="quiet" className="ml-auto" onClick={() => { setFailed(null); exportPaymentsIn(campaignId).catch(setFailed); }}>Export CSV</Button>
        </div>
        <ErrorText error={list.error || failed} />
        <ErrorText error={decide.error} />
        <Table stack minWidth={720}>
          <THead><TR><TH>Date</TH><TH>Payer</TH><TH align="right">Amount</TH><TH>M-Pesa code</TH><TH>Status</TH><TH srOnly>Actions</TH></TR></THead>
          <TBody>
            {rows.map((r) => (
              <TR key={r.id}>
                <TD>{formatDay(r.created_at, { day: "numeric", month: "short" })}</TD>
                <TD><div className="font-semibold">{r.payer_name}</div><div className="text-small text-muted-foreground">{r.payer_phone}</div></TD>
                <TD align="right" className="tabular-nums">{formatKES(r.amount_kes)}</TD>
                <TD className="font-mono">{r.method === "cash" ? "Cash" : r.mpesa_code || "—"}</TD>
                <TD><Badge tone={TONE[r.status]}>{LABEL[r.status]}</Badge>{r.reason ? <div className="text-small text-muted-foreground">{r.reason}</div> : null}</TD>
                <TD align="right">
                  {r.status === "to_confirm" && rejecting !== r.id ? (
                    <span className="inline-flex flex-wrap justify-end gap-2">
                      <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate({ id: r.id })} aria-label={`Confirm ${r.mpesa_code}`}>Confirm</Button>
                      <Button size="sm" variant="quiet" onClick={() => { setReason(""); setRejecting(r.id); }} aria-label={`Reject ${r.mpesa_code}`}>Reject</Button>
                    </span>
                  ) : null}
                  {r.status === "paid" ? <Button size="sm" variant="quiet" onClick={() => onReceipt(r)} aria-label={`Receipt for ${r.payer_name}`}>Receipt</Button> : null}
                  {rejecting === r.id ? (
                    <ReasonForm label={`Why reject ${r.mpesa_code}`} placeholder="Not on the statement" value={reason} onChange={setReason} yes="Reject" no="Keep"
                      busy={decide.isPending} onNo={() => setRejecting(null)}
                      onYes={() => decide.mutate({ id: r.id, reason: reason.trim() }, { onSuccess: () => setRejecting(null) })} />
                  ) : null}
                </TD>
              </TR>
            ))}
            {!list.isLoading && rows.length === 0 ? <EmptyRow>Nothing here.</EmptyRow> : null}
          </TBody>
        </Table>
        <LoadMore shown={rows.length} total={totals?.[status || "all"]} noun="contributions" hasMore={!!list.hasNextPage} loading={list.isFetchingNextPage} onMore={() => list.fetchNextPage()} />
      </Card>
    </>
  );
}
