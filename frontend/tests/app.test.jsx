import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import App, { PAGES } from "../src/App";
import { NAV, pagesOf } from "../src/pages/campaign/helpers";
import { AppRoutes } from "../src/Gate";
import { useAuth } from "../src/store/auth";
import {
  CAMPAIGN,
  EVENTS,
  STRATEGY,
  dashboardRoutes,
  renderApp,
  signIn,
  stubApi,
} from "./helpers";

afterEach(() => {
  vi.unstubAllGlobals();
});

/** Sign in, render, wait for the first page. */
async function open(role = "manager", routes = {}) {
  signIn(role);
  const calls = stubApi(dashboardRoutes(routes));
  const rendered = renderApp(<App />);
  const landing = { mobilizer: "My events", agent: "My centre", comms: "Events" }[role] ?? "Overview";
  await screen.findByRole("link", { name: landing });
  await waitFor(() => expect(screen.queryByText("Loading…")).toBeNull());
  return { calls, ...rendered };
}

/** The campaign sidebar's groups, each with its links in order. */
const groups = () =>
  Object.fromEntries(
    within(screen.getByRole("navigation", { name: "Workspace" }))
      .getAllByRole("group")
      .map((g) => [g.getAttribute("aria-label"), within(g).getAllByRole("link").map((a) => a.textContent.replace(/, [\d+]+ new$/, ""))]),
  );

const INBOX = { Inbox: ["Notifications"] };

const LEAD = {
  ...INBOX,
  Plan: ["Overview", "Strategy", "Targets", "Wards"],
  Field: ["Events", "Mobilizers", "Agents", "Assignments", "Contacts", "Volunteers"],
  "Reach out": ["Public inbox", "Announcements", "Messages", "Calls"],
  People: ["Team", "Sign-ups", "Personal data"],
  Money: ["Payments", "Contributions"],
  Website: ["Website", "Settings"],
};

describe("what each role is shown", () => {
  it.each([
    ["candidate", "Candidate", LEAD],
    ["manager", "Campaign Manager", LEAD],
    [
      "coordinator",
      "Coordinator",
      { ...INBOX, Plan: ["Overview", "Strategy", "Wards"], Field: LEAD.Field, "Reach out": ["Public inbox", "Announcements", "Messages", "Calls"], People: ["Sign-ups"], Money: ["Payments"] },
    ],
    ["comms", "Comms officer", { ...INBOX, Plan: ["Targets"], Field: ["Events"], "Reach out": ["Public inbox", "Announcements", "Messages", "Calls"], Website: ["Website", "Settings"] }],
    ["mobilizer", "Mobilizer", { ...INBOX, "My work": ["My events", "Add contact", "My contacts", "My payments", "Announcements"] }],
    ["agent", "Agent", { ...INBOX, "My work": ["My centre", "My events", "My payments", "Announcements"] }],
  ])("gives a %s exactly their groups", async (role, label, expected) => {
    await open(role);

    expect(screen.getByRole("button", { name: new RegExp(`${label}$`) })).toBeInTheDocument();
    expect(groups()).toEqual(expected);
  });
});

describe("the page frame", () => {
  it("has a page for every entry a workspace menu offers", () => {
    const wheres = [{}, { byCentre: true }];
    const offered = Object.keys(NAV).flatMap((role) => wheres.flatMap((w) => pagesOf(role, w).map(([key]) => key)));

    expect(offered.filter((key) => !PAGES[key])).toEqual([]);
  });
});

describe("an MCA race's menu", () => {
  it("names the units page Centres, and Wards everywhere else", () => {
    const unitsLabel = (where) => pagesOf("manager", where).find(([key]) => key === "units")[1];

    expect(unitsLabel({ byCentre: true })).toBe("Centres");
    expect(unitsLabel({})).toBe("Wards");
  });
});

describe("the seat card and the area picker", () => {
  it("shows the seat and area, and offers only the wards the role reads", async () => {
    await open("coordinator", {
      "GET /targets/": [{ id: "t1", ward: "w2", ward_name: "Githurai", registration_centre: null }],
    });
    const card = screen.getByRole("region", { name: "Campaign" });
    const area = screen.getByRole("combobox", { name: "Area" });

    expect(within(card).getByText("Jane Wanjiku")).toBeInTheDocument();
    expect(within(card).getByText("MP · Roysambu")).toBeInTheDocument();
    expect(within(area).getAllByRole("option").map((o) => o.textContent)).toEqual(["Githurai"]);
    expect(screen.getByText("Limited to Githurai.")).toBeInTheDocument();
  });

  it("hides the picker from a role that reads no wards", async () => {
    await open("comms");

    expect(screen.queryByRole("combobox", { name: "Area" })).toBeNull();
  });
});

