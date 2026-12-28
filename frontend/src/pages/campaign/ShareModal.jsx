// Send an event, or a post such as a TikTok: to WhatsApp, where the person taps send, or straight to
// the team as an announcement, which alerts their phones.
import { useState } from "react";
import { useSendAnnouncement } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { FormActions } from "@/components/ui/form-actions";
import { Field, Input, Textarea } from "@/components/ui/input";
import { formatDay, linkTo, plural } from "@/lib/format";
import { useClipboard } from "@/lib/useClipboard";
import { eventTime } from "@/pages/public/EventPage";
import { SENDERS } from "./Announcements";
import { whatsappLink } from "./ShareLink";

const DAY = { weekday: "long", day: "numeric", month: "long", year: "numeric" };

/** The event as a WhatsApp message; *asterisks* are WhatsApp's bold. */
function eventMessage(e) {
  const when = [formatDay(e.scheduled_date, DAY), eventTime(e.scheduled_date)].filter(Boolean).join(", ");
  const where = [e.venue, e.ward_name].filter(Boolean).join(", ");
  const name = e.title || e.ward_name;
  return [e.status === "cancelled" ? `❌ *Cancelled: ${name}*` : `📢 *${name}*`, when && `🗓 ${when}`, where && `📍 ${where}`].filter(Boolean).join("\n");
}

/** The event's page once it is on the website, else its sign-up link while that is open. */
function eventLink(e) {
  if (e.status === "cancelled") return "";
  if (e.published) return linkTo(`/events/${e.id}`);
  return e.signup_code && e.signups_open ? linkTo(`/join/${e.signup_code}`) : "";
}

/** The message as an announcement: its first line is the title, without WhatsApp's asterisks. */
function asAnnouncement(message, link) {
  const [title = "", ...rest] = message.replaceAll("*", "").split("\n").map((l) => l.trim()).filter(Boolean);
  return { title: title.slice(0, 120), body: [...rest, link.trim()].filter(Boolean).join("\n") || title };
}

export default function ShareModal({ event, saved, campaign, role, onClose }) {
  const alert = useSendAnnouncement(campaign.id);
  // A coordinator announces to one ward, so only with an event to take it from.
  const alerts = SENDERS.includes(role) && (role !== "coordinator" || event);
  const place = role === "coordinator" ? { ward: event?.ward } : {};
  const [message, setMessage] = useState(event ? eventMessage(event) : `📱 *New post from ${campaign.title}*\nWatch, like and share.`);
  const [link, setLink] = useState(event ? eventLink(event) : "");
  const { copied, copy } = useClipboard();
  const text = [message.trim(), link.trim()].filter(Boolean).join("\n\n");
  const ready = message.trim() && (event || link.trim());
  const sent = alert.data;
  return (
    <Dialog title={saved || (event ? "Share event" : "Share a post")} description="Pick the group in WhatsApp, then tap send. For a channel, copy the message and paste it there." onClose={onClose}>
      <Field label="Message"><Textarea rows={5} value={message} onChange={(e) => setMessage(e.target.value)} /></Field>
      <Field label={event ? "Link (optional)" : "Link"}>
        <Input type="url" value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://www.tiktok.com/…" />
      </Field>
      {copied === false && <p className="text-small text-muted-foreground">This browser blocked copying; select the message above instead.</p>}
      <ErrorText error={alert.error} />
      {sent && <p role="status" className="font-semibold">Sent to {plural(sent.announcement.recipients, "person", "people")}; {plural(sent.alerted, "phone")} alerted.</p>}
      <FormActions>
        <Button variant="quiet" onClick={onClose}>{saved ? "Not now" : "Close"}</Button>
        <Button variant="quiet" disabled={!ready} onClick={() => copy(text)}>{copied ? "Copied" : "Copy message"}</Button>
        {alerts && <Button variant="outline" loading={alert.isPending} disabled={!ready || alert.isPending || !!sent} onClick={() => alert.mutate({ ...asAnnouncement(message, link), ...place })}>{sent ? "Team alerted" : "Alert the team"}</Button>}
        {ready
          ? <Button asChild><a href={whatsappLink(text)} target="_blank" rel="noreferrer">Share on WhatsApp</a></Button>
          : <Button disabled>Share on WhatsApp</Button>}
      </FormActions>
    </Dialog>
  );
}
