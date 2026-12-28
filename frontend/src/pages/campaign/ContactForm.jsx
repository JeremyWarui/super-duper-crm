import { useUpdateSupporter } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { FormActions } from "@/components/ui/form-actions";
import { Field, Input, NativeSelect, Textarea } from "@/components/ui/input";
import { FilterPills } from "@/components/ui/tabs";
import { useForm } from "@/lib/form";
import { SUPPORT_LEVELS } from "@/lib/labels";
import { useWorkspaceArea } from "./shell";

const FIELDS = ["full_name", "phone", "support_level", "ward", "notes"];

// Correct a contact: only what changed is sent. An MCA race has one ward, and its centre is picked on the list.
export default function ContactForm({ contact, byCentre, onClose }) {
  const save = useUpdateSupporter();
  const { wards } = useWorkspaceArea();
  const [form, setForm, set] = useForm(Object.fromEntries(FIELDS.map((k) => [k, contact[k] || ""])));
  const changed = Object.fromEntries(FIELDS.filter((k) => form[k] !== (contact[k] || "")).map((k) => [k, form[k]]));
  const ok = form.full_name.trim() && Object.keys(changed).length > 0;
  return (
    <Dialog title="Edit contact" onClose={onClose}>
      <Field label="Full name"><Input value={form.full_name} maxLength={150} onChange={set("full_name")} /></Field>
      <Field label="Phone"><Input type="tel" value={form.phone} maxLength={20} onChange={set("phone")} /></Field>
      <div className="flex flex-col gap-1.5">
        <span className="text-small font-semibold">Support</span>
        <FilterPills look="rounded" label="Support" className="grid grid-cols-3" options={SUPPORT_LEVELS} value={form.support_level} onChange={(support_level) => setForm({ ...form, support_level })} />
      </div>
      {!byCentre && wards.length > 1 && (
        <Field label="Ward">
          <NativeSelect value={form.ward} onChange={set("ward")}>
            {!contact.ward && <option value="">No ward yet</option>}
            {wards.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
          </NativeSelect>
        </Field>
      )}
      <Field label="Notes"><Textarea rows={3} value={form.notes} maxLength={2000} onChange={set("notes")} /></Field>
      <ErrorText error={save.error} />
      <FormActions>
        <Button variant="quiet" onClick={onClose}>Cancel</Button>
        <Button loading={save.isPending} disabled={!ok || save.isPending} onClick={() => save.mutate({ id: contact.id, ...changed }, { onSuccess: onClose })}>{save.isPending ? "Saving…" : "Save"}</Button>
      </FormActions>
    </Dialog>
  );
}
