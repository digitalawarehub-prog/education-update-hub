# ==========================================================
# HTML Generator V4.1
# Part 1 : Imports + Configuration + Helpers
# ==========================================================

import re
import html
import json
import logging

from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import homepage
import category_generator
from url_utils import slugify as canonical_slug, post_site_url

logger = logging.getLogger("HTMLGeneratorV4")
logger.setLevel(logging.INFO)

# ==========================================================
# Configuration
# ==========================================================

BASE_URL = "https://educationupdatehub.in"

GA4_ID = "G-XRESX2YP1N"

TIMEZONE = ZoneInfo("Asia/Kolkata")

ROOT_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = ROOT_DIR / "generated" / "posts"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_IMAGE = "images/default-job.png"

INDEX_FILE = ROOT_DIR / "index.html"

CATEGORY_PAGES = {
    "नवीनतम सरकारी नौकरियां": "latest-jobs.html",
    "Recruitment": "latest-jobs.html",

    "Result": "result.html",
    "Results": "result.html",

    "Admit Card": "admit-card.html",

    "Answer Key": "answer-key.html",

    "Scholarship": "scholarship.html",

    "Syllabus": "syllabus.html",

    "Teaching Exams": "teaching-exams.html",

    "Entrance Exams": "entrance-exams.html",

    "Government Schemes": "government-schemes.html",

    "Banking Jobs": "banking-jobs.html",

    "Railway Jobs": "railway-jobs.html",

    "UPSC": "upsc.html",

    "SSC": "ssc.html",

    "CTET": "ctet.html",

    "UTET": "utet.html",

    "D.El.Ed": "deled.html",

    "Central Jobs": "central-government-jobs.html",

    "Uttarakhand Jobs": "uttarakhand-jobs.html",

    "Other State Jobs": "other-state-jobs.html"
}

# ==========================================================
# Helpers
# ==========================================================

def escape_html(text):
    if text is None:
        return ""
    return html.escape(str(text))


ENGLISH_SLUG_MAP = {"सरकारी":"government","नौकरी":"job","नौकरियां":"jobs","भर्ती":"recruitment","भर्तियां":"recruitments","रिक्ति":"vacancy","रिक्तियां":"vacancies","अधिसूचना":"notification","प्रवेश":"admit","पत्र":"card","परिणाम":"result","उत्तर":"answer","कुंजी":"key","छात्रवृत्ति":"scholarship","परीक्षा":"exam","पाठ्यक्रम":"syllabus","शिक्षक":"teacher","पुलिस":"police","वन":"forest","विभाग":"department","केंद्र":"central","राज्य":"state","उत्तराखंड":"uttarakhand","ऑनलाइन":"online","आवेदन":"application","अंतिम":"last","तिथि":"date"}

def generate_slug(title, job=None):
    """Use one collision-resistant slug algorithm everywhere in the site."""
    return canonical_slug(title, job or {})


# ==========================================================
# Strict Freshness / Active Job Filter
# ==========================================================

ACTIVE_CATEGORIES = {
    "latest jobs", "recruitment", "banking jobs", "railway jobs",
    "upsc", "ssc", "teacher recruitment", "uttarakhand jobs",
    "central jobs", "central government jobs", "other state jobs",
    "up jobs", "up government jobs", "bihar jobs", "rajasthan jobs",
    "mp jobs", "forest jobs", "police jobs", "government jobs",
}

NON_JOB_CATEGORIES = {
    "result", "results", "admit card", "answer key", "scholarship",
    "syllabus", "teaching exams", "entrance exams", "government schemes",
    "ctet", "utet", "d.el.ed", "deled",
}

NOISE_TITLES = {
    "apply online", "apply now", "recruitment", "recruitments",
    "recruitment notices", "application forms", "application form",
    "apply links", "recruitment/admission links", "results", "answer keys",
    "question bank online exam", "forget password", "login", "home",
    "vacancy", "vacancies", "vacancy/nia", "vacancy position",
    "download interview letter", "download hindi notification",
    "download guidelines for candidates for filling up online application",
}

MONTHS = {
    "january":1,"jan":1,"february":2,"feb":2,"march":3,"mar":3,
    "april":4,"apr":4,"may":5,"june":6,"jun":6,"july":7,"jul":7,
    "august":8,"aug":8,"september":9,"sep":9,"sept":9,
    "october":10,"oct":10,"november":11,"nov":11,"december":12,"dec":12,
}


def _parse_date(value):
    if not value:
        return None
    text=re.sub(r"\s+", " ", str(value).strip())
    m=re.match(r"^(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})[T ]", text)
    if m:
        try:return datetime(int(m.group(1)),int(m.group(2)),int(m.group(3))).date()
        except ValueError:pass
    m=re.search(r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b", text)
    if m:
        try:return datetime(int(m.group(1)),int(m.group(2)),int(m.group(3))).date()
        except ValueError:pass
    m=re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](20\d{2})\b", text)
    if m:
        try:return datetime(int(m.group(3)),int(m.group(2)),int(m.group(1))).date()
        except ValueError:pass
    mp="|".join(sorted(MONTHS,key=len,reverse=True))
    m=re.search(rf"\b(\d{{1,2}})\s+({mp})\.?\s+(20\d{{2}})\b",text,re.I)
    if m:
        try:return datetime(int(m.group(3)),MONTHS[m.group(2).lower().rstrip('.')],int(m.group(1))).date()
        except ValueError:pass
    m=re.search(rf"\b({mp})\.?\s+(\d{{1,2}}),?\s+(20\d{{2}})\b",text,re.I)
    if m:
        try:return datetime(int(m.group(3)),MONTHS[m.group(1).lower().rstrip('.')],int(m.group(2))).date()
        except ValueError:pass
    return None


def _deadline(job):
    for key in ("last_date","deadline","application_last_date","last_date_to_apply","closing_date","application_deadline"):
        dt=_parse_date(job.get(key))
        if dt:return dt
    text=" ".join(str(job.get(k, "")) for k in ("title","description","content","last_date","summary"))
    patterns=[
        r"(?:last\s*date(?:\s*to\s*apply)?|application\s*(?:last\s*)?date|deadline|closing\s*date|registration\s*(?:last\s*)?date|apply\s*(?:online\s*)?(?:till|by|before))\s*[:\-–]?\s*([^|<;]{3,70})",
        r"(?:अंतिम\s*तिथि|अंतिम\s*तारीख|आवेदन\s*की\s*अंतिम\s*तिथि|आवेदन\s*की\s*अंतिम\s*तारीख)\s*[:\-–]?\s*([^|<;]{3,70})",
    ]
    for pattern in patterns:
        m=re.search(pattern,text,re.I)
        if m:
            dt=_parse_date(m.group(1))
            if dt:return dt
    return None


def _publication_date(job):
    for key in ("publish_date","published_date","date_published","posted_date","notification_date","date"):
        dt=_parse_date(job.get(key))
        if dt:return dt
    return None


def _year_in_record(job):
    text=" ".join(str(job.get(k,"")) for k in ("title","year","tags","keywords"))
    years=[int(y) for y in re.findall(r"\b(20\d{2})\b",text)]
    return max(years) if years else None


def _noise_job(job):
    title=re.sub(r"\s+"," ",str(job.get("title","")).strip()).lower()
    return (not title) or title in NOISE_TITLES


def is_active_job(job):
    if _noise_job(job):
        return False
    category=str(job.get("category","नवीनतम सरकारी नौकरियां")).strip().lower()
    deadline=_deadline(job)
    today=datetime.now(TIMEZONE).date()

    # 1) An explicit deadline is the strongest signal.
    #    A future/today deadline stays active; an expired deadline does not.
    if deadline:
        return deadline >= today

    # 2) Current-year records can still be valid even when the source
    #    did not expose a separate last-date field. This is important for
    #    the existing database: Fresh=0 does NOT mean all database jobs are old.
    year=_year_in_record(job)
    if year:
        if year < today.year:
            return False
        if year == today.year:
            return True

    # 3) Scraper timestamp is important for admit-card/result notices where
    #    no application deadline exists.
    for key in ("scraped_at", "publish_date", "published_date", "date_published", "posted_date", "notification_date", "date"):
        raw = job.get(key)
        if raw:
            dt = _parse_date(raw)
            if dt:
                return dt >= today-timedelta(days=90)

    # 4) If publication date is available, retain reasonably recent updates.
    pub=_publication_date(job)
    if pub:
        return pub >= today-timedelta(days=120)

    return False


def filter_active_jobs(jobs):
    active=[]
    noise=0
    stale=0
    for job in jobs:
        if is_active_job(job):
            active.append(job)
        else:
            if _noise_job(job): noise += 1
            else: stale += 1
    logger.info(
        "ACTIVE JOB FILTER | Input=%d | Active=%d | Removed=%d | Noise=%d | Expired/Old/No-date=%d",
        len(jobs),len(active),len(jobs)-len(active),noise,stale
    )
    return active


def filter_public_jobs(jobs):
    """Keep manually authored content; publish automated pages only after QA."""
    public = []
    removed = 0
    try:
        from quality_gate import is_publishable
    except Exception:
        is_publishable = None
    for job in jobs or []:
        title = str(job.get("title", "")).strip()
        category = str(job.get("category", "")).strip().lower()
        if (not title or title.lower() in NOISE_TITLES or category == "unknown" or
                job.get("is_valid_post") is False):
            removed += 1
            continue
        if job.get("ai_generated") or job.get("ai_model"):
            if is_publishable is None or not is_publishable(job):
                removed += 1
                continue
        public.append(job)
    logger.info("PUBLIC POST FILTER | Input=%d | Public=%d | Removed=%d", len(jobs or []), len(public), removed)
    return public

# ==========================================================
# Remove Stale Auto-Generated Posts
# ==========================================================

def cleanup_stale_generated_posts(all_jobs, active_jobs):
    active_slugs = {generate_slug(str(j.get("title", "")), j) for j in active_jobs if j.get("title")}
    stale_slugs = set()
    for job in all_jobs:
        title = str(job.get("title", "")).strip()
        if title:
            slug = generate_slug(title, job)
            if slug and slug not in active_slugs:
                stale_slugs.add(slug)
    removed = 0
    for slug in stale_slugs:
        path = OUTPUT_DIR / f"{slug}.html"
        if path.exists():
            try:
                path.unlink()
                removed += 1
            except Exception:
                logger.exception("Unable to remove stale post: %s", path)
    logger.info("STALE POST CLEANUP | Candidates=%d | Removed=%d", len(stale_slugs), removed)
    return removed

# ==========================================================
# Hindi Content
# ==========================================================

TITLE_REPLACEMENTS=[
    ("Government Jobs","सरकारी नौकरियां"),("Government Job","सरकारी नौकरी"),
    ("Recruitment","भर्ती"),("Recruitments","भर्तियां"),("Vacancies","रिक्तियां"),("Vacancy","रिक्ति"),
    ("Notification","अधिसूचना"),("Admit Card","प्रवेश पत्र"),("Answer Key","उत्तर कुंजी"),("Answer Keys","उत्तर कुंजी"),
    ("Results","परिणाम"),("Result","परिणाम"),("Scholarship","छात्रवृत्ति"),("Teacher","शिक्षक"),("Teachers","शिक्षक"),
    ("Police","पुलिस"),("Forest","वन"),("Jobs","नौकरियां"),("Job","नौकरी"),("Apply Online","ऑनलाइन आवेदन"),
    ("Online Application","ऑनलाइन आवेदन"),("Last Date","अंतिम तिथि"),("Examination","परीक्षा"),("Exam","परीक्षा"),
    ("Qualification","योग्यता"),("Salary","वेतन"),("Recruitment Details","भर्ती विवरण"),
]

