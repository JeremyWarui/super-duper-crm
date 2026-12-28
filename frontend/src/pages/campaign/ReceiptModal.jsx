import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { FormActions } from "@/components/ui/form-actions";
import { formatDate, formatKES } from "@/lib/format";
import { useBranding } from "@/theme/branding";

const PAID_BY = { stk: "M-Pesa", manual: "M-Pesa", cash: "Cash" };

// A paid contribution's receipt, to print; one given with an email was sent there too.
export default function ReceiptModal({ payment: p, onClose }) {
  const { siteName } = useBranding();
  const rows = [
    ["Received from", p.payer_name],
    ["Amount", formatKES(p.amount_kes)],
    ["Date", formatDate(p.paid_at)],
    ["Paid by", PAID_BY[p.method]],
    ["M-Pesa code", p.mpesa_code],
  ].filter(([, value]) => value);
  return (
    <Dialog title="Receipt" description={p.payer_email ? `Also emailed to ${p.payer_email}.` : undefined} onClose={onClose}>
      <div className="qr-print flex flex-col items-center gap-3 text-center">
        <div className="text-lead font-semibold">{siteName}</div>
        <div className="text-muted-foreground">Receipt {p.receipt_no}</div>
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-left">
          {rows.map(([label, value]) => (
            <div key={label} className="contents"><dt className="text-muted-foreground">{label}</dt><dd className="font-semibold">{value}</dd></div>
          ))}
        </dl>
        <p>Thank you for your contribution.</p>
      </div>
      <FormActions>
        <Button variant="quiet" onClick={() => window.print()}>Print</Button>
        <Button onClick={onClose}>Done</Button>
      </FormActions>
    </Dialog>
  );
}
