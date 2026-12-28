// A CSV file checked first, then imported: every change is reported before anything is written.
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { TBody, TD, TH, THead, TR, Table } from "@/components/ui/table";
import { ErrorText } from "@/components/ui/error-text";
import { importSummary } from "@/lib/labels";

const TONE = { created: "ok", restored: "ok", renamed: "info", moved: "info", voters: "info", turnout: "info", retired: "warn", skipped: "stone" };

const readText = (file) => new Promise((resolve, reject) => {
  const reader = new FileReader();
  reader.onload = () => resolve(String(reader.result));
  reader.onerror = () => reject(reader.error);
  reader.readAsText(file);
});

function Report({ report }) {
  return (
    <div className="flex flex-col gap-2">
      <p role="status" className="font-semibold">
        {report.applied ? "Imported" : "This file would make"}: {importSummary(report.counts)} from {report.rows} rows.
      </p>
      {report.changes.length > 0 && (
        <div className="max-h-[320px] overflow-auto rounded-lg border border-line-soft">
          <Table stack minWidth={520} aria-label="Changes">
            <THead><TR><TH>Change</TH><TH>Level</TH><TH>Code</TH><TH>Detail</TH></TR></THead>
            <TBody>
              {report.changes.map((c, i) => (
                <TR key={i}>
                  <TD><Badge tone={TONE[c.change] || "stone"}>{c.change}</Badge></TD>
                  <TD>{c.level}</TD>
                  <TD className="tabular-nums">{c.code}</TD>
                  <TD className="text-muted-foreground">{c.detail}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
    </div>
  );
}

/** `run` is the import's mutation, sent `fields` with the file; `ready` holds it back, `children` sit under the file. */
export default function ImportCard({ title, columns, note, run, fields, ready = true, children }) {
  const [file, setFile] = useState(null);  // { filename, csv }
  const [checked, setChecked] = useState(null);
  const pick = async (e) => {
    const chosen = e.target.files?.[0];
    run.reset();
    setChecked(null);
    setFile(chosen ? { filename: chosen.name, csv: await readText(chosen) } : null);
  };
  const check = () => run.mutate({ ...fields, ...file, dry_run: true }, { onSuccess: setChecked });
  const apply = () => run.mutate({ ...fields, ...file, dry_run: false });
  const report = run.data || checked;
  return (
    <Card variant="outline" className="min-w-0 gap-3" role="region" aria-label={title}>
      <CardTitle>{title}</CardTitle>
      <p className="text-ui text-muted-foreground">{note}</p>
      <p className="text-small"><span className="font-semibold">Columns:</span> <code className="break-words">{columns}</code></p>
      <label className="flex flex-col gap-1.5 text-small font-semibold">
        CSV file
        <input type="file" accept=".csv,text/csv" onChange={pick} className="min-h-11 text-ui" />
      </label>
      {children}
      <div className="flex flex-wrap gap-2">
        <Button variant="quiet" loading={run.isPending && !checked} disabled={!file || !ready || run.isPending} onClick={check}>{run.isPending && !checked ? "Checking…" : "Check file"}</Button>
        <Button loading={run.isPending && checked} disabled={!checked || !ready || run.data?.applied || run.isPending} onClick={apply}>{run.isPending && checked ? "Importing…" : `Import ${title.toLowerCase()}`}</Button>
      </div>
      <ErrorText error={run.error} className="text-ui break-words" />
      {report && <Report report={report} />}
    </Card>
  );
}
