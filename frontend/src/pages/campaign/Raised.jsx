// What the website's questions are about, counted by topic or by ward.
import { useState } from "react";
import { useWeekly } from "@/api/hooks";
import { Card, CardTitle } from "@/components/ui/card";
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table";
import { FilterPills } from "@/components/ui/tabs";
import { formatNumber as fmt } from "@/lib/format";
import { TOPIC_LABEL } from "@/lib/labels";

const topicOf = (r) => TOPIC_LABEL[r.topic];
const wardOf = (r) => r.ward_name || "No ward given";
const VIEWS = { "By topic": [topicOf, wardOf, "Topic", "Most from"], "By ward": [wardOf, topicOf, "Ward", "Raised most"] };
const SHOWN = 15;

/** The counts added up under each name `of` gives, biggest first: [name, count, rows]. */
function tally(rows, of) {
  const groups = new Map();
  for (const r of rows) groups.set(of(r), [...(groups.get(of(r)) || []), r]);
  return [...groups].map(([name, its]) => [name, its.reduce((n, r) => n + r.count, 0), its]).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}

/** The three biggest, as "Water 5, Roads 2". */
const top = (rows, of) => tally(rows, of).slice(0, 3).map(([name, n]) => `${name} ${fmt(n)}`).join(", ");

export const topTopics = (rows) => top(rows, topicOf);

export default function Raised({ campaign }) {
  const [view, setView] = useState("By topic");
  const rows = useWeekly(campaign.id).data?.raised;
  if (!rows) return null;
  const [by, other, heading, most] = VIEWS[view];
  const groups = tally(rows, by);
  return (
    <Card variant="outline" className="min-w-0 gap-3" role="region" aria-labelledby="raised-h">
      <CardTitle id="raised-h">What people raise</CardTitle>
      {rows.length === 0 ? <p className="text-muted-foreground">No questions from the website yet.</p> : (
        <>
          <FilterPills label="Count" options={Object.keys(VIEWS)} value={view} onChange={setView} />
          <Table minWidth={300}>
            <THead><TR><TH>{heading}</TH><TH align="right">Questions</TH><TH>{most}</TH></TR></THead>
            <TBody>
              {groups.slice(0, SHOWN).map(([name, count, its]) => (
                <TR key={name}><TD className="font-semibold">{name}</TD><TD numeric>{fmt(count)}</TD><TD className="text-ui text-muted-foreground">{top(its, other)}</TD></TR>
              ))}
            </TBody>
          </Table>
          {groups.length > SHOWN && <p className="text-small text-muted-foreground">The {SHOWN} with the most, of {fmt(groups.length)}.</p>}
        </>
      )}
    </Card>
  );
}
