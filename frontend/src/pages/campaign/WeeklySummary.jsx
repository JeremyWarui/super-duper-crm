// The last 7 days beside the 7 before, and the same as a message for the candidate.
import { useWeekly } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { ErrorText } from "@/components/ui/error-text";
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table";
import { formatDate, formatKES, formatNumber as fmt } from "@/lib/format";
import { useClipboard } from "@/lib/useClipboard";
import { topTopics } from "./Raised";
import { whatsappLink } from "./ShareLink";

const ROWS = [
  ["contacts", "New contacts", fmt],
  ["volunteers", "New volunteers", fmt],
  ["messages", "Messages from the public", fmt],
  ["events", "Events held", fmt],
  ["attended", "People at events", fmt],
  ["contributions_kes", "Contributions", formatKES],
  ["payouts_kes", "Paid to the team", formatKES],
];

/** The week as a WhatsApp message; *asterisks* are WhatsApp's bold. */
const messageOf = (campaign, week, strategy) => [
  `*${campaign.title}: week to ${formatDate(new Date().toISOString())}*`,
  `Supporters: ${fmt(strategy.committed)} of ${fmt(strategy.win_number)} (${strategy.progress_pct}%)`,
  ...ROWS.map(([key, label, show]) => `${label}: ${show(week.this_week[key])} (last week ${show(week.last_week[key])})`),
  `Waiting in the inbox: ${fmt(week.inbox_open)}`,
  ...(week.raised.length ? [`Raised most so far: ${topTopics(week.raised)}`] : []),
].join("\n");

export default function WeeklySummary({ campaign, strategy }) {
  const { data: week, error } = useWeekly(campaign.id);
  const { copied, copy } = useClipboard();
  if (!week) return <ErrorText error={error} />;
  const message = messageOf(campaign, week, strategy);
  return (
    <Card variant="outline" className="min-w-0 gap-3" role="region" aria-labelledby="week-h">
      <CardTitle id="week-h">This week</CardTitle>
      <Table minWidth={300}>
        <THead><TR><TH srOnly>Figure</TH><TH align="right">Last 7 days</TH><TH align="right">Week before</TH></TR></THead>
        <TBody>
          {ROWS.map(([key, label, show]) => (
            <TR key={key}><TD>{label}</TD><TD numeric className="font-semibold">{show(week.this_week[key])}</TD><TD numeric className="text-muted-foreground">{show(week.last_week[key])}</TD></TR>
          ))}
        </TBody>
      </Table>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="quiet" onClick={() => copy(message)}>{copied ? "Copied" : "Copy summary"}</Button>
        <Button asChild size="sm" variant="outline"><a href={whatsappLink(message)} target="_blank" rel="noreferrer">Share on WhatsApp</a></Button>
      </div>
    </Card>
  );
}
