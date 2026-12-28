import { useState } from "react";
import { useCentres, useScheduleEvent, useUpdateEvent } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/ui/confirm";
import { Dialog } from "@/components/ui/dialog";
import { ErrorText } from "@/components/ui/error-text";
import { FormActions } from "@/components/ui/form-actions";
import { Field, Input, NativeSelect } from "@/components/ui/input";
import { nairobiDate } from "@/lib/format";
import { eventTime } from "@/pages/public/EventPage";
import WardField from "./WardField";

// Schedule an event, or with `event` move, rename or cancel it. In an MCA race an event is held at one
// registration centre, which its sign-ups count toward.
export default function ScheduleEventForm({ event, campaignId, wardOptions, perCounty, byCentre, onScheduled, onClose }) {
  const add = useScheduleEvent();
  const change = useUpdateEvent();
  const schedule = event ? change : add;
  const [title, setTitle] = useState(event?.title || ""); const [venue, setVenue] = useState(event?.venue || "");
  const [date, setDate] = useState(event?.scheduled_date ? nairobiDate(new Date(event.scheduled_date)) : "");
  const [time, setTime] = useState(eventTime(event?.scheduled_date));
  const [picked, setWard] = useState(null);
  const ward = picked ?? (perCounty ? "" : wardOptions[0]?.id || "");
  const [centre, setCentre] = useState("");
  const centresQuery = useCentres(byCentre && !event ? ward : null);
  const centres = centresQuery.data || [];
  const details = { title: title.trim(), venue: venue.trim(), scheduled_date: time ? `${date}T${time}:00+03:00` : date };
  const save = () => (event
    ? change.mutate({ id: event.id, ...details }, { onSuccess: onScheduled })
    : add.mutate({ campaign: campaignId, ward, registration_centre: centre || null, ...details, status: "planned" }, { onSuccess: onScheduled }));
  const ok = title.trim() && (event || ward) && date && !centresQuery.isFetching && (event || !byCentre || !centres.length || centre);
  return (
    <Dialog title={event ? "Edit event" : "Schedule event"} description={event ? event.ward_name : "Attendance is recorded after it happens."} onClose={onClose}>
      <Field label="Event title"><Input value={title} onChange={(e) => setTitle(e.target.value)} /></Field>
      {!event && <WardField campaignId={campaignId} perCounty={perCounty} wardOptions={wardOptions} value={ward} onChange={(id) => { setWard(id); setCentre(""); }} />}
      {!event && byCentre && centres.length > 0 && (
        <Field label="Registration centre">
          <NativeSelect aria-label="Registration centre" value={centre} onChange={(e) => setCentre(e.target.value)}>
            <option value="">Pick the centre</option>
            {centres.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </NativeSelect>
        </Field>
      )}
      <Field label="Venue"><Input value={venue} onChange={(e) => setVenue(e.target.value)} /></Field>
      <Field label="Date"><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field>
      <Field label="Time (optional)"><Input type="time" value={time} onChange={(e) => setTime(e.target.value)} /></Field>
      <ErrorText error={schedule.isError && schedule.error} />
      <FormActions>
        {event && (
          <Confirm label="Cancel event" question="Cancel this event?" yes="Yes, cancel it" no="Keep it" className="mr-auto" pending={change.isPending}
            onConfirm={() => change.mutate({ id: event.id, status: "cancelled" }, { onSuccess: onScheduled })} />
        )}
        <Button variant="quiet" onClick={onClose}>{event ? "Close" : "Cancel"}</Button>
        <Button loading={schedule.isPending} disabled={!ok || schedule.isPending} onClick={save}>{schedule.isPending ? "Saving…" : event ? "Save changes" : "Schedule event"}</Button>
      </FormActions>
    </Dialog>
  );
}
