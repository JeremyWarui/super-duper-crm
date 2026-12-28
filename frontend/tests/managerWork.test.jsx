/** The manager's day: correcting contacts and events, the public inbox, cash and the week. */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { EVENTS, dashboardRoutes, renderApp, signIn, stubApi } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

const CONTACT = {
  id: "s1", campaign: "c1", ward: "w1", registration_centre: null, mobilizer: null, full_name: "Akinyi Odhiambo", phone: "+254722000001",
  support_level: "undecided", consent_given: true, sms_consent: true, notes: "", erased_at: null, created_at: "2026-12-01T00:00:00Z",
};
const TOTALS = { paid: 230, paid_kes: 230000, to_confirm: 0, to_confirm_kes: 0, all: 230 };
const GIFT = { id: "p1", method: "cash", status: "paid", amount_kes: 25000, reason: "", payer_name: "Mama Njeri", payer_phone: "", payer_email: "", mpesa_code: "", receipt_no: "AB12CD34", created_at: "2026-12-28T08:00:00Z", paid_at: "2026-12-28T08:00:00Z" };
const FIGURES = { contacts: 12, volunteers: 1, messages: 3, events: 2, attended: 340, contributions_kes: 5000, payouts_kes: 0 };

function open(role, path, routes) {
  signIn(role);
  const calls = stubApi(dashboardRoutes(routes));
  renderApp(<App />, { path });
  return { calls, user: userEvent.setup(), sent: (method, url) => calls.find((c) => c.method === method && c.path === url)?.body };
}