describe("moving around", () => {
  it("opens the website in a new tab without signing out", async () => {
    await open("manager");

    const link = screen.getByRole("link", { name: "View website (opens in a new tab)" });
    expect(link).toHaveAttribute("href", "/");
    expect(link).toHaveAttribute("target", "_blank");
    expect(useAuth.getState().token).not.toBeNull();
  });

  it("signs the user out", async () => {
    const user = userEvent.setup();
    await open("manager");

    await user.click(screen.getByRole("button", { name: /Campaign Manager$/ }));
    await user.click(screen.getByRole("button", { name: "Sign out" }));

    await waitFor(() => expect(useAuth.getState().token).toBeNull());
  });
});

describe("the phone menu", () => {
  it("opens the sidebar drawer and closes it with Escape", async () => {
    const user = userEvent.setup();
    await open("manager");

    await user.click(screen.getByRole("button", { name: "Open menu" }));
    expect(screen.getByRole("button", { name: "Close menu" })).toBeInTheDocument();
    await user.keyboard("{Escape}");

    expect(screen.queryByRole("button", { name: "Close menu" })).toBeNull();
  });
});

describe("the forms", () => {
  it("schedules an event with the fields the server expects", async () => {
    const user = userEvent.setup();
    const { calls } = await open("manager", { "POST /events/": { id: "e2" } });

    await user.click(screen.getByRole("link", { name: "Events" }));
    await user.click(
      await screen.findByRole("button", { name: "Schedule event" }),
    );

    const boxes = await screen.findAllByRole("textbox");
    await user.type(boxes[0], "Githurai rally");
    await user.selectOptions(screen.getAllByRole("combobox").at(-1), "w2");
    await user.type(boxes[1], "Githurai grounds");
    await user.type(document.querySelector('input[type="date"]'), "2027-06-12");
    await user.click(
      screen.getAllByRole("button", { name: "Schedule event" }).at(-1),
    );

    await waitFor(() => {
      const posted = calls.find(
        (c) => c.method === "POST" && c.path === "/events/",
      );
      expect(posted.body).toEqual({
        campaign: "c1",
        ward: "w2",
        registration_centre: null,
        title: "Githurai rally",
        venue: "Githurai grounds",
        scheduled_date: "2027-06-12",
        status: "planned",
      });
    });
  });

  it("registers a supporter, counted as one unless changed, once consent is ticked", async () => {
    const user = userEvent.setup();
    const { calls } = await open("mobilizer", {
      "POST /supporters/": { id: "s1" },
    });

    await user.click(
      screen.getByRole("link", { name: "Add contact" }),
    );
    const boxes = await screen.findAllByRole("textbox");
    await user.type(boxes[0], "Wanjiku Njeri");
    await user.type(boxes[1], "+254700333444");
    await user.click(screen.getByRole("checkbox", { name: "Consent wording." }));
    await user.click(
      screen.getAllByRole("button", { name: "Add contact" }).at(-1),
    );

    await waitFor(() => {
      const posted = calls.find(
        (c) => c.method === "POST" && c.path === "/supporters/",
      );
      expect(posted.body).toEqual({
        campaign: "c1",
        full_name: "Wanjiku Njeri",
        phone: "+254700333444",
        ward: "w1",
        support_level: "supporter",
        consent_given: true,
        sms_consent: false,
        registration_centre: null,
      });
    });
  });
});

describe("an MCA race's supporters", () => {
  it("puts a supporter with no centre at the one picked", async () => {
    const user = userEvent.setup();
    const { calls } = await open("manager", {
      "GET /campaigns/": [
        { ...CAMPAIGN, operational_grain: "centre", ward: "w1" },
      ],
      "GET /centres/": [
        { id: "rc1", name: "Zimmerman Primary" },
        { id: "rc3", name: "Late Centre" },
      ],
      "GET /targets/": [{ id: "t1", ward: "w1", registration_centre: "rc1" }],
      "GET /supporters/": [
        {
          id: "s1",
          full_name: "Wanjiku Njeri",
          phone: "",
          support_level: "supporter",
          consent_given: true,
          registration_centre: null,
        },
      ],
      "PATCH /supporters/s1/": { id: "s1" },
    });

    await user.click(screen.getByRole("link", { name: "Contacts" }));
    const picker = await screen.findByRole("combobox", {
      name: "Centre for Wanjiku Njeri",
    });
    await screen.findByRole("option", { name: "Zimmerman Primary" });
    expect(screen.queryByRole("option", { name: "Late Centre" })).toBeNull();
    await user.selectOptions(picker, "rc1");

    await waitFor(() => {
      const placed = calls.find((c) => c.method === "PATCH");
      expect([placed.path, placed.body]).toEqual([
        "/supporters/s1/",
        { registration_centre: "rc1" },
      ]);
    });
  });
});

