import { useState } from "react";
import { useImportContacts } from "@/api/hooks";
import ImportCard from "@/components/ImportCard";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { FormActions } from "@/components/ui/form-actions";
import { Check } from "@/components/ui/input";

// A spreadsheet of contacts the campaign already has, saved as CSV.
export default function ImportContacts({ campaignId, byCentre, onClose }) {
  const [agreed, setAgreed] = useState(false);
  return (
    <Dialog title="Import contacts" onClose={onClose} className="w-[min(760px,calc(100vw-32px))]">
      <ImportCard title="Contacts" columns={`name, phone, ward${byCentre ? ", centre" : ""}; optional: support, sms, notes`}
        note="Support is supporter, undecided or opposed. Put yes under sms only for people who agreed to texts. Numbers already on the list are skipped, and nobody is texted."
        run={useImportContacts()} fields={{ campaign: campaignId, consent_given: agreed }} ready={agreed}>
        <Check checked={agreed} onChange={(e) => setAgreed(e.target.checked)}>Everyone in this file agreed to the campaign keeping their name and phone number.</Check>
      </ImportCard>
      <FormActions><Button variant="quiet" onClick={onClose}>Close</Button></FormActions>
    </Dialog>
  );
}
