"""Content shared by Home and the companion screens."""

from typing import NamedTuple


class Chapter(NamedTuple):
    number: int
    kicker: str
    title: str
    blurb: str
    live: bool
    lead: str
    video_label: str
    ideas: tuple[tuple[str, str], ...]
    for_you: str
    voice: str
    quote: str

    @property
    def status(self) -> str:
        return "Live" if self.live else "In draft"


CHAPTERS = (
    Chapter(
        1,
        "WHY · THE VISION",
        "One pump, one digital thread",
        "Watch a pump gather knowledge from specification to recovery, "
        "and see domain agents answer across it.",
        True,
        "Follow one pump from specification to recovery. At every stage it gathers knowledge, and at the end, domain agents answer questions that cross every function.",
        "",
        (
            (
                "Nine lifecycle stages",
                "As specified, designed, sourced, verified, produced, sold, operated, serviced and recovered.",
            ),
            (
                "Knowledge grows",
                "Each stage adds to one connected graph instead of a new silo.",
            ),
            (
                "Agents answer",
                "Quality, Engineering, Manufacturing, Sustainability, Finance and Commercial ask across the thread.",
            ),
        ),
        "Your function stops reconciling spreadsheets and starts asking the product directly.",
        "finance",
        '"[The question we can’t answer today]"',
    ),
    Chapter(
        2,
        "WHY · THE GAP",
        "PLM is not the digital thread",
        "Why a PLM platform alone falls short, and the three foundations we need: "
        "EDM, semantic layer, common platform.",
        True,
        "A PLM platform manages how a product is defined. The digital thread connects everything that happens to it after that. Getting there takes three foundations.",
        "PLM ≠ digital thread",
        (
            (
                "Enterprise Data Model",
                "One shared map of what our data means and how it connects.",
            ),
            (
                "Governed semantic layer",
                'Common definitions, so "cost" or "product" mean the same in every function.',
            ),
            (
                "Common data platform",
                "One place where domain data is published, joined and reused.",
            ),
        ),
        "Your PLM investment is the start, not the finish. The foundations make it pay off across functions.",
        "manufacturing",
        '"[The question we can’t answer today]"',
    ),
    Chapter(
        3,
        "HOW · PROVE IT",
        "From Data Town Plan to PoV Factory",
        "How the Enterprise Data Model guides what we test, "
        "and how we prove value before we invest.",
        False,
        "GPLM funded and drove the Data Town Plan work that became our Enterprise Data Model: it shows what should be built where. The PoV Factory is where we test a capability cheaply before anyone commits a budget.",
        "Data Town Plan → PoV Factory (draft)",
        (
            (
                "Plan the town",
                "The EDM zones the data: what lives where, who owns it, how it connects.",
            ),
            (
                "Explore safely",
                "The PoV Factory is a sandbox to try functionality on real data, fast.",
            ),
            (
                "Prove, then invest",
                "Only capabilities that show value move on to a funded project.",
            ),
        ),
        "Bring a question. If it proves out in the factory, it earns a business case with evidence behind it.",
        "customer",
        '"[What we’d test first]"',
    ),
    Chapter(
        4,
        "JOIN · CONTRIBUTE",
        "How to add to the thread",
        "What your domain does to connect its data, and what you get back.",
        False,
        "What a domain does to connect its data to the thread, and what it gets back.",
        "Contributing to the digital thread (draft)",
        (
            (
                "Map",
                "Place your data on the Data Town Plan with the GT&I data strategy team.",
            ),
            (
                "Define",
                "Agree the terms in the semantic layer so others can trust them.",
            ),
            ("Publish", "Share it on the common platform and reuse what others share."),
        ),
        "A clear, light path to join, and immediate access to what the other domains already connected.",
        "lab-verification",
        '"[What we commit to]"',
    ),
)


class Domain(NamedTuple):
    slug: str
    name: str
    question: str
    chapter: int
    interview_question: str
    status: str


DOMAINS = (
    Domain(
        "finance",
        "Finance",
        "What does this product really cost us, end to end?",
        2,
        "What does this product really cost us, from design to service?",
        "[mapping]",
    ),
    Domain(
        "manufacturing",
        "Manufacturing",
        "Which design change caused this yield drop?",
        2,
        "Which design change caused this yield drop, and where else does it apply?",
        "[connected]",
    ),
    Domain(
        "customer",
        "Customer",
        "How are our installed pumps actually performing?",
        3,
        "How are our installed pumps actually performing for this customer?",
        "[not started]",
    ),
    Domain(
        "lab-verification",
        "Lab / verification",
        "Which test results still hold after this change?",
        3,
        "Which test results still hold after this change, and which must we redo?",
        "[mapping]",
    ),
)