describe("the overview's figures", () => {
  it("shows the gap still to close in the wards that are short, not net of a ward past target", async () => {
    const over = { ...STRATEGY.units[0], committed: 9300, progress: 1.01 };
    await open("manager", { "GET /strategy/": { ...STRATEGY, committed: 9300, gap: 10770, units: [over, STRATEGY.units[1]] } });

    const band = screen.getByRole("region", { name: "Seat target" });
    expect(within(band).getByText("10,770")).toBeInTheDocument();
    expect(within(band).queryByText("10,681")).toBeNull();
  });
});

describe("events on the website", () => {
  it("puts a campaign event on the website with its description", async () => {
    const user = userEvent.setup();
    const { calls } = await open("manager", { "POST /events/e1/website/": { ...EVENTS[0], published: true } });

    await user.click(screen.getByRole("link", { name: "Events" }));
    await user.click(await screen.findByRole("button", { name: "Website: Zimmerman town hall" }));
    await user.click(screen.getByRole("checkbox", { name: /Show on the website/ }));
    await user.type(screen.getByLabelText("Description (optional)"), "Bring a friend.");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      const sent = calls.find((c) => c.method === "POST" && c.path === "/events/e1/website/");
      expect(sent.body).toEqual({ published: true, description: "Bring a friend.", image_url: "" });
    });
  });
});