CATEGORY_HI={
    "latest jobs":"नवीनतम सरकारी नौकरियां","recruitment":"सरकारी भर्ती","result":"परिणाम","results":"परिणाम",
    "admit card":"प्रवेश पत्र","answer key":"उत्तर कुंजी","scholarship":"छात्रवृत्ति","syllabus":"पाठ्यक्रम",
    "teaching exams":"शिक्षक परीक्षाएं","entrance exams":"प्रवेश परीक्षाएं","banking jobs":"बैंकिंग नौकरियां",
    "railway jobs":"रेलवे नौकरियां","upsc":"UPSC","ssc":"SSC","central jobs":"केंद्र सरकार की नौकरियां",
    "central government jobs":"केंद्र सरकार की नौकरियां","uttarakhand jobs":"उत्तराखंड सरकारी नौकरियां",
    "other state jobs":"अन्य राज्य सरकारी नौकरियां","government schemes":"सरकारी योजनाएं",
}


def hindi_title(title):
    text=str(title or "").strip()
    for old,new in TITLE_REPLACEMENTS:
        text=re.sub(rf"\b{re.escape(old)}\b",new,text,flags=re.I)
    return text or "सरकारी नौकरी अपडेट"


def hindi_category(category):
    raw=str(category or "नवीनतम सरकारी नौकरियां").strip()
    return CATEGORY_HI.get(raw.lower(),hindi_title(raw))


def hindi_summary(job):
    title=hindi_title(job.get("title","सरकारी नौकरी"))
    deadline=_deadline(job)
    if deadline:
        return f"{title} के संबंध में नवीनतम जानकारी यहां दी गई है। इस पोस्ट में पद, योग्यता, वेतन, महत्वपूर्ण तिथियां और आवेदन प्रक्रिया की जानकारी दी गई है। इच्छुक अभ्यर्थी आवेदन करने से पहले आधिकारिक अधिसूचना अवश्य पढ़ें। आवेदन की अंतिम तिथि {deadline.strftime('%d-%m-%Y')} है।"
    return f"{title} के संबंध में महत्वपूर्ण जानकारी इस पोस्ट में दी गई है। अभ्यर्थी पद, योग्यता, वेतन और आवेदन प्रक्रिया की जानकारी देखकर आधिकारिक वेबसाइट पर उपलब्ध अधिसूचना के अनुसार आगे की प्रक्रिया पूरी करें।"


# ==========================================================
# Language-aware post content
# ==========================================================

LANGUAGE_LABELS = {
    "hi": {
        "home":"होम", "published":"प्रकाशित", "details":"भर्ती विवरण", "category":"श्रेणी",
        "department":"विभाग", "vacancy":"पदों की संख्या", "qualification":"शैक्षणिक योग्यता",
        "salary":"वेतनमान", "age_limit":"आयु सीमा", "application_fee":"आवेदन शुल्क", "selection_process":"चयन प्रक्रिया", "exam_date":"परीक्षा तिथि", "application_start_date":"आवेदन प्रारंभ", "last_date":"अंतिम तिथि", "apply":"ऑनलाइन आवेदन करें",
        "notification":"आधिकारिक अधिसूचना डाउनलोड करें", "official":"आधिकारिक वेबसाइट",
        "not_available":"उपलब्ध नहीं", "check_notification":"आधिकारिक अधिसूचना देखें",
    },
    "ta": {
        "home":"முகப்பு", "published":"வெளியிடப்பட்டது", "details":"ஆட்சேர்ப்பு விவரங்கள்", "category":"வகை",
        "department":"துறை", "vacancy":"காலியிடங்கள்", "qualification":"கல்வித் தகுதி",
        "salary":"சம்பளம்", "last_date":"கடைசி தேதி", "apply":"ஆன்லைனில் விண்ணப்பிக்கவும்",
        "notification":"அதிகாரப்பூர்வ அறிவிப்பைப் பதிவிறக்கவும்", "official":"அதிகாரப்பூர்வ இணையதளம்",
        "not_available":"கிடைக்கவில்லை", "check_notification":"அதிகாரப்பூர்வ அறிவிப்பைப் பார்க்கவும்",
    },
    "te": {
        "home":"హోమ్", "published":"ప్రచురణ తేదీ", "details":"నియామక వివరాలు", "category":"వర్గం",
        "department":"శాఖ", "vacancy":"ఖాళీల సంఖ్య", "qualification":"విద్యార్హత",
        "salary":"వేతనం", "last_date":"చివరి తేదీ", "apply":"ఆన్‌లైన్‌లో దరఖాస్తు చేయండి",
        "notification":"అధికారిక నోటిఫికేషన్ డౌన్‌లోడ్ చేయండి", "official":"అధికారిక వెబ్‌సైట్",
        "not_available":"అందుబాటులో లేదు", "check_notification":"అధికారిక నోటిఫికేషన్ చూడండి",
    },
    "bn": {
        "home":"হোম", "published":"প্রকাশিত", "details":"নিয়োগের বিবরণ", "category":"বিভাগ",
        "department":"দপ্তর", "vacancy":"শূন্যপদ", "qualification":"শিক্ষাগত যোগ্যতা",
        "salary":"বেতন", "last_date":"শেষ তারিখ", "apply":"অনলাইনে আবেদন করুন",
        "notification":"অফিসিয়াল বিজ্ঞপ্তি ডাউনলোড করুন", "official":"অফিসিয়াল ওয়েবসাইট",
        "not_available":"উপলব্ধ নয়", "check_notification":"অফিসিয়াল বিজ্ঞপ্তি দেখুন",
    },
    "gu": {
        "home":"હોમ", "published":"પ્રકાશિત", "details":"ભરતીની વિગતો", "category":"શ્રેણી",
        "department":"વિભાગ", "vacancy":"ખાલી જગ્યાઓ", "qualification":"શૈક્ષણિક લાયકાત",
        "salary":"પગાર", "last_date":"છેલ્લી તારીખ", "apply":"ઓનલાઇન અરજી કરો",
        "notification":"સત્તાવાર સૂચના ડાઉનલોડ કરો", "official":"સત્તાવાર વેબસાઇટ",
        "not_available":"ઉપલબ્ધ નથી", "check_notification":"સત્તાવાર સૂચના જુઓ",
    },
    "kn": {
        "home":"ಮುಖಪುಟ", "published":"ಪ್ರಕಟಿಸಲಾಗಿದೆ", "details":"ನೇಮಕಾತಿ ವಿವರಗಳು", "category":"ವರ್ಗ",
        "department":"ಇಲಾಖೆ", "vacancy":"ಖಾಲಿ ಹುದ್ದೆಗಳು", "qualification":"ಶೈಕ್ಷಣಿಕ ಅರ್ಹತೆ",
        "salary":"ವೇತನ", "last_date":"ಕೊನೆಯ ದಿನಾಂಕ", "apply":"ಆನ್‌ಲೈನ್‌ನಲ್ಲಿ ಅರ್ಜಿ ಸಲ್ಲಿಸಿ",
        "notification":"ಅಧಿಕೃತ ಅಧಿಸೂಚನೆ ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ", "official":"ಅಧಿಕೃತ ವೆಬ್‌ಸೈಟ್",
        "not_available":"ಲಭ್ಯವಿಲ್ಲ", "check_notification":"ಅಧಿಕೃತ ಅಧಿಸೂಚನೆಯನ್ನು ನೋಡಿ",
    },
    "ml": {
        "home":"ഹോം", "published":"പ്രസിദ്ധീകരിച്ചത്", "details":"റിക്രൂട്ട്മെന്റ് വിശദാംശങ്ങൾ", "category":"വിഭാഗം",
        "department":"വകുപ്പ്", "vacancy":"ഒഴിവുകൾ", "qualification":"വിദ്യാഭ്യാസ യോഗ്യത",
        "salary":"ശമ്പളം", "last_date":"അവസാന തീയതി", "apply":"ഓൺലൈനായി അപേക്ഷിക്കുക",
        "notification":"ഔദ്യോഗിക വിജ്ഞാപനം ഡൗൺലോഡ് ചെയ്യുക", "official":"ഔദ്യോഗിക വെബ്സൈറ്റ്",
        "not_available":"ലഭ്യമല്ല", "check_notification":"ഔദ്യോഗിക വിജ്ഞാപനം കാണുക",
    },
    "mr": {
        "home":"मुख्यपृष्ठ", "published":"प्रकाशित", "details":"भरतीचा तपशील", "category":"श्रेणी",
        "department":"विभाग", "vacancy":"रिक्त पदे", "qualification":"शैक्षणिक पात्रता",
        "salary":"वेतन", "last_date":"अंतिम तारीख", "apply":"ऑनलाइन अर्ज करा",
        "notification":"अधिकृत अधिसूचना डाउनलोड करा", "official":"अधिकृत वेबसाइट",
        "not_available":"उपलब्ध नाही", "check_notification":"अधिकृत अधिसूचना पहा",
    },
    "pa": {
        "home":"ਮੁੱਖ ਪੰਨਾ", "published":"ਪ੍ਰਕਾਸ਼ਿਤ", "details":"ਭਰਤੀ ਵੇਰਵੇ", "category":"ਸ਼੍ਰੇਣੀ",
        "department":"ਵਿਭਾਗ", "vacancy":"ਖਾਲੀ ਅਸਾਮੀਆਂ", "qualification":"ਵਿਦਿਅਕ ਯੋਗਤਾ",
        "salary":"ਤਨਖਾਹ", "last_date":"ਆਖਰੀ ਮਿਤੀ", "apply":"ਆਨਲਾਈਨ ਅਰਜ਼ੀ ਦਿਓ",
        "notification":"ਅਧਿਕਾਰਤ ਨੋਟੀਫਿਕੇਸ਼ਨ ਡਾਊਨਲੋਡ ਕਰੋ", "official":"ਅਧਿਕਾਰਤ ਵੈੱਬਸਾਈਟ",
        "not_available":"ਉਪਲਬਧ ਨਹੀਂ", "check_notification":"ਅਧਿਕਾਰਤ ਨੋਟੀਫਿਕੇਸ਼ਨ ਵੇਖੋ",
    },
    "or": {
        "home":"ମୂଳପୃଷ୍ଠା", "published":"ପ୍ରକାଶିତ", "details":"ନିଯୁକ୍ତି ବିବରଣୀ", "category":"ଶ୍ରେଣୀ",
        "department":"ବିଭାଗ", "vacancy":"ଖାଲି ପଦବୀ", "qualification":"ଶିକ୍ଷାଗତ ଯୋଗ୍ୟତା",
        "salary":"ବେତନ", "last_date":"ଶେଷ ତାରିଖ", "apply":"ଅନଲାଇନରେ ଆବେଦନ କରନ୍ତୁ",
        "notification":"ଅଧିକାରିକ ବିଜ୍ଞପ୍ତି ଡାଉନଲୋଡ୍ କରନ୍ତୁ", "official":"ଅଧିକାରିକ ୱେବସାଇଟ୍",
        "not_available":"ଉପଲବ୍ଧ ନାହିଁ", "check_notification":"ଅଧିକାରିକ ବିଜ୍ଞପ୍ତି ଦେଖନ୍ତୁ",
    },
}

