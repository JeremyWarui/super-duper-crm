import { useMobilizers } from "@/api/hooks";
import { isLead, perCounty as seenPerCounty, unitOf, useUnits, useWardOptions } from "./helpers";
import MobilizerForm from "./MobilizerForm";
import ManagerForm from "./ManagerForm";
import StaffForm from "./StaffForm";
import AreaPicker from "./AreaPicker";
import AssignMobilizerForm from "./AssignMobilizerForm";
import ScheduleEventForm from "./ScheduleEventForm";
import RecordForm from "./RecordForm";
import InviteForm from "./InviteForm";
import QrModal from "./QrModal";
import ShareModal from "./ShareModal";
import WebsiteEventForm from "./WebsiteEventForm";
import CampaignLinkModal from "./CampaignLinkModal";
import SchedulePaymentForm from "./SchedulePaymentForm";
import MarkPaidForm from "./MarkPaidForm";
import DeclinePaymentForm from "./DeclinePaymentForm";
import AssignForm from "./AssignForm";
import ReleaseForm from "./ReleaseForm";
import NotSentForm from "./NotSentForm";
import ContactForm from "./ContactForm";
import ImportContacts from "./ImportContacts";
import CashForm from "./CashForm";
import ReceiptModal from "./ReceiptModal";

// What just happened to an event, over the box that shares it.
const savedAs = (event, before) => (event.status === "cancelled" ? "Event cancelled" : before ? "Event updated" : "Event scheduled");

// The form a page asked for with onModal; nothing when none is open.
export default function CampaignModal({ modal, campaign, role, onModal, onClose }) {
  const campaignId = campaign.id;
  const perCounty = seenPerCounty(campaign, role);
  // A national seat seen whole lists its wards a county at a time, inside each form.
  const units = useUnits(modal?.type === "mobilizer" && !perCounty ? campaignId : undefined);
  const wardOptions = useWardOptions(modal?.type === "event" && !modal.event && !perCounty ? campaignId : undefined);
  const mobilizers = useMobilizers(campaignId);
  const { byCentre } = unitOf(campaign);
  return (
    <>
      {modal?.type === "mobilizer" && <MobilizerForm campaignId={campaignId} perCounty={perCounty} units={units} byCentre={byCentre} mobilizers={mobilizers.data || []} mobilizer={modal.mobilizer} onClose={onClose} />}
      {modal?.type === "manager" && <ManagerForm campaignId={campaignId} sitting={modal.sitting} onClose={onClose} />}
      {modal?.type === "staff" && <StaffForm campaignId={campaignId} role={modal.role} onClose={onClose} />}
      {modal?.type === "area" && <AreaPicker campaign={campaign} person={modal.person} onClose={onClose} />}
      {modal?.type === "assign" && <AssignMobilizerForm unit={modal.unit} holder={modal.holder} mobilizers={mobilizers.data || []} onClose={onClose} />}
      {modal?.type === "event" && <ScheduleEventForm event={modal.event} campaignId={campaignId} wardOptions={wardOptions} perCounty={perCounty} byCentre={byCentre} onScheduled={(event) => onModal({ type: "share", event, saved: savedAs(event, modal.event) })} onClose={onClose} />}
      {modal?.type === "share" && <ShareModal event={modal.event} saved={modal.saved} campaign={campaign} role={role} onClose={onClose} />}
      {modal?.type === "contact" && <ContactForm contact={modal.contact} byCentre={byCentre} onClose={onClose} />}
      {modal?.type === "import-contacts" && <ImportContacts campaignId={campaignId} byCentre={byCentre} onClose={onClose} />}
      {modal?.type === "cash" && <CashForm campaignId={campaignId} onSaved={(payment) => onModal({ type: "receipt", payment })} onClose={onClose} />}
      {modal?.type === "receipt" && <ReceiptModal payment={modal.payment} onClose={onClose} />}
      {modal?.type === "record" && <RecordForm event={modal.event} onClose={onClose} />}
      {modal?.type === "event-website" && <WebsiteEventForm event={modal.event} onClose={onClose} />}
      {modal?.type === "invite" && <InviteForm event={modal.event} onClose={onClose} />}
      {modal?.type === "payment-schedule" && <SchedulePaymentForm campaignId={campaignId} role={role} onClose={onClose} />}
      {modal?.type === "payment-paid" && <MarkPaidForm payment={modal.payment} onClose={onClose} />}
      {modal?.type === "payment-decline" && <DeclinePaymentForm payment={modal.payment} onClose={onClose} />}
      {modal?.type === "assign-work" && <AssignForm campaignId={campaignId} perCounty={perCounty} event={modal.event} member={modal.member} onClose={onClose} />}
      {modal?.type === "payment-release" && <ReleaseForm payments={modal.payments} onClose={onClose} />}
      {modal?.type === "payment-notsent" && <NotSentForm payment={modal.payment} onClose={onClose} />}
      {modal?.type === "link" && <CampaignLinkModal campaign={campaign} onClose={onClose} />}
      {modal?.type === "qr" && <QrModal event={modal.event} canClose={isLead(role)} onClose={onClose} />}
    </>
  );
}
