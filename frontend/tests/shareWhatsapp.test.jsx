import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";
import { EVENTS, dashboardRoutes, renderApp, signIn, stubApi } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

const RALLY = { ...EVENTS[0], id: "e9", title: "Githurai rally", venue: "Githurai grounds", ward_name: "Githurai", scheduled_date: "2027-06-12T00:00:00Z", status: "planned", published: true };
const sent = () => new URL(screen.getByRole("link", { name: "Share on WhatsApp" }).href).searchParams.get("text");

describe("sharing on WhatsApp", () => {
  it("offers a new event's details and page as soon as it is scheduled", async () => {
    signIn("manager");
    stubApi(dashboardRoutes({ "POST /events/": RALLY }));
    const user = userEvent.setup();
    renderApp(<App />, { path: "/campaign/events" });
    await user.click(await screen.findByRole("button", { name: "Schedule event" }));
    await user.type(await screen.findByRole("textbox", { name: "Event title" }), "Githurai rally");
    await user.selectOptions(screen.getAllByRole("combobox").at(-1), "w2");
    await user.type(document.querySelector('input[type="date"]'), "2027-06-12");
    await user.click(screen.getAllByRole("button", { name: "Schedule event" }).at(-1));

    expect(await screen.findByRole("heading", { name: "Event scheduled" })).toBeInTheDocument();
    // Node versions differ on the comma after the weekday.
    expect(sent().replace("Saturday,", "Saturday")).toBe(`📢 *Githurai rally*\n🗓 Saturday 12 June 2027\n📍 Githurai grounds, Githurai\n\n${window.location.origin}/events/e9`);
  });

  it("uses the sign-up link when the event is not on the website, and shares what was edited", async () => {
    signIn("manager");
    stubApi(dashboardRoutes({ "GET /events/": [{ ...RALLY, published: false, signup_code: "githurai", signups_open: true }] }));
    const user = userEvent.setup();
    renderApp(<App />, { path: "/campaign/events" });
    await user.click(await screen.findByRole("button", { name: "Share Githurai rally" }));
    expect(sent()).toMatch(/\/join\/githurai$/);

    await user.clear(screen.getByRole("textbox", { name: "Message" }));
    await user.type(screen.getByRole("textbox", { name: "Message" }), "Tomorrow & Sunday");
    expect(sent()).toMatch(/^Tomorrow & Sunday\n\n/);
  });

  it("shares a TikTok once its link is in", async () => {
    signIn("comms");
    stubApi(dashboardRoutes({}));
    const user = userEvent.setup();
    renderApp(<App />, { path: "/campaign/events" });
    await user.click(await screen.findByRole("button", { name: "Share a post" }));
    expect(screen.getByRole("button", { name: "Share on WhatsApp" })).toBeDisabled();

    await user.type(screen.getByRole("textbox", { name: "Link" }), "https://www.tiktok.com/@demo/video/1");
    expect(sent()).toMatch(/https:\/\/www\.tiktok\.com\/@demo\/video\/1$/);
  });

  it("alerts the team's phones with the same message", async () => {
    signIn("manager");
    const calls = stubApi(dashboardRoutes({ "GET /events/": [RALLY], "POST /campaigns/c1/announcements/": { announcement: { id: "a1", recipients: 4 }, alerted: 2 } }));
    const user = userEvent.setup();
    renderApp(<App />, { path: "/campaign/events" });
    await user.click(await screen.findByRole("button", { name: "Share Githurai rally" }));
    await user.click(screen.getByRole("button", { name: "Alert the team" }));

    expect(await screen.findByText("Sent to 4 people; 2 phones alerted.")).toBeInTheDocument();
    const { body } = calls.find((c) => c.method === "POST" && c.path === "/campaigns/c1/announcements/");
    expect(body.title).toBe("📢 Githurai rally");
    expect(body.body).toMatch(/^🗓 Saturday.*\n📍 Githurai grounds, Githurai\nhttp.*\/events\/e9$/);
    expect(screen.getByRole("button", { name: "Team alerted" })).toBeDisabled();
  });
});
