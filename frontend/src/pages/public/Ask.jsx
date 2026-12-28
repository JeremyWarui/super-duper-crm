// /ask: a question or an issue for the campaign, which lands in its inbox.
import { Link } from "react-router-dom";
import { useAskQuestion, useSite, useSiteCandidate } from "@/api/hooks";
import PageHead from "@/components/PageHead";
import { WardCascade } from "@/components/PlaceCascade";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorText } from "@/components/ui/error-text";
import { Check, Field, FilterSelect, Input, Textarea } from "@/components/ui/input";
import { useForm } from "@/lib/form";
import { contactOf } from "@/lib/format";
import { TOPICS } from "@/lib/labels";

export default function Ask() {
  const site = useSite().data;
  const seat = useSiteCandidate().data;
  const ask = useAskQuestion();
  const [form, setForm, set] = useForm({ name: "", contact: "", question: "", topic: "", ward: "", consent_given: false });
  const ok = form.name.trim() && form.contact.trim() && form.question.trim().length >= 5 && form.topic && form.consent_given;
  const office = contactOf(site);
  return (
    <div className="site-container py-12">
      <PageHead title="Ask the campaign" lead="Send a question, or tell us what needs fixing where you live." />
      <Card variant="elevated" className="w-full max-w-[620px] gap-4 p-6">
        {ask.isSuccess ? <p role="status" className="text-lead font-semibold">{ask.data.message}</p> : (
          <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); if (ok) ask.mutate({ ...form, ward: form.ward || null }); }}>
            <Field label="Your name"><Input size="lg" autoComplete="name" value={form.name} maxLength={75} onChange={set("name")} /></Field>
            <Field label="Phone or email"><Input size="lg" value={form.contact} maxLength={254} onChange={set("contact")} placeholder="07XX… or name@mail.com" /></Field>
            <FilterSelect labelled label="What it is about" blank="Pick a topic" value={form.topic} options={TOPICS} onChange={(topic) => setForm((f) => ({ ...f, topic }))} />
            {seat?.national && <WardCascade labelled onChange={(ward) => setForm((f) => ({ ...f, ward }))} />}
            {seat?.wards?.length > 0 && <FilterSelect labelled label="Your ward (optional)" blank="Not listed or not sure" value={form.ward} options={seat.wards} onChange={(ward) => setForm((f) => ({ ...f, ward }))} />}
            <Field label="Your question or issue"><Textarea rows={5} value={form.question} maxLength={2000} onChange={set("question")} /></Field>
            <Check checked={form.consent_given} onChange={set("consent_given")}>
              <span>{site?.question_consent_wording} See the <Link to="/privacy">privacy notice</Link>.</span>
            </Check>
            <ErrorText error={ask.error} />
            <Button type="submit" size="lg" className="self-start" loading={ask.isPending} disabled={!ok || ask.isPending}>{ask.isPending ? "Sending…" : "Send"}</Button>
          </form>
        )}
        {office ? <p className="text-small text-muted-foreground">You can also reach the office on {office}.</p> : null}
      </Card>
    </div>
  );
}
