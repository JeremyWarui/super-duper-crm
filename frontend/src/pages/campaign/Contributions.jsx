// Contributions from the campaign's website and the office; the candidate or the manager confirms each
// M-Pesa code a payer reported against the campaign's M-Pesa statement, and records cash.
import PaymentsInTable from "@/components/PaymentsInTable";
import { SlottedHeader } from "@/components/layout/AppPage";
import { Button } from "@/components/ui/button";

export default function Contributions({ campaign, onModal }) {
  const action = campaign.closed_at ? null : <Button onClick={() => onModal({ type: "cash" })}>Record cash</Button>;
  return (
    <>
      <SlottedHeader context="Money" title="Contributions" sub="Given on the website by M-Pesa, or in cash at the office. Confirm each code against your M-Pesa statement." actions={action} />
      <PaymentsInTable campaignId={campaign.id} onReceipt={(payment) => onModal({ type: "receipt", payment })} />
    </>
  );
}
