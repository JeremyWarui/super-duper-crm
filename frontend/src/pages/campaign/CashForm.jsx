import { useRecordCash } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { FormActions } from "@/components/ui/form-actions";
import { Field, Input } from "@/components/ui/input";
import { useForm } from "@/lib/form";

// Cash handed in at the office; saving it opens its receipt.
export default function CashForm({ campaignId, onSaved, onClose }) {
  const save = useRecordCash(campaignId);
  const [form, , set] = useForm({ amount_kes: "", name: "", phone: "", email: "" });
  const ok = Number(form.amount_kes) >= 10 && form.name.trim().length >= 2;
  const submit = () => save.mutate(
    { amount_kes: Number(form.amount_kes), name: form.name.trim(), phone: form.phone.trim(), email: form.email.trim() },
    { onSuccess: onSaved },
  );
  return (
    <Dialog title="Record cash" onClose={onClose}>
      <Field label="Amount (KES)"><Input type="number" min={10} inputMode="numeric" value={form.amount_kes} onChange={set("amount_kes")} /></Field>
      <Field label="Who gave it"><Input value={form.name} maxLength={150} onChange={set("name")} /></Field>
      <Field label="Phone (optional)"><Input type="tel" value={form.phone} onChange={set("phone")} /></Field>
      <Field label="Email for the receipt (optional)"><Input type="email" value={form.email} onChange={set("email")} /></Field>
      <ErrorText error={save.error} />
      <FormActions>
        <Button variant="quiet" onClick={onClose}>Cancel</Button>
        <Button loading={save.isPending} disabled={!ok || save.isPending} onClick={submit}>{save.isPending ? "Saving…" : "Save"}</Button>
      </FormActions>
    </Dialog>
  );
}