SCRIPT_RANGES = {
    "hi": re.compile(r"[\u0900-\u097F]"),
    "bn": re.compile(r"[\u0980-\u09FF]"),
    "gu": re.compile(r"[\u0A80-\u0AFF]"),
    "pa": re.compile(r"[\u0A00-\u0A7F]"),
    "or": re.compile(r"[\u0B00-\u0B7F]"),
    "ta": re.compile(r"[\u0B80-\u0BFF]"),
    "te": re.compile(r"[\u0C00-\u0C7F]"),
    "kn": re.compile(r"[\u0C80-\u0CFF]"),
    "ml": re.compile(r"[\u0D00-\u0D7F]"),
}

# Common English phrases used in scraped fields. These are deliberately
# conservative so organization names, qualifications and numeric data are not damaged.
EN_HI_VALUE_MAP = {
    "government":"सरकारी विभाग", "government of india":"भारत सरकार", "central government":"केंद्र सरकार",
    "state government":"राज्य सरकार", "department":"विभाग", "recruitment":"भर्ती", "application":"आवेदन",
    "online application":"ऑनलाइन आवेदन", "apply online":"ऑनलाइन आवेदन", "last date to apply":"आवेदन की अंतिम तिथि",
    "last date":"अंतिम तिथि", "deadline":"अंतिम तिथि", "closing date":"अंतिम तिथि", "qualification":"शैक्षणिक योग्यता",
    "educational qualification":"शैक्षणिक योग्यता", "eligibility":"पात्रता", "vacancy":"रिक्ति", "vacancies":"रिक्तियां",
    "total posts":"कुल पद", "posts":"पद", "post":"पद", "salary":"वेतन", "pay scale":"वेतनमान",
    "pay level":"वेतन स्तर", "remuneration":"मानदेय", "selection process":"चयन प्रक्रिया", "selection":"चयन",
    "written exam":"लिखित परीक्षा", "computer based test":"कंप्यूटर आधारित परीक्षा", "interview":"साक्षात्कार",
    "document verification":"दस्तावेज सत्यापन", "age limit":"आयु सीमा", "experience":"अनुभव", "years":"वर्ष",
    "year":"वर्ष", "months":"माह", "month":"माह", "days":"दिन", "day":"दिन", "graduate":"स्नातक",
    "graduation":"स्नातक", "post graduate":"स्नातकोत्तर", "post graduation":"स्नातकोत्तर", "diploma":"डिप्लोमा",
    "intermediate":"इंटरमीडिएट", "high school":"हाई स्कूल", "recognized university":"मान्यता प्राप्त विश्वविद्यालय",
    "recognized board":"मान्यता प्राप्त बोर्ड", "candidates":"अभ्यर्थी", "candidate":"अभ्यर्थी", "official website":"आधिकारिक वेबसाइट",
    "official notification":"आधिकारिक अधिसूचना", "notification":"अधिसूचना", "result":"परिणाम", "results":"परिणाम",
    "answer key":"उत्तर कुंजी", "admit card":"प्रवेश पत्र", "exam":"परीक्षा", "examination":"परीक्षा",
    "application fee":"आवेदन शुल्क", "fee":"शुल्क", "general":"सामान्य", "job location":"नौकरी का स्थान",
    "online":"ऑनलाइन", "offline":"ऑफलाइन", "important dates":"महत्वपूर्ण तिथियां", "notification date":"अधिसूचना जारी होने की तिथि",
    "in":"में", "with":"के साथ", "for":"के लिए", "from":"से", "to":"तक", "and":"और", "or":"या",
    "engineering":"इंजीनियरिंग", "technology":"प्रौद्योगिकी", "science":"विज्ञान", "commerce":"वाणिज्य",
    "arts":"कला", "law":"कानून", "medical":"चिकित्सा", "nursing":"नर्सिंग", "pharmacy":"फार्मेसी",
    "computer science":"कंप्यूटर विज्ञान", "information technology":"सूचना प्रौद्योगिकी", "management":"प्रबंधन",
    "administration":"प्रशासन", "finance":"वित्त", "accounting":"लेखांकन", "human resources":"मानव संसाधन",
    "recognized":"मान्यता प्राप्त", "university":"विश्वविद्यालय", "college":"महाविद्यालय", "board":"बोर्ड",
    "minimum":"न्यूनतम", "maximum":"अधिकतम", "required":"आवश्यक", "must":"अनिवार्य", "should":"चाहिए",
    "age":"आयु", "between":"के बीच", "before":"से पहले", "after":"के बाद", "until":"तक", "till":"तक",
    "not mentioned":"उल्लेख नहीं किया गया", "not available":"उपलब्ध नहीं", "check official notification":"आधिकारिक अधिसूचना देखें",
}


def detect_content_language(job):
    """Return the dominant script/language of the scraped notification text."""
    text = " ".join(str(job.get(k, "") or "") for k in (
        "notification_text", "notification_content", "content", "description", "summary", "title", "department",
        "qualification", "eligibility", "salary", "last_date"
    ))
    counts = {lang: len(rx.findall(text)) for lang, rx in SCRIPT_RANGES.items()}
    best = max(counts, key=counts.get) if counts else "hi"
    if counts.get(best, 0) >= 2:
        return best
    # English/Latin source is intentionally converted to Hindi.
    return "hi"


def localized_labels(job):
    return LANGUAGE_LABELS.get(detect_content_language(job), LANGUAGE_LABELS["hi"])


def _english_to_hindi(text):
    value = str(text or "")
    for old, new in sorted(EN_HI_VALUE_MAP.items(), key=lambda x: len(x[0]), reverse=True):
        value = re.sub(rf"(?<![A-Za-z]){re.escape(old)}(?![A-Za-z])", new, value, flags=re.I)
    value = re.sub(r"\bper\s+(?:annum|year)\b", "प्रति वर्ष", value, flags=re.I)
    value = re.sub(r"\bmonths?\b", "माह", value, flags=re.I)
    value = re.sub(r"\byears?\b", "वर्ष", value, flags=re.I)
    value = re.sub(r"\bposts?\b", "पद", value, flags=re.I)
    value = re.sub(r"\bvacancies\b", "रिक्तियां", value, flags=re.I)
    return value.strip()


def localize_value(value, job, default):
    text = str(value or "").strip()
    if not text or text.lower() in {"not mentioned", "not available", "n/a", "na", "none", "null"}:
        return default
    lang = detect_content_language(job)
    if lang == "hi":
        return _english_to_hindi(text)
    # For a regional-language notification, preserve the source wording.
    # Only translate common English field phrases when the value itself is clearly English.
    if re.search(r"[A-Za-z]", text) and not any(rx.search(text) for l, rx in SCRIPT_RANGES.items() if l != "hi"):
        regional_common = {
            "ta":{"government":"அரசு","department":"துறை","qualification":"கல்வித் தகுதி","salary":"சம்பளம்","vacancy":"காலியிடங்கள்","last date":"கடைசி தேதி","not available":"கிடைக்கவில்லை"},
            "te":{"government":"ప్రభుత్వం","department":"శాఖ","qualification":"విద్యార్హత","salary":"వేతనం","vacancy":"ఖాళీలు","last date":"చివరి తేదీ","not available":"అందుబాటులో లేదు"},
            "bn":{"government":"সরকারি","department":"দপ্তর","qualification":"শিক্ষাগত যোগ্যতা","salary":"বেতন","vacancy":"শূন্যপদ","last date":"শেষ তারিখ","not available":"উপলব্ধ নয়"},
            "gu":{"government":"સરકારી","department":"વિભાગ","qualification":"શૈક્ષણિક લાયકાત","salary":"પગાર","vacancy":"ખાલી જગ્યાઓ","last date":"છેલ્લી તારીખ","not available":"ઉપલબ્ધ નથી"},
            "kn":{"government":"ಸರ್ಕಾರಿ","department":"ಇಲಾಖೆ","qualification":"ಶೈಕ್ಷಣಿಕ ಅರ್ಹತೆ","salary":"ವೇತನ","vacancy":"ಖಾಲಿ ಹುದ್ದೆಗಳು","last date":"ಕೊನೆಯ ದಿನಾಂಕ","not available":"ಲಭ್ಯವಿಲ್ಲ"},
            "ml":{"government":"സർക്കാർ","department":"വകുപ്പ്","qualification":"വിദ്യാഭ്യാസ യോഗ്യത","salary":"ശമ്പളം","vacancy":"ഒഴിവുകൾ","last date":"അവസാന തീയതി","not available":"ലഭ്യമല്ല"},
            "mr":{"government":"सरकारी","department":"विभाग","qualification":"शैक्षणिक पात्रता","salary":"वेतन","vacancy":"रिक्त पदे","last date":"अंतिम तारीख","not available":"उपलब्ध नाही"},
            "pa":{"government":"ਸਰਕਾਰੀ","department":"ਵਿਭਾਗ","qualification":"ਵਿਦਿਅਕ ਯੋਗਤਾ","salary":"ਤਨਖਾਹ","vacancy":"ਖਾਲੀ ਅਸਾਮੀਆਂ","last date":"ਆਖਰੀ ਮਿਤੀ","not available":"ਉਪਲਬਧ ਨਹੀਂ"},
            "or":{"government":"ସରକାରୀ","department":"ବିଭାଗ","qualification":"ଶିକ୍ଷାଗତ ଯୋଗ୍ୟତା","salary":"ବେତନ","vacancy":"ଖାଲି ପଦବୀ","last date":"ଶେଷ ତାରିଖ","not available":"ଉପଲବ୍ଧ ନାହିଁ"},
        }.get(lang, {})
        for old, new in sorted(regional_common.items(), key=lambda x: len(x[0]), reverse=True):
            text = re.sub(rf"\b{re.escape(old)}\b", new, text, flags=re.I)
    return text


def localized_title(job):
    # English/Latin titles are converted to Hindi; regional titles remain regional.
    return hindi_title(job.get("title", "सरकारी नौकरी अपडेट")) if detect_content_language(job) == "hi" else str(job.get("title", "सरकारी नौकरी अपडेट")).strip()


def localized_category(job):
    raw = str(job.get("category", "नवीनतम सरकारी नौकरियां") or "").strip()
    lang = detect_content_language(job)
    if lang == "hi":
        return hindi_category(raw)
    labels = localized_labels(job)
    mapping = {
        "ta":"அரசு வேலைகள்", "te":"ప్రభుత్వ ఉద్యోగాలు", "bn":"সরকারি চাকরি", "gu":"સરકારી નોકરીઓ",
        "kn":"ಸರ್ಕಾರಿ ಉದ್ಯೋಗಗಳು", "ml":"സർക്കാർ ജോലികൾ", "mr":"सरकारी नोकऱ्या", "pa":"ਸਰਕਾਰੀ ਨੌਕਰੀਆਂ", "or":"ସରକାରୀ ଚାକିରି",
    }
    return mapping.get(lang, raw)


