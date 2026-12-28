"""The choice sets used by the models."""

from enum import StrEnum


class LabelledStrEnum(StrEnum):
    """A string enum where each member also carries a display label."""

    label: str

    def __new__(cls, value: str, label: str) -> "LabelledStrEnum":
        member = str.__new__(cls, value)
        member._value_ = value
        member.label = label
        return member


class UserRole(LabelledStrEnum):
    CANDIDATE = ("candidate", "Candidate")
    MANAGER = ("manager", "Campaign Manager")
    COORDINATOR = ("coordinator", "Coordinator")
    COMMS = ("comms", "Comms")
    MOBILIZER = ("mobilizer", "Mobilizer")
    AGENT = ("agent", "Agent")


class OfficeLevel(LabelledStrEnum):
    WARD = ("ward", "Ward (MCA)")
    CONSTITUENCY = ("constituency", "Constituency (MP)")
    COUNTY = ("county", "County (Governor / Senator / Women Rep)")
    NATIONAL = ("national", "National (the whole country)")


class Seat(LabelledStrEnum):
    """The office contested; several seats share an area scope."""

    MCA = ("mca", "MCA")
    MP = ("mp", "MP")
    GOVERNOR = ("governor", "Governor")
    SENATOR = ("senator", "Senator")
    WOMEN_REP = ("women_rep", "Women Rep")
    PRESIDENT = ("president", "President")

    @property
    def office_level(self) -> OfficeLevel:
        """The area the seat is contested over."""
        if self is Seat.MCA:
            return OfficeLevel.WARD
        if self is Seat.MP:
            return OfficeLevel.CONSTITUENCY
        if self is Seat.PRESIDENT:
            return OfficeLevel.NATIONAL
        return OfficeLevel.COUNTY


class PayInMethod(LabelledStrEnum):
    STK = ("stk", "M-Pesa prompt")
    MANUAL = ("manual", "M-Pesa code")
    CASH = ("cash", "Cash at the office")


class PayInStatus(LabelledStrEnum):
    PENDING = ("pending", "Waiting for the phone")
    PAID = ("paid", "Paid")
    TO_CONFIRM = ("to_confirm", "To confirm")
    FAILED = ("failed", "Failed")
    REJECTED = ("rejected", "Rejected")


class OperationalGrain(StrEnum):
    """The unit a campaign organizes on."""

    CENTRE = "centre"
    WARD = "ward"


class FieldRole(LabelledStrEnum):
    """The roles a person may sign themselves up for on a workspace's team link."""

    MOBILIZER = ("mobilizer", "Mobilizer")
    AGENT = ("agent", "Agent")


class RegistrationStatus(LabelledStrEnum):
    PENDING = ("pending", "Waiting for a decision")
    APPROVED = ("approved", "Approved")
    REJECTED = ("rejected", "Not approved")


class AgentStatus(LabelledStrEnum):
    """How far a polling agent has come before polling day."""

    APPLIED = ("applied", "Applied")
    VETTED = ("vetted", "Vetted")
    TRAINED = ("trained", "Trained")
    READY = ("ready", "Ready")


class AssignmentKind(LabelledStrEnum):
    EVENT = ("event", "Event")
    WARD_WORK = ("ward_work", "Ward work")
    ACTIVITY = ("activity", "Activity")


class AssignmentStatus(LabelledStrEnum):
    ASSIGNED = ("assigned", "Assigned")
    DONE = ("done", "Done")
    CANCELLED = ("cancelled", "Cancelled")


class LinkPurpose(StrEnum):
    """What a one-time sign-in link does."""

    INVITE = "invite"
    RESET = "reset"


class ConsentChannel(StrEnum):
    """Where a supporter gave consent."""

    EVENT_QR = "event_qr"
    CAMPAIGN_LINK = "campaign_link"
    MOBILIZER = "mobilizer"
    IMPORT = "import"


class EventStatus(LabelledStrEnum):
    PLANNED = ("planned", "Planned")
    DONE = ("done", "Done")
    CANCELLED = ("cancelled", "Cancelled")


class PaymentStatus(LabelledStrEnum):
    SCHEDULED = ("scheduled", "Scheduled")
    SENDING = ("sending", "Sending")
    PAID = ("paid", "Paid")
    FAILED = ("failed", "Failed")
    CANCELLED = ("cancelled", "Cancelled")


