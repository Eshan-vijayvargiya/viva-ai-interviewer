"""The question bank. Every question has English and Hindi wording and a rubric: the points a strong answer
covers. The scorer is told the rubric, so scores rest on agreed points instead of the model's mood."""
import random

ROLES = {
    "data_analyst": {"en": "Data Analyst", "hi": "डेटा एनालिस्ट"},
    "data_scientist": {"en": "Data Scientist", "hi": "डेटा साइंटिस्ट"},
    "ai_engineer": {"en": "AI / ML Engineer", "hi": "एआई / एमएल इंजीनियर"},
    "business_analyst": {"en": "Business / MIS Analyst", "hi": "बिज़नेस / एमआईएस एनालिस्ट"},
}
ALL = list(ROLES)
STAR = ["sets the situation and task briefly", "specific actions they personally took",
        "a concrete, ideally measurable result", "what they learned or would do differently"]


def Q(id, roles, type, en, hi, points):
    return {"id": id, "roles": roles, "type": type, "en": en, "hi": hi, "points": points}


QUESTIONS = [
    # ---------- openers (every role) ----------
    Q("intro_about", ALL, "intro", "Tell me a little about yourself and what draws you to this role.",
      "अपने बारे में थोड़ा बताइए, और यह रोल आपको क्यों आकर्षित करता है?",
      ["education and relevant skills in a few sentences", "one or two concrete experiences or projects",
       "a clear, genuine reason for wanting this role", "kept to about a minute, not a life story"]),
    Q("intro_project", ALL, "intro", "Walk me through one project you're proud of, from the problem to the result.",
      "किसी एक ऐसे प्रोजेक्ट के बारे में बताइए जिस पर आपको गर्व है, समस्या से लेकर नतीजे तक।",
      ["the problem and why it mattered", "data and tools used", "their own role and key decisions",
       "the outcome, with a number if possible"]),

    # ---------- behavioural (every role) ----------
    Q("beh_conflict", ALL, "behavioural", "Tell me about a time you disagreed with a teammate. How did you handle it?",
      "कोई ऐसा समय बताइए जब आपकी किसी साथी से असहमति हुई। आपने उसे कैसे संभाला?", STAR),
    Q("beh_deadline", ALL, "behavioural", "Describe a time you had to deliver under a tight deadline. What did you prioritise?",
      "कोई ऐसा समय बताइए जब आपको बहुत कम समय में काम पूरा करना पड़ा। आपने किस चीज़ को पहले रखा?", STAR),
    Q("beh_mistake", ALL, "behavioural", "Tell me about a mistake you made in your work and what you changed afterwards.",
      "अपने काम में हुई किसी गलती के बारे में बताइए, और उसके बाद आपने क्या बदला?", STAR),
    Q("beh_explain", ALL, "behavioural", "Tell me about a time you explained a technical result to someone non-technical.",
      "कोई ऐसा समय बताइए जब आपने किसी तकनीकी नतीजे को गैर-तकनीकी व्यक्ति को समझाया।", STAR),

    # ---------- Data Analyst ----------
    Q("da_joins", ["data_analyst", "business_analyst"], "technical",
      "Explain the difference between an INNER JOIN and a LEFT JOIN, with an example.",
      "INNER JOIN और LEFT JOIN में क्या फ़र्क है? एक उदाहरण के साथ समझाइए।",
      ["inner join keeps only rows that match in both tables", "left join keeps every row from the left table",
       "unmatched right-side columns become NULL", "a concrete example, such as customers with no orders"]),
    Q("da_window", ["data_analyst", "data_scientist"], "technical",
      "What is a window function in SQL, and when would you use one instead of GROUP BY?",
      "SQL में window function क्या होता है, और GROUP BY की जगह आप इसे कब इस्तेमाल करेंगे?",
      ["calculates across related rows without collapsing them", "OVER with PARTITION BY and ORDER BY",
       "examples: running total, RANK, LAG", "GROUP BY returns one row per group"]),
    Q("da_missing", ["data_analyst", "data_scientist"], "technical",
      "How do you handle missing values and outliers before an analysis?",
      "विश्लेषण से पहले आप missing values और outliers को कैसे संभालते हैं?",
      ["first find out why values are missing", "options: drop, impute (median, mode) or flag",
       "detect outliers with IQR, z-scores or plots", "decide using business context, not blind deletion",
       "document the choices"]),
    Q("da_dashboard", ["data_analyst", "business_analyst"], "technical",
      "How would you design a sales dashboard for regional managers?",
      "रीजनल मैनेजर्स के लिए आप सेल्स डैशबोर्ड कैसे डिज़ाइन करेंगे?",
      ["start from the decisions managers need to make", "a few clear KPIs: revenue, growth, margin, target vs actual",
       "filters and drill-down by region and time", "clean visuals without clutter", "data refresh and accuracy checks"]),
    Q("da_median", ["data_analyst"], "technical", "When is the median a better summary than the mean?",
      "औसत (mean) की जगह median कब बेहतर होता है?",
      ["skewed data or outliers", "the median is robust to extreme values",
       "examples: incomes, house prices, delivery times", "show the distribution or report both"]),
    Q("da_case_sales", ["data_analyst", "business_analyst"], "case",
      "Sales dropped 15% last month. How would you find out why?",
      "पिछले महीने सेल्स 15% गिर गई। आप इसकी वजह कैसे पता करेंगे?",
      ["check the data and definitions are right first", "break down by region, product, channel and customer segment",
       "compare with seasonality and last year", "look for events: pricing, stock-outs, campaigns",
       "end with likely causes and recommended actions"]),
    Q("da_case_campaign", ["data_analyst"], "case",
      "Marketing ran a new email campaign. How would you measure whether it worked?",
      "मार्केटिंग टीम ने नया ईमेल कैंपेन चलाया। आप कैसे मापेंगे कि वह काम किया या नहीं?",
      ["define the success metric, such as conversion or revenue per user", "a control group or A/B comparison",
       "enough sample size and statistical significance", "watch side effects like unsubscribes",
       "account for seasonality"]),

    # ---------- Data Scientist ----------
    Q("ds_overfit", ["data_scientist", "ai_engineer"], "technical",
      "What is overfitting, and how do you detect and prevent it?",
      "Overfitting क्या है, और आप इसे कैसे पहचानते और रोकते हैं?",
      ["the model learns noise and fails on new data", "detect with a train vs validation gap or cross-validation",
       "prevent with simpler models, regularisation, more data or early stopping"]),
    Q("ds_metrics", ["data_scientist"], "technical",
      "Your fraud model has 99% accuracy. Why might that be misleading, and what would you look at instead?",
      "आपके फ्रॉड मॉडल की accuracy 99% है। यह गुमराह करने वाला क्यों हो सकता है, और आप इसकी जगह क्या देखेंगे?",
      ["class imbalance: predicting 'no fraud' is already 99%", "precision, recall and F1",
       "PR-AUC or ROC-AUC and the confusion matrix", "the cost of each error type and the threshold"]),
    Q("ds_bias", ["data_scientist"], "technical", "Explain the bias–variance trade-off.",
      "Bias–variance trade-off को समझाइए।",
      ["bias: error from overly simple assumptions (underfitting)", "variance: sensitivity to the training data (overfitting)",
       "model complexity moves you between them", "aim for the lowest total error on unseen data"]),
    Q("ds_leakage", ["data_scientist", "ai_engineer"], "technical", "What is data leakage? Give an example.",
      "Data leakage क्या है? एक उदाहरण दीजिए।",
      ["training uses information not available at prediction time", "it inflates validation scores",
       "example: a feature derived from the target or from the future",
       "prevent with time-based splits and fitting preprocessing on training data only"]),
    Q("ds_features", ["data_scientist"], "technical", "How do you approach feature engineering for a tabular problem?",
      "टेबुलर डेटा की समस्या में आप feature engineering कैसे करते हैं?",
      ["start from domain understanding", "handle missing values and encode categories",
       "create ratios, date parts and aggregates", "avoid leakage", "validate with cross-validation and feature importance"]),
    Q("ds_case_churn", ["data_scientist"], "case",
      "A telecom company wants to reduce customer churn. How would you build a solution end to end?",
      "एक टेलीकॉम कंपनी ग्राहकों का churn कम करना चाहती है। आप शुरू से अंत तक समाधान कैसे बनाएँगे?",
      ["define churn and the prediction window", "data: usage, billing, complaints, tenure",
       "a model with a fitting metric such as recall or precision at the top", "explain the main drivers",
       "act on it: retention offers and measuring the uplift"]),
    Q("ds_case_forecast", ["data_scientist"], "case",
      "How would you forecast next month's demand for 500 products in a store chain?",
      "एक स्टोर चेन में 500 प्रोडक्ट्स की अगले महीने की मांग का forecast आप कैसे करेंगे?",
      ["understand granularity and seasonality", "start with a simple baseline such as seasonal naive",
       "models with lags, holidays and promotions", "backtest with MAPE or WAPE", "monitor and retrain"]),

    # ---------- AI / ML Engineer ----------
    Q("ai_rag", ["ai_engineer"], "technical",
      "What is retrieval-augmented generation, and when would you use it instead of fine-tuning?",
      "Retrieval-augmented generation (RAG) क्या है, और fine-tuning की जगह आप इसे कब इस्तेमाल करेंगे?",
      ["retrieve relevant documents and give them to the model as context", "best for private or changing knowledge and citations",
       "fine-tuning changes behaviour or style but is costly and goes stale", "parts: chunking, embeddings, vector search, reranking"]),
    Q("ai_hallucination", ["ai_engineer"], "technical", "How would you reduce hallucinations in an LLM application?",
      "किसी LLM एप्लिकेशन में hallucinations को आप कैसे कम करेंगे?",
      ["ground answers in retrieved data or tool results", "constrain the output with schemas and citations",
       "allow 'I don't know' and validate answers", "evaluation sets and monitoring", "narrow tasks and lower temperature"]),
    Q("ai_eval", ["ai_engineer"], "technical", "How do you evaluate an LLM-based feature before shipping it?",
      "किसी LLM-आधारित फ़ीचर को लॉन्च करने से पहले आप उसका मूल्यांकन कैसे करते हैं?",
      ["a task-specific test set of golden examples", "automated checks, including rubric-based LLM judges",
       "human review of edge cases", "track latency and cost", "regression tests and monitoring after launch"]),
    Q("ai_agents", ["ai_engineer"], "technical", "What is an AI agent with tool calling, and what can go wrong with it?",
      "Tool calling वाला AI agent क्या होता है, और उसमें क्या गलत हो सकता है?",
      ["the model chooses tools and arguments and loops until done", "examples: search, database, booking",
       "risks: wrong arguments, loops, prompt injection, unsafe actions",
       "mitigations: validation, allow-lists, step limits, human confirmation"]),
    Q("ai_embeddings", ["ai_engineer", "data_scientist"], "technical",
      "What are embeddings, and how is similarity search done with them?",
      "Embeddings क्या होते हैं, और उनसे similarity search कैसे किया जाता है?",
      ["vectors that capture meaning", "similar meaning gives nearby vectors", "cosine similarity or dot product",
       "vector indexes such as FAISS or HNSW", "uses: search, RAG, recommendations"]),
    Q("ai_case_support", ["ai_engineer"], "case",
      "Design an AI assistant that answers customer questions from a company's help documents.",
      "एक ऐसा AI असिस्टेंट डिज़ाइन कीजिए जो कंपनी के help documents से ग्राहकों के सवालों का जवाब दे।",
      ["ingest and chunk documents, embed into a vector store", "retrieve and rerank, answer with citations",
       "refuse out-of-scope questions and hand over to a human", "evaluation and a feedback loop",
       "latency, cost and privacy"]),
    Q("ai_case_latency", ["ai_engineer"], "case",
      "Your voice assistant takes six seconds to reply. How would you make it faster?",
      "आपका voice assistant जवाब देने में छह सेकंड लेता है। आप इसे तेज़ कैसे करेंगे?",
      ["measure each stage: speech-to-text, model, text-to-speech, network", "stream partial transcripts, tokens and audio",
       "smaller or faster models and shorter prompts", "run steps in parallel and cache", "set a latency budget and monitor it"]),

    # ---------- Business / MIS Analyst ----------
    Q("ba_kpi", ["business_analyst"], "technical", "What KPIs would you track for an e-commerce business, and why?",
      "किसी ई-कॉमर्स बिज़नेस के लिए आप कौन-से KPIs ट्रैक करेंगे, और क्यों?",
      ["revenue, orders and average order value", "traffic and conversion rate",
       "customer acquisition cost, repeat rate and lifetime value", "returns, cancellations and delivery time",
       "tie each KPI to a decision"]),
    Q("ba_excel", ["business_analyst"], "technical", "How would you use Excel to reconcile two reports that don't match?",
      "दो रिपोर्ट्स जो मेल नहीं खातीं, उन्हें Excel में आप कैसे reconcile करेंगे?",
      ["standardise keys and formats first", "XLOOKUP, INDEX-MATCH or a Power Query merge to find mismatches",
       "pivot tables to compare totals by group", "investigate and document each difference", "automate it for next time"]),
    Q("ba_requirements", ["business_analyst"], "technical", "How do you gather requirements from stakeholders for a new report?",
      "नई रिपोर्ट के लिए आप stakeholders से requirements कैसे इकट्ठा करते हैं?",
      ["identify the stakeholders and the decisions they make", "ask about questions, frequency and format",
       "define each metric and its data source", "share a mock-up and get feedback", "sign-off and iterate"]),
    Q("ba_mis", ["business_analyst"], "technical", "What makes a good MIS report for senior management?",
      "सीनियर मैनेजमेंट के लिए एक अच्छी MIS रिपोर्ट में क्या होना चाहिए?",
      ["concise: key metrics and exceptions", "trends against target and last period",
       "accurate, on time and consistent definitions", "a visual summary with drill-down", "short commentary with actions"]),
    Q("ba_pivot", ["business_analyst", "data_analyst"], "technical", "Explain how a pivot table works and give a business use.",
      "Pivot table कैसे काम करता है? एक बिज़नेस उदाहरण के साथ समझाइए।",
      ["groups rows and columns to summarise data", "aggregations: sum, count, average",
       "filters and slicers", "example: sales by region and month", "refreshes easily with new data"]),
    Q("ba_case_cost", ["business_analyst"], "case",
      "Operating costs rose 20% this quarter. How would you investigate and report it to management?",
      "इस तिमाही ऑपरेटिंग कॉस्ट 20% बढ़ गई। आप इसकी जाँच करके मैनेजमेंट को कैसे रिपोर्ट करेंगे?",
      ["break costs down by category, department and vendor", "compare with previous quarters and budget",
       "separate volume effects from price effects", "split one-offs from recurring costs",
       "a short summary of drivers with recommendations"]),
    Q("ba_case_process", ["business_analyst"], "case",
      "A team takes five days to process invoices. How would you find ways to speed it up?",
      "एक टीम को इनवॉइस प्रोसेस करने में पाँच दिन लगते हैं। आप इसे तेज़ करने के तरीके कैसे ढूँढेंगे?",
      ["map the current process and time each step", "find bottlenecks, rework and approval waits",
       "use data on volumes and error rates", "options: automation, templates, parallel approvals",
       "measure before and after"]),
]

