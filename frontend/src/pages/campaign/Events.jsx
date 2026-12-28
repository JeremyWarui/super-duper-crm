import { useState } from "react";
import { useEvents } from "@/api/hooks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FilterPills } from "@/components/ui/tabs";
import { formatNumber as fmt } from "@/lib/format";
import AttendanceCard from "./AttendanceCard";
import { eventDay } from "./helpers";
import { eventTime } from "@/pages/public/EventPage";
import { ErrorText } from "@/components/ui/error-text";
import { SlottedHeader } from "@/components/layout/AppPage";
import { LoadingText } from "@/components/ui/loading-text";
import DateTile from "@/components/DateTile";

const ASSIGNERS = ["candidate", "manager", "coordinator"];
const RECORDERS = ["candidate", "manager", "coordinator", "mobilizer"];
// Those who edit the website put an event on it.
const PUBLISHERS = ["candidate", "manager", "comms"];
const WHEN = { Upcoming: (e) => e.status === "planned", Past: (e) => e.status !== "planned" };
const dayOf = (e) => (e.scheduled_date ? new Date(e.scheduled_date) : null);

function Figure({ label, value }) {
  return (
    <div className="flex flex-col items-end">
      <span className="text-meta text-muted-foreground">{label}</span>
      <span className="text-[18px] font-extrabold tabular-nums">{value}</span>
    </div>
  );
}

function EventCard({ event: e, onRecord, onInvite, onQr, onAssign, onWebsite, onShare, onEdit }) {
  const done = e.status === "done";
  const cancelled = e.status === "cancelled";
  const day = dayOf(e);
  const rate = e.number_attended > 0 ? ` (${Math.round((e.signups / e.number_attended) * 100)}%)` : "";
  return (
    <article className="flex flex-wrap items-center gap-[18px] rounded-xl border border-line bg-card p-5">
      <DateTile date={day ? e.scheduled_date : null} />
      <div className="flex min-w-0 flex-[1_1_240px] flex-col gap-1">
        <span className="text-meta font-extrabold tracking-[0.08em] text-primary uppercase">{e.ward_name}</span>
        <h2 className="text-[18px] font-bold">{e.title}</h2>
        <span className="text-ui text-muted-foreground">{[e.venue || "No venue yet", eventTime(e.scheduled_date)].filter(Boolean).join(" · ")}</span>
      </div>
      <div className="flex flex-wrap items-center gap-5">
        {done ? (
          <>
            <Figure label="Reached" value={fmt(e.number_reached)} />
            <Figure label="Attended" value={fmt(e.number_attended)} />
            <Figure label="Turnout" value={`${e.turnout_pct}%`} />
          </>
        ) : null}
        <Figure label="Signed up" value={`${fmt(e.signups)}${rate}`} />
        <Badge tone={done ? "ok" : cancelled ? "stone" : "warn"}>{done ? "Done" : cancelled ? "Cancelled" : "Planned"}</Badge>
        {e.published && !cancelled ? <Badge tone="ok">On website</Badge> : null}
      </div>
      {!cancelled && (onRecord || onInvite || onQr || onAssign || onWebsite || onShare) && (
        <div className="flex w-full flex-wrap gap-2 border-t border-line-soft pt-3">
          {!done && onRecord && <Button size="sm" onClick={() => onRecord(e)}>Record</Button>}
          {!done && onEdit && <Button size="sm" variant="quiet" onClick={() => onEdit(e)} aria-label={`Edit ${e.title}`}>Edit</Button>}
          {onInvite && <Button size="sm" variant="quiet" onClick={() => onInvite(e)}>Invite</Button>}
          {onQr && e.signup_code && <Button size="sm" variant="quiet" onClick={() => onQr(e)}>{e.signups_open ? "Sign-up QR" : "Closed"}</Button>}
          {onAssign && <Button size="sm" variant="quiet" onClick={() => onAssign(e)} aria-label={`Assign ${e.title}`}>Assign</Button>}
          {onShare && !done && <Button size="sm" variant="quiet" onClick={() => onShare(e)} aria-label={`Share ${e.title}`}>Share</Button>}
          {onWebsite && !done && <Button size="sm" variant="quiet" onClick={() => onWebsite(e)} aria-label={`Website: ${e.title}`}>Website</Button>}
        </div>
      )}
    </article>
  );
}