describe("notifications", () => {
  it("lists what the bell holds on its own page, linked from the sidebar", async () => {
    const user = userEvent.setup();
    await open("manager", {
      "GET /notices/": [{ id: "n1", text: "Announcement: Briefing at 6pm", url: "/campaign/announcements" }],
    });

    const sidebar = screen.getByRole("navigation", { name: "Workspace" });
    await user.click(within(sidebar).getByRole("link", { name: /^Notifications/ }));

    expect(await screen.findByRole("heading", { name: "Notifications" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Announcement: Briefing at 6pm" })).toHaveAttribute("href", "/campaign/announcements");
  });
});

describe("an MCA race's announcements", () => {
  it("sends one to a single registration centre's team", async () => {
    const user = userEvent.setup();
    const { calls } = await open("manager", {
      "GET /campaigns/": [{ ...CAMPAIGN, operational_grain: "centre", ward: "w1" }],
      "GET /targets/": [
        { id: "t1", ward: "w1", ward_name: "Zimmerman", registration_centre: "rc1", centre_name: "Zimmerman Primary" },
        { id: "t2", ward: "w1", ward_name: "Zimmerman", registration_centre: "rc2", centre_name: "Kamiti Road" },
      ],
      "GET /campaigns/c1/announcements/": [],
      "POST /campaigns/c1/announcements/": { announcement: { recipients: 3, unit: "Kamiti Road centre" }, alerted: 0 },
    });

    await user.click(screen.getByRole("link", { name: "Announcements" }));
    await user.selectOptions(await screen.findByRole("combobox", { name: "To" }), "Kamiti Road centre");
    await user.type(screen.getByLabelText("Title"), "Briefing at 6pm");
    await user.type(screen.getByLabelText("Message"), "Bring the register.");
    await user.click(screen.getByRole("button", { name: "Send announcement" }));

    await waitFor(() => {
      const sent = calls.find((c) => c.method === "POST" && c.path === "/campaigns/c1/announcements/");
      expect(sent.body).toEqual({ title: "Briefing at 6pm", body: "Bring the register.", ward: "w1", centre: "rc2" });
    });
    expect(await screen.findByRole("status")).toHaveTextContent("Sent to 3 people in Kamiti Road centre.");
  });
});

describe("registering a supporter in an MCA race", () => {
  const MCA_TARGETS = ["rc1", "rc2"].map((centre) => ({
    id: `t-${centre}`,
    ward: "w1",
    ward_name: "Zimmerman",
    registration_centre: centre,
  }));
  const mca = (mobilizer) => ({
    "GET /campaigns/": [
      { ...CAMPAIGN, operational_grain: "centre", ward: "w1" },
    ],
    "GET /centres/": [
      { id: "rc1", name: "Zimmerman Primary" },
      { id: "rc2", name: "Githurai Primary" },
      { id: "rc3", name: "Late Centre" },
    ],
    "GET /mobilizers/": [
      { id: "m1", user: "u1", ward: "w1", registration_centre: mobilizer },
    ],
    "GET /targets/": MCA_TARGETS,
    "POST /supporters/": { id: "s1" },
  });

  async function fill(user) {
    await user.click(
      screen.getByRole("link", { name: "Add contact" }),
    );
    const boxes = await screen.findAllByRole("textbox");
    await user.type(boxes[0], "Wanjiku Njeri");
    await user.click(screen.getByRole("checkbox", { name: "Consent wording." }));
    await screen.findByRole("option", { name: "Githurai Primary" });
  }

  it("files them at the mobilizer's own centre", async () => {
    const user = userEvent.setup();
    const { calls } = await open("mobilizer", mca("rc2"));
    await fill(user);
    await user.click(
      screen.getAllByRole("button", { name: "Add contact" }).at(-1),
    );

    await waitFor(() => {
      const posted = calls.find(
        (c) => c.method === "POST" && c.path === "/supporters/",
      );
      expect(posted.body.registration_centre).toBe("rc2");
    });
  });

  it("files them in the ward once it loads after the form opened", async () => {
    const user = userEvent.setup();
    signIn("mobilizer");
    const routes = dashboardRoutes({ ...mca("rc2"), "GET /targets/": [] });
    const calls = stubApi(routes);
    const { queryClient } = renderApp(<App />);
    await user.click(
      await screen.findByRole("link", { name: "Add contact" }),
    );
    routes["GET /targets/"] = MCA_TARGETS;
    await queryClient.invalidateQueries({ queryKey: ["targets"] });
    const boxes = await screen.findAllByRole("textbox");
    await user.type(boxes[0], "Wanjiku Njeri");
    await user.click(screen.getByRole("checkbox", { name: "Consent wording." }));
    await screen.findByRole("option", { name: "Githurai Primary" });
    await user.click(
      screen.getAllByRole("button", { name: "Add contact" }).at(-1),
    );

    await waitFor(() => {
      const posted = calls.find(
        (c) => c.method === "POST" && c.path === "/supporters/",
      );
      expect([posted.body.ward, posted.body.registration_centre]).toEqual([
        "w1",
        "rc2",
      ]);
    });
  });

  it("waits for a centre when the mobilizer has none", async () => {
    const user = userEvent.setup();
    await open("mobilizer", mca(null));
    await fill(user);
    const submit = screen
      .getAllByRole("button", { name: "Add contact" })
      .at(-1);

    expect(submit).toBeDisabled();
    expect(screen.queryByRole("option", { name: "Late Centre" })).toBeNull();
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Registration centre" }),
      "rc1",
    );
    expect(submit).toBeEnabled();
  });
});

describe("adding a mobilizer", () => {
  async function openForm(user) {
    await user.click(screen.getByRole("link", { name: "Mobilizers" }));
    await user.click(
      await screen.findByRole("button", { name: "Add mobilizer" }),
    );
  }

  for (const role of ["manager", "candidate"]) {
    it(`creates a login instead for a ${role}, when one is wanted`, async () => {
      const user = userEvent.setup();
      const { calls } = await open(role);
      await openForm(user);

      const boxes = await screen.findAllByRole("textbox");
      await user.type(boxes[0], "Wanjiku Njeri");
      await user.click(screen.getByRole("checkbox"));
      await user.type(await screen.findByRole("textbox", { name: "Username" }), "Wanjiku");
      await user.type(screen.getByRole("textbox", { name: "Email" }), "wanjiku@example.com");
      await user.click(screen.getByRole("button", { name: "Save mobilizer" }));

      await waitFor(() => {
        const posted = calls.find((c) => c.path === "/users/");
        expect(posted.body).toMatchObject({
          username: "wanjiku",
          email: "wanjiku@example.com",
          role: "mobilizer",
          first_name: "Wanjiku",
          last_name: "Njeri",
          campaign: "c1",
        });
      });
    });
  }
});

describe("the routes", () => {
  it("sends a manager who opens a page outside their menu to their first page", async () => {
    signIn("manager");
    stubApi(dashboardRoutes());
    renderApp(<App />, { path: "/campaign/mypayments" });

    expect(await screen.findByText("Your command view of the seat.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Overview" })).toHaveAttribute("aria-current", "page");
  });

  it("opens the sign-up page at /join/:code without a login", async () => {
    stubApi({
      "GET /join/x/": { campaign_title: "Jane for Roysambu", candidate_name: "Jane", event_title: "Town hall", ward_name: "Zimmerman", open: true, consent_wording: "Consent wording.", sms_consent_wording: "Texts wording.", place: null, places: [] },
    });
    renderApp(<AppRoutes />, { path: "/join/x" });

    expect(await screen.findByRole("textbox", { name: "Full name" })).toBeInTheDocument();
  });
});