def localized_summary(job):
    lang = detect_content_language(job)
    title = localized_title(job)
    deadline = _deadline(job)
    if lang == "hi":
        if deadline:
            return f"{title} के संबंध में नवीनतम जानकारी यहां दी गई है। इस पोस्ट में पद, योग्यता, वेतन, महत्वपूर्ण तिथियां और आवेदन प्रक्रिया की जानकारी दी गई है। इच्छुक अभ्यर्थी आवेदन करने से पहले आधिकारिक अधिसूचना अवश्य पढ़ें। आवेदन की अंतिम तिथि {deadline.strftime('%d-%m-%Y')} है।"
        return f"{title} के संबंध में महत्वपूर्ण जानकारी इस पोस्ट में दी गई है। अभ्यर्थी पद, योग्यता, वेतन और आवेदन प्रक्रिया की जानकारी देखकर आधिकारिक वेबसाइट पर उपलब्ध अधिसूचना के अनुसार आगे की प्रक्रिया पूरी करें।"
    # If the source is already in an Indian regional language, keep the source text.
    source = str(job.get("description") or job.get("summary") or "").strip()
    if source:
        return source
    return str(job.get("title", "")).strip()

def hindi_detail(value, default="अधिसूचना देखें"):
    text=str(value or "").strip()
    if not text or text.lower() in {"not mentioned","not available","check official notification","check notification","n/a"}:
        return default
    return text

def get_image(job):
    return (
        job.get("featured_image")
        or job.get("thumbnail")
        or job.get("image")
        or DEFAULT_IMAGE
    )


def generate_meta_description(job):
    title = localized_title(job)
    deadline = _deadline(job)
    suffix = f" अंतिम तिथि {deadline.strftime('%d-%m-%Y')}।" if deadline else " महत्वपूर्ण तिथियां और आवेदन प्रक्रिया देखें।"
    return (f"{title} भर्ती की पूरी जानकारी, योग्यता, रिक्तियां, वेतन, आवेदन प्रक्रिया और आधिकारिक अधिसूचना की जानकारी यहां देखें।" + suffix)[:160]


def canonical_url(slug):
    return f"{BASE_URL}/generated/posts/{slug}.html"


def published_date(job=None):
    """Return the source/notification date; never use workflow run date for old posts."""
    job = job or {}
    candidates = [
        job.get("notification_date"),
        job.get("publish_date"),
        job.get("published_date"),
        job.get("date_published"),
        job.get("source_date"),
    ]
    text = " ".join(str(job.get(k, "")) for k in ("title", "description", "content"))
    patterns = [
        r"(?:dated|date\s*of\s*advertisement|advertisement\s*dated|notification\s*dated)\s*[:\-–]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        r"(?:दिनांक|दिनांकित|विज्ञापन\s*दिनांक|अधिसूचना\s*दिनांक)\s*[:\-–]?\s*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
    ]
    for value in candidates:
        value = str(value or "").strip()
        if value:
            m = re.search(r"(\d{4})[-/]?(\d{1,2})[-/]?(\d{1,2})", value)
            if m:
                return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
            m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", value)
            if m:
                y = int(m.group(3)); y += 2000 if y < 100 else 0
                return f"{y:04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    for pattern in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            d, mth, y = re.split(r"[/-]", m.group(1))
            y = int(y); y += 2000 if y < 100 else 0
            return f"{y:04d}-{int(mth):02d}-{int(d):02d}"
    # Fallback only for genuinely new records that have no source date.
    return "उपलब्ध नहीं"


def breadcrumb(job):

    category = job.get("category", "नवीनतम सरकारी नौकरियां")

    page = CATEGORY_PAGES.get(
        category,
        "latest-jobs.html"
    )

    return [
        {
            "name": "होम",
            "url": BASE_URL
        },
        {
            "name": category,
            "url": f"{BASE_URL}/{page}"
        },
        {
            "name": job.get("title", ""),
            "url": canonical_url(
                generate_slug(job.get("title", ""), job)
            )
        }
    ]


logger.info("HTML Generator V4.1 Part 1 Loaded Successfully")
# ==========================================================
# Part 2 : HTML Head + SEO + Schema
# ==========================================================

def build_html_head(job):

    title = escape_html(localized_title(job) or "सरकारी अपडेट")

    slug = generate_slug(title, job)

    description = generate_meta_description(job)

    canonical = canonical_url(slug)

    publish_date = published_date(job)

    breadcrumb_items = breadcrumb(job)

    breadcrumb_schema = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": []
    }

    for index, item in enumerate(
        breadcrumb_items,
        start=1
    ):

        breadcrumb_schema["itemListElement"].append({
            "@type": "ListItem",
            "position": index,
            "name": item["name"],
            "item": item["url"]
        })

    article_schema = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": title,
        "description": description,
        "datePublished": publish_date,
        "dateModified": publish_date,
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": canonical
        },
        "author": {
            "@type": "Organization",
            "name": "Education Update Hub"
        },
        "publisher": {
            "@type": "Organization",
            "name": "Education Update Hub",
            "logo": {
                "@type": "ImageObject",
                "url": f"{BASE_URL}/images/logo.png"
            }
        }
    }

    return f"""<!DOCTYPE html>
<html lang="{detect_content_language(job)}">

<head>

<meta charset="UTF-8">

<meta name="viewport"
content="width=device-width, initial-scale=1.0">

<title>{title} | Education Update Hub</title>

<meta name="description"
content="{description}">

<meta name="keywords"
content="{title}, Government Jobs, Sarkari Result, Admit Card, Results, Answer Key, Scholarship">

<meta name="robots"
content="index,follow,max-image-preview:large">

<meta name="author"
content="Education Update Hub">

<link rel="canonical"
href="{canonical}">

<link rel="icon"
href="{BASE_URL}/favicon.ico">

<link rel="stylesheet"
href="../../style.css">

<!-- Google Analytics -->

<script async
src="https://www.googletagmanager.com/gtag/js?id={GA4_ID}">
</script>

<script>
window.dataLayer = window.dataLayer || [];
function gtag(){{dataLayer.push(arguments);}}
gtag('js', new Date());
gtag('config', '{GA4_ID}');
</script>

<!-- Google Adsense -->

<meta name="google-adsense-account"
content="ca-pub-4508009805424675">

<!-- Open Graph -->

<meta property="og:type"
content="article">

<meta property="og:title"
content="{title}">

<meta property="og:description"
content="{description}">

<meta property="og:url"
content="{canonical}">

<meta property="og:site_name"
content="Education Update Hub">

<meta property="og:locale"
content="hi_IN">

<!-- Twitter -->

<meta name="twitter:card"
content="summary_large_image">

<meta name="twitter:title"
content="{title}">

<meta name="twitter:description"
content="{description}">

<!-- NewsArticle Schema -->

<script type="application/ld+json">
{json.dumps(article_schema, indent=2)}
</script>

<!-- Breadcrumb Schema -->

<script type="application/ld+json">
{json.dumps(breadcrumb_schema, indent=2)}
</script>

<style>
/* AUTOMATION POSTS: no photos/images inside post content */
.post-wrapper img, .post-container img, .job-table img, .post-description img {{ display:none !important; }}
</style>
</head>
"""
# ==========================================================
# Part 3 : HTML Body Template
# ==========================================================


def _clean_detail(value):
    if value is None:
        return ""
    value = str(value).strip()
    value = re.sub(r"\s+", " ", value)
    return value.strip(" :-–|,;")


def _detail_source(job):
    """Return the strongest structured detail source first.

    Never use the title as a vacancy/qualification/salary source. Titles such
    as "Post AGM", "X posts", etc. are not reliable field values.
    """
    parts = []
    for key in ("notification_text", "content", "raw_text", "body", "text"):
        value = job.get(key)
        if value:
            parts.append(str(value))
    return re.sub(r"\s+", " ", " ".join(parts))


_DETAIL_PLACEHOLDERS = {
    "", "-", "—", "n/a", "na", "not available", "not mentioned",
    "official notification", "check official notification",
    "see official notification", "आधिकारिक अधिसूचना देखें",
    "उपलब्ध नहीं", "उपलब्ध नहीं है"
}

def _usable_detail(value, field=None):
    value = _clean_detail(value)
    if not value:
        return False
    low = value.casefold().strip()
    if low in _DETAIL_PLACEHOLDERS:
        return False
    if "आधिकारिक अधिसूचना देखें" in low or "check official notification" in low:
        return False
    if field == "vacancy":
        # Vacancy should contain at least one number. Reject title fragments.
        if not re.search(r"\b\d{1,6}\b", value):
            return False
    return True


def _extract_detail(job, keys, patterns, default="Not Mentioned", field=None):
    for key in keys:
        value = _clean_detail(job.get(key))
        if _usable_detail(value, field):
            return value

    text = _detail_source(job)
    if text:
        for pattern in patterns:
            match = re.search(pattern, text, re.I)
            if match:
                value = _clean_detail(match.group(1))
                if _usable_detail(value, field) and len(value) <= 400:
                    return value

    return default


