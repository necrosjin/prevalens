"""Field pack for a subject that has no map, lenses or method check in the app: words for scores, checks and plan."""

PACK = {
    "key": "general",
    "label": "Another subject",
    "covers": "Computer science, education, history, law, business, languages, engineering and other subjects",
    "intro": "You write each topic in your own words. The app helps you collect papers, score the topics, compare them and "
             "decide. It does not check your method: your supervisor does that.",
    # The one flag: no topic map, lenses, research design form, sample size, evidence map or novelty signal.
    "plain": True,
    "query_example": '"online learning" AND (schools OR universities)',
    "next_step": "Write down your first topics: a title and a research question for each.",
    "phases": [
        ("Explore your subject", "Read recent reviews in your subject, note the questions that interest you, and complete your "
         "profile.", "A feel for where the open questions are"),
        ("Write down topics", "Turn your questions into topics: a title and a research question in plain words.",
         "A first list of topics"),
        ("Read and search", "Search for work close to each topic, add the papers you will use, and note the gaps they name.",
         "Papers linked to each topic"),
        ("Check feasibility and cost", "Cost each topic; check that you can reach your sources, data, people or archives; check "
         "ethics and time; record opportunities and funding.", "Topics that pass the feasibility checks"),
        ("Score, rank and pick three", "Score every criterion with evidence, review the scores, run the ranking.",
         "The final three: safe, balanced and ambitious"),
        ("Agree with your supervisor", "Take the comparison to your supervisor, ask about your method, choose one topic and "
         "write the proposal.", "An approved topic and proposal"),
    ],
    # Only what differs from services/setup.py. {country}, {supervisor} and {goal} come from the profile.
    "criteria": {
        "novelty": {
            "description": "How far the topic goes beyond what is already published, judged from your searches and the closest "
                           "work you found.",
            "rubric": {
                "0": "Already done: the same question, answered in the same way.",
                "1": "Well studied; only the place, the period or the example is new.",
                "3": "Studied elsewhere but little in {country}, or a new source, data set or approach to a known question.",
                "5": "Fills a gap named by recent papers or reviews; nothing close found after a logged disconfirmation "
                     "search."}},
        "publishability": {
            "label": "Publishability", "floor": None,          # a good undergraduate thesis need not be publishable
            "description": "Realistic chance that the result could be published in a journal or at a conference that your "
                           "subject respects.",
            "rubric": {
                "0": "Unlikely to be accepted anywhere that reviews submissions.",
                "1": "Realistic only in local or student outlets.",
                "3": "A solid journal or conference in your subject is realistic.",
                "5": "Strong fit for a well-regarded journal or conference in your subject."}},
        "supervisor_fit": {
            "description": "How well the topic fits {supervisor}'s work, projects, data or sources.",
            "rubric": {
                "0": "Outside their field, with no link to their work.",
                "1": "Same broad field only.",
                "3": "Related to subjects or methods they have published on.",
                "5": "Directly extends their current projects, data or sources."}},
        "phd_fit": {
            "description": "How well the topic leads where you want to go next{goal}: further study or a job.",
            "rubric": {
                "0": "No link to where you want to go next.",
                "1": "Only a loose link.",
                "3": "Matches the themes of several groups or employers you would like to join.",
                "5": "Closely matches named groups' or employers' current work; good to show in applications."}},
        "impact": {
            "description": "Who would use the result, and how much it would change what they do: teachers, developers, "
                           "policymakers, communities, museums, companies or other researchers.",
            "rubric": {
                "0": "No clear use beyond the thesis itself.",
                "1": "Adds a little to what is known, with no clear user.",
                "3": "Answers a question a named group needs answered.",
                "5": "Serves a stated need or priority, with a clear route into policy, practice, a product or public "
                     "understanding."}},
    },
    "gates": {
        "samples": {"key": "sources", "label": "The sources, data, people or archives it needs can be reached from {country}"},
        "tests": None,                                          # left out
        "ethics": {"label": "Ethics approval, or permission to use the material, is realistic in the time available"},
        "timeline": {"label": "One student can finish it in the time the thesis allows"},
    },
}
