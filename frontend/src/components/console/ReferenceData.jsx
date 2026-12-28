// The console's reference data: boundary and voter register files, checked before they apply.
import { useImportRuns, useRunImport } from "@/api/hooks";
import ImportCard from "@/components/ImportCard";
import { Card, CardTitle } from "@/components/ui/card";
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table";
import { formatDateTime } from "@/lib/format";
import { importSummary } from "@/lib/labels";

const KINDS = {
  boundaries: {
    title: "Boundaries",
    columns: "county_code, county_name, constituency_code, constituency_name, ward_code, ward_name, centre_code, centre_name",
    note: "One row per centre, or per ward with the centre columns blank. A file covers whole counties: a constituency, ward or centre it leaves out of a county it names is retired, hidden from pickers but kept for everything that refers to it.",
  },
  register: {
    title: "Voter register",
    columns: "county_code, ward_code, centre_code, registered_voters, turnout_pct",
    note: "A county row sets its voters and turnout; a ward row its voters; a ward and centre row the centre's voters. Targets keep their numbers until a campaign manager presses Refresh targets.",
  },
};
function ReferenceImport({ kind }) {
  return <ImportCard {...KINDS[kind]} run={useRunImport()} fields={{ kind }} />;
}

function RecentImports() {
  const { data = [] } = useImportRuns();
  if (!data.length) return null;
  return (
    <Card variant="outline" className="min-w-0 gap-3" role="region" aria-label="Recent imports">
      <CardTitle>Recent imports</CardTitle>
      <Table stack minWidth={520}>
        <THead><TR><TH>When</TH><TH>Kind</TH><TH>File</TH><TH>Changes</TH></TR></THead>
        <TBody>
          {data.map((r) => (
            <TR key={r.id}>
              <TD>{formatDateTime(r.created_at)}</TD>
              <TD className="capitalize">{r.kind}</TD>
              <TD>{r.filename || "Unnamed"}</TD>
              <TD className="text-muted-foreground">{importSummary(r.counts)}</TD>
            </TR>
          ))}
        </TBody>
      </Table>
    </Card>
  );
}

export default function ReferenceData() {
  return (
    <div className="kit flex flex-col gap-4">
      <p className="text-ui text-muted-foreground">Check a file first: it reports every change and writes nothing. One bad row and the import changes nothing at all. The same imports run from the server with <code>campaign-crm import-boundaries</code> and <code>campaign-crm import-register</code>.</p>
      <ReferenceImport kind="boundaries" />
      <ReferenceImport kind="register" />
      <RecentImports />
    </div>
  );
}