def _job_details(job):
    vacancy = _extract_detail(job, ("vacancy", "vacancies", "total_vacancies", "total_posts", "posts"),
        (r"(?:total\s+)?(?:number\s+of\s+)?(?:vacanc(?:y|ies)|posts?)\s*[:\-–]?\s*(\d{1,6}(?:\s*[-–]\s*\d{1,6})?)",
         r"(?:कुल\s*)?(?:रिक्त\s*पद|पदों\s*की\s*संख्या|कुल\s*पद|रिक्तियां|रिक्ति)\s*[:\-–]?\s*(\d{1,6})",
         r"\b(\d{1,6})\s+(?:posts?|vacancies|vacant\s+posts?)\b"), "Not Mentioned", "vacancy")
    qualification = _extract_detail(job, ("qualification", "educational_qualification", "eligibility", "education"),
        (r"(?:essential\s+)?(?:educational\s+)?qualification\s*[:\-–]\s*(.{2,320}?)(?=\s+(?:age|experience|salary|pay\s+scale|selection|fee|last\s+date)\b|$)",
         r"eligibility(?:\s+criteria)?\s*[:\-–]\s*(.{2,320}?)(?=\s+(?:age|experience|salary|selection|fee|last\s+date)\b|$)",
         r"(?:शैक्षणिक\s*)?(?:योग्यता|अर्हता)\s*[:\-–]\s*(.{2,320}?)(?=\s+(?:आयु|अनुभव|वेतन|चयन|शुल्क|अंतिम)\b|$)"), "Check Official Notification")
    salary = _extract_detail(job, ("salary", "pay_scale", "pay", "remuneration", "salary_details"),
        (r"(?:salary|pay\s*scale|remuneration|pay\s+level)\s*[:\-–]\s*(.{2,220}?)(?=\s+(?:age|qualification|selection|fee|last\s+date)\b|$)",
         r"(?:वेतन|मानदेय|वेतनमान|पे\s*लेवल)\s*[:\-–]\s*(.{2,220}?)(?=\s+(?:आयु|योग्यता|चयन|शुल्क|अंतिम)\b|$)"))
    age_limit = _extract_detail(job, ("age_limit", "age", "age_criteria"),
        (r"(?:age\s*limit|age\s*criteria)\s*[:\-–]?\s*(.{2,180}?)(?=\s+(?:salary|qualification|experience|fee|selection|last\s+date)\b|$)",
         r"(?:आयु\s*सीमा|उम्र\s*सीमा)\s*[:\-–]?\s*(.{2,180}?)(?=\s+(?:वेतन|योग्यता|अनुभव|शुल्क|चयन|अंतिम)\b|$)"), "Not Available")
    application_fee = _extract_detail(job, ("application_fee", "fee", "exam_fee"),
        (r"(?:application\s+fee|exam(?:ination)?\s+fee|fee)\s*[:\-–]?\s*(.{2,180}?)(?=\s+(?:selection|last\s+date|age|qualification)\b|$)",
         r"(?:आवेदन\s*शुल्क|परीक्षा\s*शुल्क)\s*[:\-–]?\s*(.{2,180}?)(?=\s+(?:चयन|अंतिम|आयु|योग्यता)\b|$)"), "Not Available")
    selection_process = _extract_detail(job, ("selection_process", "selection"),
        (r"(?:selection\s*process|selection\s*procedure)\s*[:\-–]?\s*(.{2,220}?)(?=\s+(?:exam|fee|last\s+date|age|salary)\b|$)",
         r"(?:चयन\s*प्रक्रिया)\s*[:\-–]?\s*(.{2,220}?)(?=\s+(?:परीक्षा|शुल्क|अंतिम|आयु|वेतन)\b|$)"), "Not Available")
    exam_date = _extract_detail(job, ("exam_date", "examination_date"),
        (r"(?:exam(?:ination)?\s+date|date\s+of\s+exam)\s*[:\-–]?\s*(.{2,100}?)(?=\s+(?:exam|fee|last\s+date|age)\b|$)",
         r"(?:परीक्षा\s*तिथि|परीक्षा\s*दिनांक)\s*[:\-–]?\s*(.{2,100}?)(?=\s+(?:शुल्क|अंतिम|आयु)\b|$)"), "Not Available")
    application_start_date = _extract_detail(job, ("application_start_date", "start_date", "application_date"),
        (r"(?:commencement\s+of\s+(?:online\s+)?registration|application\s+start\s+date|start\s+date)\s*[:\-–]?\s*(.{2,100}?)(?=\s+(?:closure|last\s+date|deadline|exam)\b|$)",
         r"(?:आवेदन\s*प्रारंभ|आवेदन\s*आरंभ\s*तिथि)\s*[:\-–]?\s*(.{2,100}?)(?=\s+(?:अंतिम|परीक्षा)\b|$)"), "Not Available")
    last_date = _extract_detail(job, ("last_date", "deadline", "application_last_date", "last_date_to_apply", "closing_date"),
        (r"(?:closure\s+of\s+(?:online\s+)?registration\s+of\s+application)\s*[:\-–]?\s*(.{2,100}?)(?=\s+(?:editing|printing|fee|exam)\b|$)",
         r"(?:last\s+date|deadline|closing\s+date|last\s+date\s+to\s+apply)\s*[:\-–]?\s*(.{2,100}?)(?=\s+(?:editing|printing|fee|exam)\b|$)",
         r"(?:अंतिम\s*तिथि|अंतिम\s*तारीख|आवेदन\s*की\s*अंतिम\s*तिथि)\s*[:\-–]?\s*(.{2,100}?)(?=\s+(?:परीक्षा|शुल्क)\b|$)"), "Not Available")
    return vacancy, qualification, salary, age_limit, application_fee, selection_process, exam_date, application_start_date, last_date


def _post_category_type(job):
    raw=str(job.get("category","") or "").strip().casefold()
    title=str(job.get("title","") or "").casefold()
    ptype=str(job.get("post_type","") or "").strip().casefold().replace("_", "-")

    # The saved classification wins over incidental words in a recruitment
    # title such as "exam", "result", "syllabus" or "entrance".
    if ptype in {"recruitment", "recruit"}:
        return "recruitment"
    if ptype in {"admit-card", "answer-key", "result", "syllabus", "scholarship", "entrance", "entrance-exam", "interview", "notice"}:
        return "entrance" if ptype in {"entrance", "entrance-exam"} else ptype
    if raw in {"recruitment", "latest jobs", "latest job"}:
        return "recruitment"

    blob=f"{raw} {title}"
    if "admit" in blob or any(x in title for x in ("admit card","hall ticket","call letter","प्रवेश पत्र")): return "admit-card"
    if "answer" in blob or "answer key" in title or "उत्तर कुंजी" in title: return "answer-key"
    if "result" in blob or re.search(r"\bresult\b|\bmerit list\b|\bscore ?card\b|परिणाम",title): return "result"
    if "syllabus" in blob or "पाठ्यक्रम" in title: return "syllabus"
    if "scholarship" in blob or "छात्रवृत्ति" in title: return "scholarship"
    if "interview" in blob or "walk-in" in blob or "वॉक-इन" in title or "साक्षात्कार" in title: return "interview"
    if "entrance" in blob or "प्रवेश परीक्षा" in title: return "entrance"
    if any(x in blob for x in ("notice","notification","circular","सूचना","अधिसूचना","परिपत्र","परीक्षा आयोजन")) and not any(x in title for x in ("recruitment","vacancy","भर्ती","रिक्ति","apply online","आवेदन आमंत्रित")): return "notice"
    if "teaching" in raw or "teacher" in raw: return "teaching"
    return "recruitment"

def build_html_body(job):
    labels=localized_labels(job)
    title=escape_html(localized_title(job))
    category_raw=localized_category(job); category=escape_html(category_raw)
    department_raw=str(job.get("department","") or "").strip()
    department=escape_html(localize_value(department_raw,job,labels["not_available"]))
    vals=_job_details(job)
    vacancy,qualification,salary,age,fee,selection,exam,start,last=vals
    bad={"","not mentioned","not available","check notification","check official notification","as per rules","उपलब्ध नहीं","आधिकारिक अधिसूचना देखें"}
    def ok(v): return str(v or "").strip().casefold() not in bad
    def esc(v): return escape_html(str(v).strip()) if ok(v) else ""
    deadline=_deadline(job)
    last=deadline.strftime("%d-%m-%Y") if deadline else esc(last)
    post_type=_post_category_type(job)
    description=escape_html(localized_summary(job))
    rows=[]
    def add(k,v):
        if ok(v): rows.append((k,v))
    add("श्रेणी",category_raw); add("विभाग",department_raw)
    if post_type=="recruitment":
        for k,v in [("पदों की संख्या",vacancy),("शैक्षणिक योग्यता",qualification),("वेतनमान",salary),("आयु सीमा",age),("आवेदन शुल्क",fee),("चयन प्रक्रिया",selection),("परीक्षा तिथि",exam),("आवेदन प्रारंभ",start),("अंतिम तिथि",last)]: add(k,v)
    elif post_type=="interview":
        for k,v in [("पद / अवसर",job.get("title")),("योग्यता",qualification),("वेतन / मानदेय",salary),("साक्षात्कार तिथि",exam),("अंतिम तिथि",last)]: add(k,v)
    elif post_type in {"admit-card","result","answer-key","entrance"}: add("परीक्षा तिथि",exam)
    elif post_type=="syllabus": add("परीक्षा",job.get("title"))
    elif post_type=="notice":
        add("सूचना दिनांक",job.get("notification_date")); add("परीक्षा तिथि",exam)
    table_rows="\n".join(f"<tr><th>{escape_html(str(k))}</th><td>{escape_html(str(v))}</td></tr>" for k,v in rows) or '<tr><td colspan="2">इस सूचना में अतिरिक्त विवरण उपलब्ध नहीं हैं। आधिकारिक स्रोत देखें।</td></tr>'
    official=str(job.get("official_website") or job.get("url") or "").strip()
    notification=str(job.get("notification_pdf") or "").strip()
    apply=str(job.get("apply_link") or "").strip()
    buttons=[]
    if post_type=="recruitment" and apply and apply!=notification:
        buttons.append(f'<a class="apply-btn" href="{escape_html(apply)}" target="_blank" rel="noopener">🚀 ऑनलाइन आवेदन करें</a>')
    elif post_type=="interview" and official:
        buttons.append(f'<a class="apply-btn" href="{escape_html(official)}" target="_blank" rel="noopener">📅 वॉक-इन इंटरव्यू विवरण</a>')
    elif post_type=="admit-card":
        u=job.get("admit_card_url") or official
        if u: buttons.append(f'<a class="apply-btn" href="{escape_html(u)}" target="_blank" rel="noopener">📥 प्रवेश पत्र देखें</a>')
    elif post_type=="result":
        u=job.get("result_url") or official
        if u: buttons.append(f'<a class="apply-btn" href="{escape_html(u)}" target="_blank" rel="noopener">📊 Result देखें</a>')
    elif post_type=="answer-key":
        u=job.get("answer_key_url") or official
        if u: buttons.append(f'<a class="apply-btn" href="{escape_html(u)}" target="_blank" rel="noopener">📥 Answer Key देखें</a>')
    elif post_type=="syllabus":
        u=job.get("syllabus_url") or official
        if u: buttons.append(f'<a class="apply-btn" href="{escape_html(u)}" target="_blank" rel="noopener">📚 Syllabus देखें</a>')
    elif post_type in {"notice","entrance"} and official:
        buttons.append(f'<a class="apply-btn" href="{escape_html(official)}" target="_blank" rel="noopener">🌐 आधिकारिक सूचना देखें</a>')
    if notification: buttons.append(f'<a class="notification-btn" href="{escape_html(notification)}" target="_blank" rel="noopener">📄 आधिकारिक अधिसूचना</a>')
    if official and official not in {apply,notification}: buttons.append(f'<a class="official-btn" href="{escape_html(official)}" target="_blank" rel="noopener">🌐 आधिकारिक वेबसाइट</a>')
    category_page=CATEGORY_PAGES.get(str(job.get("category","") or "").strip(),"latest-jobs.html")
    return f"""
<body>
<div id="header"></div>
<main class="post-wrapper"><div class="post-container">
<nav class="breadcrumb"><a href="../../index.html">{labels['home']}</a><span>›</span><a href="../../{category_page}">{category}</a><span>›</span><span>{title}</span></nav>
<h1 class="post-title">{title}</h1>
<p class="post-meta">📅 {labels['published']} : {published_date(job)} &nbsp;&nbsp;|&nbsp;&nbsp; 🏛 {department}</p>
<p class="post-description">{description}</p>
<h2>📋 {labels['details']}</h2>
<table class="job-table">{table_rows}</table>
<div class="post-buttons">{"".join(buttons)}</div>
"""

# ==========================================================
# Part 4 : FAQ + Share + Related Posts + Footer
# ==========================================================