class SupportLevel(LabelledStrEnum):
    SUPPORTER = ("supporter", "Supporter")
    UNDECIDED = ("undecided", "Undecided")
    OPPOSED = ("opposed", "Opposed")


class VolunteerStatus(LabelledStrEnum):
    INTERESTED = ("interested", "Interested")
    ACTIVE = ("active", "Active")
    INACTIVE = ("inactive", "Inactive")
    WITHDRAWN = ("withdrawn", "Withdrawn")


class VolunteerArea(LabelledStrEnum):
    FUNDRAISING = ("fundraising", "Fundraising Support")
    DOOR_TO_DOOR = ("door_to_door", "Door-to-door Campaign")
    MOBILISING_VOTERS = ("mobilising_voters", "Mobilising Voters")
    SOCIAL_MEDIA = ("social_media", "Social Media Support")
    RECRUITING = ("recruiting", "Recruiting Volunteers")
    MATERIALS = ("materials", "Distributing Campaign Materials")
    DATA_COLLECTION = ("data_collection", "Data Collection")
    COMMUNITY_LISTENING = ("community_listening", "Community Listening")
    BARAZAS = ("barazas", "Holding Barazas & Household Meetings")
    OTHER = ("other", "Other")


class Profession(LabelledStrEnum):
    FARMER = ("farmer", "Farmer")
    TEACHER = ("teacher", "Teacher")
    BUSINESS = ("business", "Business")
    STUDENT = ("student", "Student")
    OTHER = ("other", "Other")


class ContactMethod(LabelledStrEnum):
    CALL = ("call", "Call")
    SMS = ("sms", "SMS")
    WHATSAPP = ("whatsapp", "WhatsApp")
    EMAIL = ("email", "Email")


class PostKind(LabelledStrEnum):
    """What a public post is: a news item or an event."""

    NEWS = ("news", "News")
    EVENT = ("event", "Event")


class PostLabel(LabelledStrEnum):
    """How a news post presents itself: an official statement, news, or a writer's opinion."""

    STATEMENT = ("statement", "Statement")
    NEWS = ("news", "News")
    OPINION = ("opinion", "Opinion")


class FileArea(LabelledStrEnum):
    """Where an uploaded file is used."""

    SITE = ("site", "Site settings")
    SLIDES = ("slides", "Hero slides")
    DOCUMENTS = ("documents", "Documents")
    CANDIDATES = ("candidates", "Candidate page")


class DataRequestKind(LabelledStrEnum):
    ACCESS = ("access", "Access to their data")
    CORRECTION = ("correction", "Correction")
    ERASURE = ("erasure", "Erasure")


class InboxKind(LabelledStrEnum):
    """How something from the public reached the campaign."""

    QUESTION = ("question", "Question")
    VOLUNTEER = ("volunteer", "Volunteer")
    TEXT = ("text", "Text reply")


class Topic(LabelledStrEnum):
    """What a question from the website is about."""

    WATER = ("water", "Water")
    ROADS = ("roads", "Roads")
    HEALTH = ("health", "Health")
    EDUCATION = ("education", "Schools & bursaries")
    JOBS = ("jobs", "Jobs & business")
    FARMING = ("farming", "Farming & livestock")
    SECURITY = ("security", "Security")
    OTHER = ("other", "Something else")


class DataRequestStatus(LabelledStrEnum):
    OPEN = ("open", "Open")
    DONE = ("done", "Answered")


class ResultOffice(LabelledStrEnum):
    """An office in the historical results: the five seats a campaign contests, and president."""

    PRESIDENT = ("president", "President")
    GOVERNOR = ("governor", "Governor")
    SENATOR = ("senator", "Senator")
    WOMEN_REP = ("women_rep", "Women Rep")
    MP = ("mp", "MP")
    MCA = ("mca", "MCA")


class ResultLevel(StrEnum):
    """The area one historical contest was decided over."""

    COUNTY = "county"
    CONSTITUENCY = "constituency"
    WARD = "ward"


class TurnoutScenario(LabelledStrEnum):
    """How many of the seat's voters are expected to turn out, against its 2022 turnout."""

    LOW = ("low", "Low")
    EXPECTED = ("expected", "Expected")
    HIGH = ("high", "High")


class TargetReliability(LabelledStrEnum):
    """What a seat's target share rests on."""

    SEAT = ("seat", "Seat data")
    TYPICAL = ("typical", "Typical winner")
    PROXY = ("proxy", "Proxy")