_BY_ID = {q["id"]: q for q in QUESTIONS}
SHAPES = {"full": ["intro", "technical", "technical", "behavioural", "case"], "quick": ["intro", "technical", "behavioural"]}


def get(qid, custom=None):
    """A question from the bank, or from a job description's own questions (ids like jd_t1)."""
    for q in custom or []:
        if q["id"] == qid:
            return q
    return _BY_ID[qid]


def text(qid, lang, custom=None):
    q = get(qid, custom)
    return q["hi"] if lang == "hi" else q["en"]


def for_role(role):
    if role not in ROLES:
        raise KeyError(role)
    return [q for q in QUESTIONS if role in q["roles"]]


def plan(role, length="full", seed=None, custom=None):
    """Question ids for one interview: an opener, then technical, behavioural and case questions, no repeats.
    With a job description, the technical and case questions come from it; the opener and behavioural from the bank."""
    pool, rng, picked = for_role(role), random.Random(seed), []
    for kind in SHAPES.get(length, SHAPES["full"]):
        source = custom if custom and kind in ("technical", "case") else pool
        options = [q["id"] for q in source if q["type"] == kind and q["id"] not in picked] or \
                  [q["id"] for q in pool if q["type"] == kind and q["id"] not in picked]
        picked.append(rng.choice(options))
    return picked