def _ehu_related_post_title(post):
    """Return the actual article title, avoiding hash/slug labels in related cards."""
    try:
        content = post.read_text(encoding="utf-8", errors="replace")
    except OSError:
        content = ""
    patterns = (
        r'<h1\b[^>]*>(.*?)</h1>',
        r'<meta\b[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']+)["\']',
        r'<meta\b[^>]*content=["\']([^"\']+)["\'][^>]*property=["\']og:title["\']',
        r'<title[^>]*>(.*?)</title>',
    )
    for pattern in patterns:
        match = re.search(pattern, content, flags=re.I | re.S)
        if not match:
            continue
        value = re.sub(r"<[^>]+>", " ", match.group(1))
        value = html.unescape(re.sub(r"\s+", " ", value)).strip()
        value = re.sub(r"\s*[|–-]\s*Education Update Hub\s*$", "", value, flags=re.I)
        if value:
            return value
    readable = re.sub(r"-[0-9a-f]{6,}$", "", post.stem, flags=re.I)
    readable = re.sub(r"[-_]+", " ", readable).strip()
    return readable.title() if readable else "संबंधित अपडेट"


def build_extra_sections(job):
    title = escape_html(localized_title(job))
    summary = escape_html(localized_summary(job))
    vacancy, qualification, salary, age_limit, application_fee, selection_process, exam_date, application_start_date, last_date = _job_details(job)
    vacancy = escape_html(hindi_detail(vacancy, "आधिकारिक अधिसूचना देखें"))
    qualification = escape_html(hindi_detail(qualification, "आधिकारिक अधिसूचना देखें"))
    salary = escape_html(hindi_detail(salary, "आधिकारिक अधिसूचना देखें"))
    deadline = _deadline(job)
    deadline_text = deadline.strftime("%d-%m-%Y") if deadline else hindi_detail(last_date, "आधिकारिक अधिसूचना में देखें")
    deadline_text = escape_html(deadline_text)
    apply_link = escape_html(job.get("apply_link") or job.get("url") or "#")

    category = str(job.get("category", "") or "").strip().casefold()
    post_type = _post_category_type(job)
    if post_type == "admit-card":
        faq_items = [
            (f"{title} का प्रवेश पत्र कैसे डाउनलोड करें?", "ऊपर दिए गए प्रवेश पत्र डाउनलोड बटन से आधिकारिक पेज खोलें।"),
            ("प्रवेश पत्र कब जारी होगा?", f"उपलब्ध जानकारी: {exam_date or 'आधिकारिक सूचना देखें'}।"),
            ("परीक्षा तिथि क्या है?", f"परीक्षा तिथि: {exam_date or 'आधिकारिक अधिसूचना में देखें'}।"),
            ("आधिकारिक वेबसाइट कौन-सी है?", "ऊपर दिए गए आधिकारिक वेबसाइट बटन से संबंधित विभाग की वेबसाइट खोलें।"),
        ]
    elif post_type == "answer-key":
        faq_items = [
            (f"{title} कैसे डाउनलोड करें?", "ऊपर दिए गए Answer Key डाउनलोड बटन से आधिकारिक पेज खोलें।"),
            ("आपत्ति कैसे दर्ज करें?", "यदि objection window जारी है तो official notice के निर्देशों के अनुसार objection दर्ज करें।"),
            ("परीक्षा तिथि क्या है?", f"परीक्षा तिथि: {exam_date or 'आधिकारिक अधिसूचना में देखें'}।"),
            ("आधिकारिक वेबसाइट कौन-सी है?", "ऊपर दिए गए आधिकारिक वेबसाइट बटन से संबंधित विभाग की वेबसाइट खोलें।"),
        ]
    elif post_type == "result":
        faq_items = [
            (f"{title} कैसे देखें?", "ऊपर दिए गए Result बटन से आधिकारिक परिणाम पेज खोलें।"),
            ("Result डाउनलोड कैसे करें?", "आधिकारिक परिणाम पेज पर मांगी गई जानकारी भरकर result/scorecard डाउनलोड करें।"),
            ("परीक्षा तिथि क्या है?", f"परीक्षा तिथि: {exam_date or 'आधिकारिक अधिसूचना में देखें'}।"),
            ("आधिकारिक वेबसाइट कौन-सी है?", "ऊपर दिए गए आधिकारिक वेबसाइट बटन से संबंधित विभाग की वेबसाइट खोलें।"),
        ]
    elif post_type == "syllabus":
        faq_items = [
            (f"{title} क्या है?", summary),
            ("Syllabus कैसे डाउनलोड करें?", "ऊपर दिए गए Syllabus डाउनलोड बटन से official PDF/page खोलें।"),
            ("परीक्षा पैटर्न कहां मिलेगा?", "परीक्षा पैटर्न और विषयवार जानकारी official syllabus/notification में देखें।"),
        ]
    elif post_type == "scholarship":
        faq_items = [
            (f"{title} क्या है?", summary),
            ("कौन आवेदन कर सकता है?", f"उपलब्ध योग्यता: {qualification}। अंतिम पुष्टि official notification से करें।"),
            ("अंतिम तिथि क्या है?", f"अंतिम तिथि: {deadline_text}।"),
            ("आवेदन कैसे करें?", "ऊपर दिए गए आवेदन बटन से official portal खोलें।"),
        ]
    else:
        faq_items = [
            (f"{title} क्या है?", summary),
            ("इस भर्ती में कितने पद हैं?", f"उपलब्ध पदों की संख्या: {vacancy}।"),
            ("शैक्षणिक योग्यता क्या है?", f"उपलब्ध जानकारी: {qualification}। अंतिम पुष्टि official notification से करें।"),
            ("आयु सीमा क्या है?", f"आयु सीमा: {age_limit or 'आधिकारिक अधिसूचना में देखें'}।"),
            ("आवेदन शुल्क कितना है?", f"आवेदन शुल्क: {application_fee or 'आधिकारिक अधिसूचना में देखें'}।"),
            ("आवेदन की अंतिम तिथि क्या है?", f"अंतिम तिथि: {deadline_text}।"),
            ("चयन प्रक्रिया क्या है?", f"चयन प्रक्रिया: {selection_process or 'आधिकारिक अधिसूचना में देखें'}।"),
        ]
    # Prefer source-specific FAQ supplied with the job, then fill up to seven
    # with safe generated questions. De-duplicate normalized question text.
    if post_type == "recruitment":
        supplied = []
        raw_faq = job.get("faq") or []
        if isinstance(raw_faq, list):
            for item in raw_faq:
                if not isinstance(item, dict):
                    continue
                q = str(item.get("question") or "").strip()
                a = str(item.get("answer") or "").strip()
                if q and a and not _ehu_corrupt_detail(q) and not _ehu_corrupt_detail(a):
                    supplied.append((q, a))
        combined, seen_questions = [], set()
        for q, a in supplied + faq_items:
            key = re.sub(r"[^a-z0-9\u0900-\u097f]+", "", q.casefold())
            if not key or key in seen_questions:
                continue
            seen_questions.add(key)
            combined.append((q, a))
            if len(combined) >= 7:
                break
        faq_items = combined

    faq_schema = {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faq_items]}
    faq_html = "\n".join(
        f'<details class="ehu-faq-item"><summary>{escape_html(q)}</summary><div class="ehu-faq-answer">{escape_html(a)}</div></details>'
        for q,a in faq_items
    )
    current_slug = generate_slug(job.get("title", ""), job)
    if post_type == "admit-card":
        next_action_url, next_action_label = job.get("admit_card_url") or job.get("url") or "#", "📥 प्रवेश पत्र डाउनलोड करें"
    elif post_type == "answer-key":
        next_action_url, next_action_label = job.get("answer_key_url") or job.get("url") or "#", "📥 Answer Key डाउनलोड करें"
    elif post_type == "result":
        next_action_url, next_action_label = job.get("result_url") or job.get("url") or "#", "📊 Result देखें"
    elif post_type == "syllabus":
        next_action_url, next_action_label = job.get("syllabus_url") or job.get("url") or "#", "📚 Syllabus डाउनलोड करें"
    elif post_type == "scholarship":
        next_action_url, next_action_label = job.get("apply_link") or job.get("url") or "#", "📝 Scholarship Apply करें"
    else:
        next_action_url, next_action_label = job.get("apply_link") or job.get("url") or "#", "🚀 अभी आवेदन करें"
    related = []
    for post in sorted(OUTPUT_DIR.glob("*.html"), key=lambda x: x.stat().st_mtime, reverse=True):
        if post.stem == current_slug:
            continue
        related.append(post)
        if len(related) == 4:
            break
    related_html = "".join(
        f'<div class="related-card"><a href="../../generated/posts/{escape_html(post.name)}"><h3>{escape_html(_ehu_related_post_title(post))}</h3></a></div>'
        for post in related
    )
    share_url = escape_html(post_site_url(job))
    template = """
<!-- ================= FAQ ================= -->
<section class="faq-section">
<h2>अक्सर पूछे जाने वाले प्रश्न</h2>
FAQ_HTML
</section>

<!-- ================= SHARE ================= -->
<section class="share-section">
<h2>📤 इस अपडेट को साझा करें</h2>
<div class="share-buttons">
<a target="_blank" rel="noopener" href="https://wa.me/?text=SHARE_URL">WhatsApp</a>
<a target="_blank" rel="noopener" href="https://t.me/share/url?url=SHARE_URL">Telegram</a>
<a target="_blank" rel="noopener" href="https://twitter.com/intent/tweet?url=SHARE_URL">Twitter</a>
<a target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u=SHARE_URL">Facebook</a>
</div>
</section>

<!-- ================= RELATED POSTS ================= -->
<section class="related-posts">
<h2>🔥 संबंधित अपडेट</h2>
<div class="related-grid">
RELATED_HTML
</div>
</section>

<section class="next-action">
<a class="home-btn" href="../../index.html">🏠 होम पर वापस जाएं</a>
<a class="apply-btn" href="ACTION_LINK" target="_blank" rel="noopener">ACTION_LABEL</a>
</section>

<div id="footer"></div>
<script src="../../load.js"></script>
<script src="../../menu.js"></script>
<script src="../../script.js"></script>
<script type="application/ld+json">FAQ_SCHEMA</script>
</body>
</html>
"""
    return template.replace("SHARE_URL", share_url).replace("FAQ_HTML", faq_html).replace("RELATED_HTML", related_html or '<p>अभी संबंधित अपडेट उपलब्ध नहीं हैं।</p>').replace("ACTION_LINK", escape_html(next_action_url)).replace("ACTION_LABEL", next_action_label).replace("FAQ_SCHEMA", json.dumps(faq_schema, ensure_ascii=False, indent=2))

# ==========================================================
# Part 5 : Core HTML Generation Engine
# ==========================================================

def _remove_post_images(html):
    """Remove every <img> element from automated post content.

    This is intentionally applied to the generated body/extra sections only;
    SEO metadata such as og:image/schema image remains in the HTML head.
    """
    if not html:
        return html
    html = re.sub(r'<img\b[^>]*>', '', html, flags=re.I)
    html = re.sub(r'<picture\b[^>]*>.*?</picture>', '', html, flags=re.I | re.S)
    return html


def build_html(job):
    body = _remove_post_images(build_html_body(job))
    extra = _remove_post_images(build_extra_sections(job))
    return (
        build_html_head(job)
        + body
        + extra
    )


# ==========================================================
# Write HTML File
# ==========================================================

def write_html_file(filename, html_content):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    filepath = OUTPUT_DIR / filename

    with open(
        filepath,
        "w",
        encoding="utf-8"
    ) as f:
        f.write(html_content)

    return filepath