describe("a contact", () => {
  it("won over is saved with only what changed", async () => {
    const { user, sent } = open("manager", "/campaign/supporters", {
      "GET /supporters/": [CONTACT], "GET /supporters/summary/": { total: 1, supporters: 0, undecided: 1, consent_missing: 0 }, "PATCH /supporters/s1/": CONTACT,
    });
    await user.click(await screen.findByRole("button", { name: "Edit Akinyi Odhiambo" }));
    const box = await screen.findByRole("dialog");
    expect(within(box).getByRole("button", { name: "Save" })).toBeDisabled();
    await user.click(within(box).getByRole("button", { name: "Supporter" }));
    await user.click(within(box).getByRole("button", { name: "Save" }));

    await waitFor(() => expect(sent("PATCH", "/supporters/s1/")).toEqual({ support_level: "supporter" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("an event", () => {
  it("is moved with its time in Nairobi, and then offered to share", async () => {
    const { user, sent } = open("manager", "/campaign/events", { "PATCH /events/e1/": { ...EVENTS[0], venue: "New hall", scheduled_date: "2027-06-12T11:30:00Z" } });
    await user.click(await screen.findByRole("button", { name: "Edit Zimmerman town hall" }));
    await user.type(await screen.findByLabelText("Time (optional)"), "14:30");
    await user.click(screen.getByRole("button", { name: "Save changes" }));

    expect(await screen.findByRole("heading", { name: "Event updated" })).toBeInTheDocument();
    expect(sent("PATCH", "/events/e1/")).toEqual({ title: "Zimmerman town hall", venue: "Social hall", scheduled_date: "2027-06-12T14:30:00+03:00" });
    expect(screen.getByRole("textbox", { name: "Message" }).value).toContain("14:30");
  });

  it("is cancelled after asking, and the message says so without a link", async () => {
    const { user, sent } = open("manager", "/campaign/events", { "PATCH /events/e1/": { ...EVENTS[0], status: "cancelled" } });
    await user.click(await screen.findByRole("button", { name: "Edit Zimmerman town hall" }));
    await user.click(await screen.findByRole("button", { name: "Cancel event" }));
    await user.click(screen.getByRole("button", { name: "Yes, cancel it" }));

    expect(await screen.findByRole("heading", { name: "Event cancelled" })).toBeInTheDocument();
    expect(sent("PATCH", "/events/e1/")).toEqual({ status: "cancelled" });
    expect(screen.getByRole("textbox", { name: "Message" }).value).toContain("Cancelled: Zimmerman town hall");
    expect(screen.getByRole("textbox", { name: "Link (optional)" })).toHaveValue("");
  });
});

const ITEM = { id: "i1", kind: "question", name: "Mzee Kariuki", contact: "+254733111222", body: "When will the road be fixed?", status: "open", note: "", owner: null, owner_name: "", created_at: "2026-12-28T08:00:00Z" };

describe("the public inbox", () => {
  it("gives a question to someone, reaches the sender, and is marked answered with a note", async () => {
    const { user, calls } = open("manager", "/campaign/inbox", {
      "GET /campaigns/c1/inbox/": [ITEM], "PATCH /campaigns/c1/inbox/i1/": ITEM,
      "GET /campaigns/c1/team/": [{ id: "u5", username: "faith", full_name: "Faith Wairimu", role: "comms", is_active: true }, { id: "u6", username: "juma", full_name: "Juma", role: "mobilizer", is_active: true }],
    });
    expect(await screen.findByRole("link", { name: "WhatsApp" })).toHaveAttribute("href", "https://wa.me/254733111222");
    const owner = await screen.findByRole("combobox", { name: "Who answers" });
    await waitFor(() => expect(within(owner).getAllByRole("option").map((o) => o.textContent)).toEqual(["Nobody yet", "Faith Wairimu"]));
    await user.selectOptions(owner, "u5");
    await waitFor(() => expect(owner).toBeEnabled());
    await user.type(screen.getByRole("textbox", { name: "Note" }), "Called him.");
    await user.click(screen.getByRole("button", { name: "Mark answered" }));

    await waitFor(() => expect(calls.filter((c) => c.method === "PATCH").map((c) => c.body)).toEqual([{ owner: "u5" }, { note: "Called him.", status: "done" }]));
  });

  it("lets a comms officer answer but not hand on or erase", async () => {
    open("comms", "/campaign/inbox", { "GET /campaigns/c1/inbox/": [ITEM] });
    expect(await screen.findByRole("button", { name: "Mark answered" })).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: "Who answers" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Erase/ })).toBeNull();
  });
});

describe("contributions", () => {
  it("shows the server's total, and records cash with a receipt", async () => {
    const { user, sent } = open("manager", "/campaign/contributions", {
      "GET /campaigns/c1/payments-in/": [], "GET /campaigns/c1/payments-in/totals/": TOTALS, "POST /campaigns/c1/payments-in/cash/": GIFT,
    });
    expect(await screen.findByText("KES 230,000")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Record cash" }));
    await user.type(await screen.findByLabelText("Amount (KES)"), "25000");
    await user.type(screen.getByLabelText("Who gave it"), "Mama Njeri");
    await user.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Receipt AB12CD34")).toBeInTheDocument();
    expect(sent("POST", "/campaigns/c1/payments-in/cash/")).toEqual({ amount_kes: 25000, name: "Mama Njeri", phone: "", email: "" });
  });
});

const RAISED = [{ topic: "roads", ward_name: "Githurai", count: 4 }, { topic: "water", ward_name: "Githurai", count: 5 }, { topic: "water", ward_name: "", count: 1 }];

describe("the week", () => {
  it("is on the lead's overview, ready to send to the candidate", async () => {
    open("manager", "/campaign/overview", { "GET /campaigns/c1/weekly/": { this_week: FIGURES, last_week: { ...FIGURES, contacts: 4 }, inbox_open: 3, raised: RAISED } });
    const week = await screen.findByRole("region", { name: "This week" });
    const text = new URL(within(week).getByRole("link", { name: "Share on WhatsApp" }).href).searchParams.get("text");
    expect(text).toContain("New contacts: 12 (last week 4)");
    expect(text).toContain("Contributions: KES 5,000");
    expect(text).toContain("Raised most so far: Water 6, Roads 4");
  });

  it("counts what people raise by topic, then by ward", async () => {
    const { user } = open("manager", "/campaign/overview", { "GET /campaigns/c1/weekly/": { this_week: FIGURES, last_week: FIGURES, inbox_open: 3, raised: RAISED } });
    const card = await screen.findByRole("region", { name: "What people raise" });
    const cells = () => within(card).getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell").map((c) => c.textContent));
    expect(cells()).toEqual([["Water", "6", "Githurai 5, No ward given 1"], ["Roads", "4", "Githurai 4"]]);
    await user.click(within(card).getByRole("button", { name: "By ward" }));
    expect(cells()).toEqual([["Githurai", "9", "Water 5, Roads 4"], ["No ward given", "1", "Water 1"]]);
  });
});

describe("importing contacts", () => {
  it("waits for consent, checks, then imports", async () => {
    const report = { kind: "contacts", rows: 1, applied: false, counts: { created: 1 }, changes: [] };
    const { user, calls } = open("manager", "/campaign/supporters", { "POST /supporters/import/": report });
    await user.click(await screen.findByRole("button", { name: "Import list" }));
    await user.upload(await screen.findByLabelText("CSV file"), new File(["name,phone,ward\nBrian,0722000002,Githurai\n"], "list.csv", { type: "text/csv" }));
    expect(screen.getByRole("button", { name: "Check file" })).toBeDisabled();
    await user.click(screen.getByRole("checkbox", { name: /Everyone in this file agreed/ }));
    await user.click(screen.getByRole("button", { name: "Check file" }));
    expect(await screen.findByText(/1 created from 1 rows/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Import contacts" }));

    await waitFor(() => expect(calls.filter((c) => c.path === "/supporters/import/").map((c) => [c.body.dry_run, c.body.consent_given])).toEqual([[true, true], [false, true]]));
  });
});
