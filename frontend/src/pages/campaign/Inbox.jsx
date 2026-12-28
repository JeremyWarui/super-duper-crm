// What the public sent: questions from the website, volunteers and replies to texts. The leads give each
// to someone on the team, who answers by phone, WhatsApp or email and marks it answered.
import { useState } from "react";
import { rowsOf, useDeleteInbox, useInboxPages, useTeam, useUpdateInbox } from "@/api/hooks";
import EraseButton from "@/components/EraseButton";
import { SlottedHeader } from "@/components/layout/AppPage";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorText } from "@/components/ui/error-text";
import { Field, FilterSelect, Textarea } from "@/components/ui/input";
import { LoadMore } from "@/components/ui/load-more";
import { LoadingText } from "@/components/ui/loading-text";
import { FilterPills } from "@/components/ui/tabs";
import { formatDateTime } from "@/lib/format";
import { TOPIC_LABEL } from "@/lib/labels";
import { isLead, NAV } from "./helpers";

const KIND = { question: ["Question", "info"], volunteer: ["Volunteer", "ok"], text: ["Text reply", "stone"] };
const VIEWS = { "To answer": "open", Answered: "done" };
// Whoever has the page in their menu can be given a message.
const ANSWERS = Object.keys(NAV).filter((role) => NAV[role].some((g) => g.items.some(([key]) => key === "inbox")));

/** Ways to reach whoever wrote: call or WhatsApp a phone, or email an address. */
function Reach({ contact }) {
  if (!contact) return null;
  const ways = contact.includes("@")
    ? [["Email", `mailto:${contact}`]]
    : [["Call", `tel:${contact}`], ["WhatsApp", `https://wa.me/${contact.replace("+", "")}`]];
  return ways.map(([label, href]) => (
    <Button key={label} asChild size="sm" variant="quiet"><a href={href} target={label === "WhatsApp" ? "_blank" : undefined} rel="noreferrer">{label}</a></Button>
  ));
}

function Item({ campaign, item, lead, people }) {
  const save = useUpdateInbox(campaign.id);
  const remove = useDeleteInbox(campaign.id);
  const [note, setNote] = useState(item.note);
  const [label, tone] = KIND[item.kind];
  const done = item.status === "done";
  const change = (body) => save.mutate({ id: item.id, ...body });
  return (
    <li className="flex flex-col gap-3 rounded-photo border border-line-soft bg-white p-4">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-bold">{item.name || item.contact}</span>
        <Badge tone={tone}>{label}</Badge>
        {item.topic && <Badge tone="stone">{TOPIC_LABEL[item.topic]}</Badge>}
        {item.ward_name && <span className="text-ui text-muted-foreground">{item.ward_name}</span>}
        <span className="ml-auto text-small text-muted-foreground">{formatDateTime(item.created_at)}</span>
      </div>
      <p className="whitespace-pre-line break-words">{item.body}</p>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-ui text-muted-foreground">{item.contact}</span>
        <Reach contact={item.contact} />
      </div>
      {!campaign.closed_at && (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            {lead && <FilterSelect labelled label="Who answers" blank="Nobody yet" value={item.owner || ""} options={people} disabled={save.isPending} onChange={(owner) => change({ owner: owner || null })} />}
            <Field label="Note"><Textarea rows={2} className="min-h-11" value={note} maxLength={2000} onChange={(e) => setNote(e.target.value)} /></Field>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant={done ? "quiet" : undefined} disabled={save.isPending} onClick={() => change({ note, status: done ? "open" : "done" })}>{done ? "Reopen" : "Mark answered"}</Button>
            {note !== item.note && <Button size="sm" variant="quiet" disabled={save.isPending} onClick={() => change({ note })}>Save note</Button>}
            {lead && <EraseButton name={item.name || item.contact} pending={remove.isPending} onErase={(close) => remove.mutate(item.id, { onSuccess: close })} />}
          </div>
        </>
      )}
      <ErrorText error={save.error || remove.error} className="text-small" />
    </li>
  );
}

export default function InboxPage({ campaign, role }) {
  const lead = isLead(role);
  const [view, setView] = useState("To answer");
  const pages = useInboxPages(campaign.id, VIEWS[view]);
  const team = useTeam(lead ? campaign.id : undefined);
  const people = (team.data || []).filter((m) => ANSWERS.includes(m.role)).map((m) => ({ id: m.id, name: m.full_name || m.username }));
  const rows = rowsOf(pages.data);
  return (
    <>
      <SlottedHeader context="Reach out" title="Public inbox" sub={lead ? "Questions from the website, volunteers and replies to your texts." : "What the campaign has asked you to answer."} />
      <Card variant="outline" className="min-w-0 gap-3" role="region" aria-label="Messages">
        <FilterPills label="Show" options={Object.keys(VIEWS)} value={view} onChange={setView} />
        {pages.isLoading && <LoadingText />}
        <ErrorText error={pages.error} />
        <ul className="m-0 flex list-none flex-col gap-3 p-0">
          {rows.map((item) => <Item key={item.id} campaign={campaign} item={item} lead={lead} people={people} />)}
        </ul>
        {pages.data && rows.length === 0 && <p className="text-muted-foreground">{view === "To answer" ? "Nothing waits for an answer." : "Nothing answered yet."}</p>}
        <LoadMore shown={rows.length} noun={rows.length === 1 ? "message" : "messages"} hasMore={!!pages.hasNextPage} loading={pages.isFetchingNextPage} onMore={() => pages.fetchNextPage()} />
      </Card>
    </>
  );
}