# ==========================================================
# Generate Single Post
# ==========================================================

INVALID_TITLES = {
    "",
    "support",
    "student",
    "results",
    "more",
    "more...",
    "support_agent support",
    "event student",
    "event key dates"
}


def generate_post(job):

    title = str(
        job.get("title", "")
    ).strip()

    category = str(
        job.get("category", "")
    ).strip()

    if (
        not title
        or len(title) < 5
        or title.lower() in INVALID_TITLES
        or category.lower() == "unknown"
    ):
        return None

    slug = generate_slug(title, job)

    filename = f"{slug}.html"

    html_content = build_html(job)

    filepath = write_html_file(
        filename,
        html_content
    )

    job["slug"] = slug
    job["html_file"] = f"generated/posts/{filename}"

    logger.info(
        "Generated : %s",
        filename
    )

    return filepath


# ==========================================================
# Generate All Posts
# ==========================================================

def generate_all(jobs, category_jobs=None):
    # Generate the complete public archive. Application-expired jobs remain
    # available in their category/history; only Latest Jobs hides them.
    public_jobs = filter_public_jobs(jobs)
    cleanup_stale_generated_posts(jobs, public_jobs)

    generated = []
    failed = 0
    seen = set()
    language_counts = {}
    for _job in public_jobs:
        _lang = detect_content_language(_job)
        language_counts[_lang] = language_counts.get(_lang, 0) + 1
    logger.info("POST LANGUAGE ROUTING | %s", language_counts)

    for job in public_jobs:
        try:
            title = str(job.get("title", "")).strip()
            slug = generate_slug(title, job)
            if not title or slug in seen:
                failed += 1
                continue

            seen.add(slug)
            filepath = generate_post(job)
            if filepath:
                generated.append(filepath)
            else:
                failed += 1
        except Exception:
            logger.exception("Generation Failed : %s", job.get("title", ""))
            failed += 1

    logger.info("=" * 60)
    logger.info("Public Posts : %d", len(public_jobs))
    logger.info("Generated    : %d", len(generated))
    logger.info("Failed     : %d", failed)
    logger.info("=" * 60)

    try:
        category_generator.build_categories(public_jobs)
        logger.info("Category Pages Updated Successfully.")
    except Exception:
        logger.exception("Category Generator Failed")

    return {
        "success": len(generated),
        "failed": failed,
        "total": len(public_jobs),
        "results": [
            {"success": True, "file": str(file), "title": Path(file).stem, "slug": Path(file).stem}
            for file in generated
        ]
    }

# ==========================================================
# Verify Generated Files
# ==========================================================

def verify_generated_files():

    html_files = list(
        OUTPUT_DIR.glob("*.html")
    )

    logger.info(
        "Verified %d HTML Files",
        len(html_files)
    )

    return len(html_files)


# ==========================================================
# Clean Output Folder
# ==========================================================

def clean_output_directory():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    deleted = 0

    for file in OUTPUT_DIR.glob("*.html"):

        try:
            file.unlink()
            deleted += 1

        except Exception:

            logger.exception(
                "Unable to delete %s",
                file.name
            )

    logger.info(
        "Deleted %d HTML Files",
        deleted
    )


# ==========================================================
# Statistics
# ==========================================================

def html_statistics():

    total = len(
        list(
            OUTPUT_DIR.glob("*.html")
        )
    )

    logger.info("=" * 50)
    logger.info("HTML Generator V4.1")
    logger.info("=" * 50)
    logger.info("Generated HTML : %d", total)
    logger.info("Output Folder  : %s", OUTPUT_DIR)
    logger.info("=" * 50)


# ==========================================================
# Build Complete Website
# ==========================================================

def build_site(jobs):

    # Clean the auto-generated post folder first so expired/old HTML files
    # cannot remain visible from a previous run.
    clean_output_directory()

    public_jobs = filter_public_jobs(jobs)

    result = generate_all(public_jobs)

    verify_generated_files()

    # Homepage and category pages keep the complete archive. Latest Jobs is
    # filtered separately inside category_generator by application deadline.
    homepage.run(public_jobs)
    category_generator.run(public_jobs)

    html_statistics()

    logger.info(
        "Website Generated Successfully."
    )

    return result


logger.info(
    "HTML Generator V4.1 Loaded Successfully."
)

# FINAL AI renderer: category-aware, truthful fields, DD-MM-YYYY, status.
def _final_date(v):
    s=str(v or '').strip(); m=re.search(r'\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b',s)
    if m:return f'{int(m.group(3)):02d}-{int(m.group(2)):02d}-{int(m.group(1)):04d}'
    m=re.search(r'\b(\d{1,2})[-/.](\d{1,2})[-/.](20\d{2})\b',s)
    if m:return f'{int(m.group(1)):02d}-{int(m.group(2)):02d}-{int(m.group(3)):04d}'
    return s

def _final_type(j):
    from ai_editor import classify
    return classify(j.get('title'))[0]

def _final_status(j):
    explicit = str(j.get('status') or '').strip().casefold()
    if j.get('is_expired') or explicit in {'application closed', 'closed', 'expired'} or explicit.startswith('archived'):
        return 'Application Closed'
    d=_deadline(j)
    return 'Application Closed' if d and d < datetime.now(TIMEZONE).date() else 'Active'

def _good(v):
    return str(v or '').strip().casefold() not in {'','not mentioned','not available','check notification','check official notification','as per rules','उपलब्ध नहीं','आधिकारिक अधिसूचना देखें','n/a','na','none','null','.'}

def build_html_body(job):
    title=escape_html(job.get('title','')); cat=escape_html(job.get('category','')); dept=escape_html(job.get('department','')); typ=_final_type(job); status=_final_status(job)
    summary=escape_html(job.get('summary') or job.get('description') or '')
    intro=escape_html(job.get('intro') or '')
    rows=[]
    def row(label,key):
        v=job.get(key)
        if _good(v): rows.append(f'<tr><th>{escape_html(label)}</th><td>{escape_html(_final_date(v))}</td></tr>')
    row('श्रेणी','category'); row('विभाग / संस्था','department')
    if typ=='recruitment':
        for a,b in [('पदों की संख्या','vacancy'),('शैक्षणिक योग्यता','qualification'),('वेतनमान','salary'),('आयु सीमा','age_limit'),('आवेदन शुल्क','application_fee'),('चयन प्रक्रिया','selection_process'),('आवेदन प्रारंभ','application_start_date'),('अंतिम तिथि','last_date'),('परीक्षा तिथि','exam_date')]: row(a,b)
    elif typ=='interview':
        for a,b in [('पद / अवसर','vacancy'),('योग्यता','qualification'),('मानदेय / वेतन','salary'),('आयु सीमा','age_limit'),('साक्षात्कार तिथि','exam_date'),('अंतिम तिथि','last_date')]: row(a,b)
    else:
        for a,b in [('परीक्षा तिथि','exam_date'),('आवेदन प्रारंभ','application_start_date'),('अंतिम तिथि','last_date')]: row(a,b)
    row('सूचना / प्रकाशन तिथि','notification_date')
    points=''.join(f'<li>{escape_html(x)}</li>' for x in (job.get('key_points') or []) if str(x).strip())
    notes=''.join(f'<li>{escape_html(x)}</li>' for x in (job.get('important_notes') or []) if str(x).strip())
    # FAQ is rendered once by build_extra_sections(). Keeping a second copy
    # inside the article caused duplicate FAQ blocks on recruitment posts.
    faq = ''
    official=escape_html(job.get('official_website') or job.get('url') or ''); pdf=escape_html(job.get('notification_pdf') or job.get('official_notification_pdf') or ''); apply=escape_html(job.get('apply_link') or '')
    actions=[]
    if typ=='recruitment' and apply: actions.append(f'<a class="fbtn apply" href="{apply}" target="_blank" rel="noopener">🚀 ऑनलाइन आवेदन करें</a>')
    elif typ=='admit-card': actions.append(f'<a class="fbtn" href="{official}" target="_blank" rel="noopener">📥 प्रवेश पत्र देखें</a>')
    elif typ=='result': actions.append(f'<a class="fbtn" href="{official}" target="_blank" rel="noopener">📊 Result देखें</a>')
    elif typ=='answer-key': actions.append(f'<a class="fbtn" href="{official}" target="_blank" rel="noopener">📥 Answer Key देखें</a>')
    elif typ=='syllabus': actions.append(f'<a class="fbtn" href="{official}" target="_blank" rel="noopener">📚 Syllabus देखें</a>')
    elif typ in {'notice','entrance','scholarship','interview'} and official: actions.append(f'<a class="fbtn" href="{official}" target="_blank" rel="noopener">🌐 आधिकारिक पेज</a>')
    if pdf: actions.append(f'<a class="fbtn pdf" href="{pdf}" target="_blank" rel="noopener">📄 आधिकारिक अधिसूचना / PDF</a>')
    if official and typ not in {'admit-card','result','answer-key','syllabus'}: actions.append(f'<a class="fbtn" href="{official}" target="_blank" rel="noopener">🌐 आधिकारिक वेबसाइट</a>')
    st='closed' if status=='Application Closed' else 'active'
    return f'''<style>.fwrap{{max-width:1050px;margin:25px auto;padding:0 14px}}.fcard{{background:#fff;border:1px solid #e6ebf2;border-radius:16px;padding:24px;box-shadow:0 4px 18px #0001}}.crumb{{font-size:14px;color:#68758a;margin-bottom:16px}}.crumb a{{color:#126ee8;text-decoration:none}}.badge{{display:inline-block;background:#eaf2ff;color:#0754a6;padding:7px 12px;border-radius:20px;font-weight:700}}.status{{float:right;padding:7px 12px;border-radius:20px;font-weight:700}}.status.active{{background:#e8f8ed;color:#13853c}}.status.closed{{background:#eee;color:#666}}.ftitle{{font-size:38px;line-height:1.2;margin:16px 0}}.fmeta{{color:#6a7789}}.summary{{font-size:18px;line-height:1.7;background:#f6faff;border-left:4px solid #126ee8;padding:18px;border-radius:10px;margin-top:20px}}.fsec{{margin-top:28px}}.fsec h2{{color:#0754a6}}.ftable{{width:100%;border-collapse:collapse;border:1px solid #dce6f1;border-radius:10px;overflow:hidden}}.ftable th,.ftable td{{padding:12px 14px;border-bottom:1px solid #e3eaf2;text-align:left;vertical-align:top}}.ftable th{{width:34%;background:#eef5ff;color:#0754a6}}.fbtn{{display:inline-block;background:#126ee8;color:#fff;text-decoration:none;padding:12px 16px;border-radius:9px;font-weight:700;margin:5px}}.fbtn.apply{{background:#12a957}}.fbtn.pdf{{background:#df3945}}details{{border:1px solid #e2e8f0;border-radius:9px;padding:12px;margin:9px 0}}summary{{font-weight:700;color:#0754a6;cursor:pointer}}@media(max-width:700px){{.fcard{{padding:16px}}.ftitle{{font-size:28px}}.status{{float:none;display:inline-block;margin-left:7px}}.summary{{font-size:16px}}}}</style><div class="fwrap"><article class="fcard"><div class="crumb"><a href="../../index.html">होम</a> › {cat} › {title}</div><span class="badge">{cat}</span><span class="status {st}">{'🔒 ' if st=='closed' else '🟢 '}{status}</span><h1 class="ftitle">{title}</h1><div class="fmeta">📅 प्रकाशित: {_final_date(job.get('notification_date') or job.get('publish_date') or job.get('site_published_at')) or 'उपलब्ध नहीं'}{(' &nbsp; | &nbsp; 🏛 '+dept) if dept else ''}</div><div class="summary">{summary}</div>{('<div class="fsec"><h2>📝 संक्षिप्त विवरण</h2><p>'+intro+'</p></div>') if intro else ''}{('<div class="fsec"><h2>📌 मुख्य बिंदु</h2><ul>'+points+'</ul></div>') if points else ''}<div class="fsec"><h2>📋 मुख्य जानकारी</h2><table class="ftable">{''.join(rows)}</table></div>{('<div class="fsec"><h2>🧭 आगे क्या करें?</h2><p>'+escape_html(job.get('how_to'))+'</p></div>') if job.get('how_to') else ''}{('<div class="fsec"><h2>⚠️ महत्वपूर्ण बातें</h2><ul>'+notes+'</ul></div>') if notes else ''}<div class="fsec">{''.join(actions)}</div>{('<div class="fsec"><h2>❓ अक्सर पूछे जाने वाले प्रश्न</h2>'+faq+'</div>') if faq else ''}</article></div>'''