OUTCOMES = (
    (
        "ONE TRUTH",
        "Cross-functional answers",
        (
            "Finance, Manufacturing, Customer and Lab ask questions of the same "
            "product data, in the same language."
        ),
    ),
    (
        "LOWER RISK",
        "Prove value before investing",
        (
            "The PoV Factory tests capabilities cheaply, so big projects "
            "start with evidence, not hope."
        ),
    ),
    (
        "CLEAR OWNERSHIP",
        "Orchestrated, not fragmented",
        (
            "GT&I orchestrates the model, the semantic layer and the platform, "
            "with GPLM anchoring product data. Domains own their data."
        ),
    ),
)


class Workstream(NamedTuple):
    item: str
    owner: str
    status: str
    percent: int
    milestone: str


WORKSTREAMS = {
    "Foundations": (
        Workstream(
            "Enterprise Data Model (Data Town Plan)",
            "GT&I · GPLM",
            "On track",
            40,
            "[First domain zones agreed]",
        ),
        Workstream(
            "Governed semantic layer",
            "GT&I",
            "At risk",
            20,
            "[Glossary owner per domain]",
        ),
        Workstream(
            "Common data platform",
            "GT&I",
            "On track",
            55,
            "[PoV Factory environment live]",
        ),
    ),
    "Domains": (
        Workstream(
            DOMAINS[0].name, "[Data owner]", "On track", 30, "[Cost model mapped]"
        ),
        Workstream(
            DOMAINS[1].name,
            "[Data owner]",
            "On track",
            50,
            "[Production data published]",
        ),
        Workstream(
            DOMAINS[2].name, "[Data owner]", "Not started", 0, "[Name data owner]"
        ),
        Workstream(
            DOMAINS[3].name, "[Data owner]", "At risk", 15, "[Test data mapped]"
        ),
    ),
    "The story": (
        Workstream("Ch. 1 The vision", "GT&I", "Done", 100, "Published"),
        Workstream(
            "Ch. 2 PLM is not the digital thread", "GT&I", "Done", 100, "Published"
        ),
        Workstream(
            "Ch. 3 Data Town Plan to PoV Factory",
            "GT&I",
            "On track",
            60,
            "[Review draft]",
        ),
        Workstream("Ch. 4 How to contribute", "GT&I", "On track", 40, "[Review draft]"),
    ),
}

PROGRESS_SUMMARY = (
    (
        "Foundations",
        f"[x] of {len(WORKSTREAMS['Foundations'])}",
        "EDM, semantic layer, platform in place",
    ),
    ("Domains connected", f"[x] of {len(DOMAINS)}", "Mapped to the Data Town Plan"),
    ("PoVs in the factory", "[n]", "Exploring or proving value"),
    ("Ideas received", "[n]", "From across the organisation"),
)


class Stage(NamedTuple):
    name: str
    description: str
    cards: tuple[tuple[str, str], ...]


PIPELINE = (
    Stage(
        "Ideas",
        "Submitted, waiting for triage.",
        (("[Idea title]", "[Domain] · submitted [date]"),) * 2,
    ),
    Stage(
        "Exploring",
        "In the PoV Factory, testing feasibility.",
        (("[PoV name]", "[Domain] · week [n] of [n]"),),
    ),
    Stage(
        "Proving value",
        "Measuring the outcome on real data.",
        (("[PoV name]", "[Domain] · value hypothesis: [x]"),),
    ),
    Stage(
        "Decision",
        "Scale into a project, or stop and learn.",
        (("[PoV name]", "Awaiting leadership decision"),),
    ),
)

PROGRESS_VIEWS = {"workstreams": "Workstreams", "pipeline": "PoV pipeline"}

CONTRIBUTIONS = {
    "idea": "Idea or use case",
    "pov": "PoV proposal",
    "suggestion": "Suggestion for this site",
}

REVIEW_STEPS = (
    ("Intake", "A proposal would enter the team backlog for review."),
    ("Triage", "The GT&I team reviews it every [week] against the Data Town Plan."),
    (
        "Routed",
        "Into the backlog, the PoV Factory, or a story chapter. Or closed, with a reason.",
    ),
    ("Visible", "Its status shows on Progress, so everyone can see what happened."),
)

RECENT_EXAMPLES = (
    ("PoV PROPOSAL", "Exploring", DOMAINS[1].name),
    ("IDEA", "In triage", DOMAINS[0].name),
    ("SITE SUGGESTION", "Done", DOMAINS[2].name),
)