// The field view: the event to count now, with the rest coming up below it.
function MyUpcoming({ rows, records, onQr }) {
  const [activeId, setActiveId] = useState(null);
  const active = rows.find((e) => e.id === activeId) || rows[0];
  if (!active) return <p className="text-muted-foreground">Nothing planned yet.</p>;
  const rest = rows.filter((e) => e !== active);
  return (
    <div className="flex max-w-[560px] flex-col gap-3.5">
      <section aria-label="Next event" className="flex flex-col gap-3.5 rounded-[18px] border border-line bg-card p-[18px]">
        <div className="flex flex-col gap-0.5">
          <span className="text-meta font-bold tracking-[0.08em] text-primary uppercase">{eventDay(active)}</span>
          <h2 className="text-[19px] font-bold">{active.title}</h2>
          <span className="text-ui text-muted-foreground">{[active.venue, active.ward_name].filter(Boolean).join(" · ") || "No venue yet"}</span>
        </div>
        {records && <AttendanceCard key={active.id} event={active} />}
        {records && active.signup_code && <Button size="sm" variant="quiet" className="self-start" onClick={() => onQr(active)}>{active.signups_open ? "Sign-up QR" : "Closed"}</Button>}
      </section>
      {rest.length > 0 && (
        <section aria-label="Coming up" className="flex flex-col gap-1 rounded-[18px] border border-line bg-card p-[18px]">
          <h2 className="text-[16px] font-bold">Coming up</h2>
          <ul className="flex flex-col">
            {rest.map((e) => (
              <li key={e.id} className="flex items-center justify-between gap-3 border-t border-line-soft py-2 first:border-t-0">
                <span className="min-w-0"><span className="block font-semibold">{e.title}</span><span className="text-small text-muted-foreground">{eventDay(e)}</span></span>
                {records && (
                  <span className="flex flex-none flex-wrap justify-end gap-2">
                    {e.signup_code && <Button size="sm" variant="quiet" aria-label={`Sign-up QR for ${e.title}`} onClick={() => onQr(e)}>{e.signups_open ? "Sign-up QR" : "Closed"}</Button>}
                    <Button size="sm" variant="quiet" aria-label={`Count ${e.title}`} onClick={() => { setActiveId(e.id); window.scrollTo?.({ top: 0 }); }}>Count</Button>
                  </span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

// Rallies and meetings: what is coming up, and what each past one reached and signed up.
export default function Events({ campaign, role, onModal, mine }) {
  const events = useEvents(campaign.id);
  const [when, setWhen] = useState("Upcoming");
  const acts = RECORDERS.includes(role);
  const rows = (events.data || []).filter(WHEN[when]).sort((a, b) => {
    const [x, y] = [dayOf(a)?.getTime() ?? Infinity, dayOf(b)?.getTime() ?? Infinity];
    return when === "Upcoming" ? x - y : y - x;
  });
  const shares = !mine && (acts || PUBLISHERS.includes(role));
  const actions = shares ? (
    <>
      <Button variant="quiet" onClick={() => onModal({ type: "share" })}>Share a post</Button>
      {acts && <Button onClick={() => onModal({ type: "event" })}>Schedule event</Button>}
    </>
  ) : acts ? <Button onClick={() => onModal({ type: "event" })}>Schedule event</Button> : null;
  return (
    <>
      <SlottedHeader context={mine ? "My work" : "Field"} title={mine ? "My events" : "Events"} sub="Rallies and meetings, with mobilization counts." actions={actions} />
      <FilterPills label="When" options={Object.keys(WHEN)} value={when} onChange={setWhen} />
      {events.isLoading && <LoadingText />}
      <ErrorText error={events.error} />
      {events.data && mine && when === "Upcoming" && <MyUpcoming rows={rows} records={acts} onQr={(ev) => onModal({ type: "qr", event: ev })} />}
      {events.data && !(mine && when === "Upcoming") && (
        <section aria-label="Event list" className="flex flex-col gap-3">
          {rows.map((e) => (
            <EventCard key={e.id} event={e}
              onRecord={acts ? (ev) => onModal({ type: "record", event: ev }) : undefined}
              onEdit={acts ? (ev) => onModal({ type: "event", event: ev }) : undefined}
              onInvite={acts ? (ev) => onModal({ type: "invite", event: ev }) : undefined}
              onQr={acts ? (ev) => onModal({ type: "qr", event: ev }) : undefined}
              onAssign={ASSIGNERS.includes(role) && !mine ? (ev) => onModal({ type: "assign-work", event: ev }) : undefined}
              onShare={shares ? (ev) => onModal({ type: "share", event: ev }) : undefined}
              onWebsite={PUBLISHERS.includes(role) && !mine ? (ev) => onModal({ type: "event-website", event: ev }) : undefined} />
          ))}
          {rows.length === 0 && <p className="text-muted-foreground">{when === "Upcoming" ? "Nothing planned yet." : "No past events yet."}</p>}
        </section>
      )}
    </>
  );
}