def build_html(job):
    return build_html_head(job)+build_html_body(job)+'<div id="footer"></div><script src="../../load.js"></script><script src="../../menu.js"></script><script src="../../script.js"></script></body></html>'

# EHU QUALITY GUARD: suppress corrupted PDF/OCR values in public HTML tables.
def _ehu_corrupt_detail(v):
    s=str(v or '')
    if not s.strip(): return False
    if len(re.findall(r'\^',s)) >= 2 or re.search(r'(?:\^|`|~){2,}',s): return True
    if re.search(r'\b(?:ment Done|Jiw|Tfs|Tfr)\b',s,re.I): return True
    weird=len(re.findall(r"[^A-Za-z0-9\u0900-\u097F\s.,:;!?()/%₹+\-&–—/'\"\[\]]",s))
    return weird > max(5,len(s)//70)

_ehu_old_usable_detail=_usable_detail
def _usable_detail(value, field=None):
    if _ehu_corrupt_detail(value): return False
    return _ehu_old_usable_detail(value,field)

_ehu_old_build_html_body=build_html_body

def _ehu_table_section(title, rows, color='blue'):
    rows = [(label, value) for label, value in rows if _good(value)]
    if not rows:
        return ''
    body = ''.join(
        f'<tr><th>{escape_html(label)}</th><td>{escape_html(_final_date(value))}</td></tr>'
        for label, value in rows
    )
    return f'<section class="ehu-info-box {color}"><h2>{escape_html(title)}</h2><table class="ehu-info-table">{body}</table></section>'

def _ehu_list_section(title, value, color='orange'):
    if isinstance(value, (list, tuple)):
        items = [str(x).strip() for x in value if str(x).strip()]
        content = ''.join(f'<li>{escape_html(x)}</li>' for x in items)
    else:
        raw = str(value or '').strip()
        if not _good(raw):
            return ''
        content = f'<li>{escape_html(raw)}</li>'
    if not content:
        return ''
    return f'<section class="ehu-info-box {color}"><h2>{escape_html(title)}</h2><ul>{content}</ul></section>'

def build_html_body(job):
    safe=dict(job)
    for k in ('summary','description','intro','how_to','department','vacancy','qualification','salary','age_limit','application_fee','selection_process','exam_date','application_start_date','last_date','notification_date'):
        if _ehu_corrupt_detail(safe.get(k)): safe[k]=''
    if not str(safe.get('summary') or '').strip(): safe['summary']=f"{safe.get('title','इस अपडेट')} के संबंध में उपलब्ध आधिकारिक जानकारी को सरल भाषा में संकलित किया गया है। महत्वपूर्ण विवरण और आधिकारिक लिंक नीचे दिए गए हैं।"
    if isinstance(safe.get('key_points'),list): safe['key_points']=[x for x in safe['key_points'] if not _ehu_corrupt_detail(x)]
    if isinstance(safe.get('important_notes'),list): safe['important_notes']=[x for x in safe['important_notes'] if not _ehu_corrupt_detail(x)]
    if isinstance(safe.get('faq'),list): safe['faq']=[x for x in safe['faq'] if isinstance(x,dict) and not _ehu_corrupt_detail(x.get('question')) and not _ehu_corrupt_detail(x.get('answer'))]

    # Keep the existing renderer for non-recruitment posts. Recruitment posts
    # receive a SarkariResult-inspired, responsive information-table layout.
    if _final_type(safe) != 'recruitment':
        return _ehu_old_build_html_body(safe)

    rendered = _ehu_old_build_html_body(safe)
    # FAQ is emitted exactly once by build_extra_sections(), after the
    # information cards. Remove legacy inline FAQ markup from older templates.
    rendered = re.sub(
        r'<div\b[^>]*class=["\'][^"\']*\bfsec\b[^"\']*["\'][^>]*>\s*'
        r'<h2[^>]*>[^<]*(?:अक्सर पूछे जाने वाले प्रश्न|Frequently Asked Questions|FAQ)[^<]*</h2>.*?</div>',
        '', rendered, flags=re.I | re.S
    )
    rendered = re.sub(
        r'<section\b[^>]*class=["\'][^"\']*\bfaq-section\b[^"\']*["\'][^>]*>.*?</section>',
        '', rendered, flags=re.I | re.S
    )
    dates = _ehu_table_section('महत्वपूर्ण तिथियाँ (Important Dates)', [
        ('ऑनलाइन आवेदन शुरू', safe.get('application_start_date')),
        ('आवेदन की अंतिम तिथि', safe.get('last_date')),
        ('परीक्षा तिथि', safe.get('exam_date')),
        ('सूचना / प्रकाशन तिथि', safe.get('notification_date')),
    ], 'green')
    fee = _ehu_table_section('आवेदन शुल्क (Application Fee)', [
        ('आवेदन शुल्क', safe.get('application_fee')),
    ], 'purple')
    age = _ehu_table_section('आयु सीमा (Age Limit)', [
        ('आयु सीमा', safe.get('age_limit')),
    ], 'blue')
    vacancy = _ehu_table_section('पदों का विवरण (Vacancy Details)', [
        ('विभाग / संस्था', safe.get('department')),
        ('पदों की संख्या', safe.get('vacancy')),
    ], 'pink')
    eligibility = _ehu_list_section('शैक्षणिक योग्यता (Eligibility)', safe.get('qualification'), 'orange')
    selection = _ehu_list_section('चयन प्रक्रिया (Selection Process)', safe.get('selection_process'), 'teal')
    blocks = ''.join(['<div class="ehu-info-grid">', dates, fee, age, eligibility, vacancy, selection, '</div>'])
    pattern = r'<div class="fsec"><h2>📋 मुख्य जानकारी</h2><table class="ftable">.*?</table></div>'
    rendered, count = re.subn(pattern, blocks, rendered, count=1, flags=re.S)
    if not count:
        return _ehu_old_build_html_body(safe)
    rendered = re.sub(
        r'<div class="fsec"><h2>🧭 आगे क्या करें\?</h2><p>(.*?)</p></div>',
        r'<section class="ehu-info-box purple"><h2>📝 आवेदन कैसे करें (How to Apply)</h2><ul><li>\1</li></ul></section>',
        rendered, flags=re.S
    )
    rendered = re.sub(
        r'<div class="fsec"><h2>⚠️ महत्वपूर्ण बातें</h2><ul>(.*?)</ul></div>',
        r'<section class="ehu-info-box orange"><h2>⚠️ महत्वपूर्ण निर्देश</h2><ul>\1</ul></section>',
        rendered, flags=re.S
    )
    css = """<style>
.ehu-info-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px;margin:26px 0}
.ehu-info-box{min-width:0;border:1px solid #d7dfeb;border-radius:12px;overflow:hidden;background:#fff;box-shadow:0 2px 8px rgba(20,40,70,.07)}
.ehu-info-box h2{margin:0!important;padding:12px 15px;color:#fff!important;font-size:19px!important;line-height:1.35}
.ehu-info-box.green h2{background:#087b36}.ehu-info-box.purple h2{background:#6b21a8}.ehu-info-box.blue h2{background:#075fbd}.ehu-info-box.orange h2{background:#c65b08}.ehu-info-box.pink h2{background:#a20c78}.ehu-info-box.teal h2{background:#087e8b}
.ehu-info-table{width:100%;border-collapse:collapse;margin:0}.ehu-info-table th,.ehu-info-table td{padding:10px 12px;border:1px solid #dce2ea;text-align:left;vertical-align:top;font-size:15px;line-height:1.5}.ehu-info-table th{width:44%;background:#f0f5fb;color:#173b69;font-weight:700}.ehu-info-box ul{margin:0;padding:13px 18px 13px 34px;line-height:1.7}.ehu-info-box li{margin:3px 0}
/* FAQ accordion styled to match the recruitment information cards */
.faq-section{max-width:1050px;margin:24px auto;padding:0 14px}
.faq-section>h2{margin:0 0 12px!important;padding:13px 16px!important;background:#8b1744;color:#fff!important;border-radius:9px;font-size:20px!important;line-height:1.35}
.ehu-faq-item{display:block;margin:8px 0;border:1px solid #dce2eb;border-radius:9px;background:#fff;overflow:hidden}
.ehu-faq-item summary{position:relative;display:block;padding:13px 42px 13px 15px;color:#18243a;font-size:15px;font-weight:700;line-height:1.5;cursor:pointer;list-style:none}
.ehu-faq-item summary::-webkit-details-marker{display:none}
.ehu-faq-item summary:after{content:'+';position:absolute;right:15px;top:50%;transform:translateY(-50%);font-size:22px;color:#8b1744;font-weight:700}
.ehu-faq-item[open] summary{background:#fff5f8;color:#8b1744;border-bottom:1px solid #ead7df}
.ehu-faq-item[open] summary:after{content:'−'}
.ehu-faq-answer{padding:12px 15px;color:#303b4d;font-size:14px;line-height:1.7}
.related-posts{max-width:1050px;margin:22px auto;padding:0 14px}
@media(max-width:700px){.ehu-info-grid{grid-template-columns:1fr;gap:13px}.ehu-info-box h2{font-size:17px!important}.ehu-info-table th,.ehu-info-table td{padding:9px;font-size:14px}.faq-section{padding:0 12px}.faq-section>h2{font-size:18px!important}.ehu-faq-item summary{font-size:14px;padding:12px 38px 12px 12px}.ehu-faq-answer{font-size:14px;padding:10px 12px}}
</style>"""
    return rendered.replace('</style>', '</style>'+css, 1)

# FINAL BUILD OVERRIDE: keep the extra sections (FAQ, related posts, share buttons)
# in generated pages. The previous renderer override accidentally omitted them.
def build_html(job):
    body = _remove_post_images(build_html_body(job))
    extra = _remove_post_images(build_extra_sections(job))
    return build_html_head(job) + body + extra
