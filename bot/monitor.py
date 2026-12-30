import logging,os,sys,inspect,json,re
from datetime import datetime,date
from pathlib import Path
from sources_manager import SourceManager
from scraper import scrape_all_sources
from parser import parse_jobs
from optimizer import run_optimizer
from database import load_jobs,save_jobs
from html_generator import generate_all,clean_output_directory
import homepage,category_generator
from sitemap_generator import update_sitemap
logging.basicConfig(level=logging.INFO,format='%(asctime)s | %(levelname)s | %(message)s'); log=logging.getLogger('EUH_FINAL')
MAX_AI=int(os.getenv('MAX_AI_POSTS_PER_RUN','5')); CANDIDATES=max(200,MAX_AI*40); MAX_CANDIDATE_ATTEMPTS=max(20,MAX_AI*4); ROOT=Path(__file__).resolve().parent.parent; ARCH=ROOT/'database'/'archive.json'
def norm(x): return (x[0] or [],x[1] or []) if isinstance(x,tuple) else (x or [],[])
def scrape_compat(s):
 p=inspect.signature(scrape_all_sources).parameters
 if 'workers' in p:return scrape_all_sources(s,workers=24)
 if 'max_workers' in p:return scrape_all_sources(s,max_workers=24)
 return scrape_all_sources(s)
def key(j):return str(j.get('job_id') or j.get('url') or j.get('title') or '').strip().casefold()
def unique(a):
 o=[];seen=set()
 for j in a or []:
  k=key(j)
  if k and k not in seen:seen.add(k);o.append(j)
 return o
def pdate(v):
 s=str(v or '').strip()
 # Accept common date formats, but never let malformed calendar values crash the publisher.
 patterns=(
  (r'^(\d{2})-(\d{2})-(20\d{2})$', lambda m:(int(m.group(3)),int(m.group(2)),int(m.group(1)))),
  (r'^(\d{2})/(\d{2})/(20\d{2})$', lambda m:(int(m.group(3)),int(m.group(2)),int(m.group(1)))),
  (r'^(20\d{2})-(\d{2})-(\d{2})', lambda m:(int(m.group(1)),int(m.group(2)),int(m.group(3)))),
 )
 # Detect MM-DD-YYYY before the day-first patterns when the second value
 # cannot be a month (e.g. 08-23-2026 means 23-08-2026).
 m=re.fullmatch(r'(\d{1,2})[-/](\d{1,2})[-/](20\d{2})',s)
 if m:
  a,b,y=map(int,m.groups())
  if b>12 and a<=12:
   try:return date(y,a,b)
   except ValueError:
    log.warning('Ignoring invalid date value: %r',v); return None
 for pat,parts in patterns:
  m=re.search(pat,s)
  if m:
   try:
    y,mo,d=parts(m)
    return date(y,mo,d)
   except (ValueError,TypeError):
    log.warning('Ignoring invalid date value: %r',v)
    return None
 return None
def deadline(j):
 for k in ('last_date','deadline','application_last_date','last_date_to_apply','closing_date','application_deadline'):
  d=pdate(j.get(k))
  if d:return d
 return None
def status(j):
 today=date.today(); d=deadline(j)
 if d and d<today:return 'Application Closed',True
 # AI recruitment pages without a deadline must not remain active forever.
 if j.get('ai_generated') or j.get('ai_model'):
  if d is None:
   for field in ('site_published_at','notification_date','publish_date','published_date','date'):
    old=pdate(j.get(field))
    if old:
     if old < today.replace(day=1):
      age=(today-old).days
      if age>120:return 'Application Closed',True
     break
 return 'Active',False

# Only genuine fresh opportunities should be sent to the AI editor.
# Return a reason as well as a boolean so future zero-candidate runs are diagnosable.
def ai_candidate_reason(j):
 t=str(j.get('title') or '').strip().casefold()
 if not t or len(t)<12: return 'TITLE_MISSING_OR_SHORT'

 # Updates about an existing examination/recruitment are not fresh applications.
 blocked=(
  'result','results','answer key','answer-key','admit card','admit-card',
  'hall ticket','score card','scorecard','merit list','selected candidates',
  'selected candidate','qualified candidates','qualified candidate',
  'previous year','previous years','question paper','question papers',
  'exam schedule','examination schedule','exam date','examination date',
  'interview schedule','corrigendum','extension of last date',
  'extension of date','revised schedule','date extended','provisional answer',
  'syllabus','shortlisted candidates','shortlisted candidate','final answer key',
  'waiting list','cut off','cut-off','score list','individual score',
  'call letter','main examination call letter','preliminary examination call letter',
  'provisionally selected','provisionally shortlisted','no candidate shortlisted',
  'list of candidates','candidate shortlisted','selected in second wait list',
  'second wait list','backlog vacancies (preliminary examination',
  'vice chancellor','vice-chancellor','kulapati','re-appointed','reappointed',
  'document correction','correction window','correction facility','application correction',
  'edit window','editing window','extension of application','last date extended',
  'application deadline extended','revised last date','date extension',
  'second term','कार्यकाल','कुलपति','पुनः नियुक्त','नियुक्त किया गया',
  'appointment announced','information handout','exam handout',
  'phase ii handout','phase 2 handout','information bulletin'
 )
 if any(x in t for x in blocked): return 'EXAM_OR_SELECTION_UPDATE'

 # Do not spend AI calls on records whose structured application deadline has
 # already passed. The same check is repeated after enrichment because some
 # adapters expose the deadline only in the official PDF text.
 raw_deadline=deadline(j)
 if raw_deadline and raw_deadline < date.today(): return 'EXPIRED_APPLICATION_DEADLINE'
 if any(x in t for x in (
  'press release','press-release','gazette','act,','act ','rti officer',
  'rti officers','faq','notice to the candidates','marks of the candidates',
  'eligible and ineligible candidates','refund of fee','refund of fees',
  'stands cancelled','cancellation of','preference selection'
 )): return 'GENERAL_NOTICE_OR_CANCELLED'

 years=[int(y) for y in re.findall(r'\b(20\d{2})\b',t)]
 if years and max(years) < date.today().year: return 'OLD_YEAR_IN_TITLE'

 direct_signals=(
  'applications are invited','application invited','apply online',
  'online application','registration from','registration starts',
  'walk-in','walk in','भर्ती','रिक्ति','आवेदन आमंत्रित',
  'ऑनलाइन आवेदन','सीधी भर्ती'
 )
 if any(x in t for x in direct_signals): return ''

 recruitment_terms=(
  'recruitment','vacancy','vacancies','engagement of','apprentice',
  'apprenticeship','अप्रेंटिस','भर्ती','रिक्ति'
 )
 if not any(x in t for x in recruitment_terms):
  # Some official boards title an open vacancy as an advertisement/notification.
  if not any(x in t for x in ('advertisement','notification for the post','career opportunity')):
   return 'NO_RECRUITMENT_SIGNAL'

 # Different source adapters use different field names for the same official PDF/link.
 evidence_fields=(
  'last_date','deadline','application_last_date','last_date_to_apply',
  'closing_date','application_deadline','application_start_date',
  'apply_link','application_link','online_application_url','vacancy',
  'notification_pdf','official_notification_pdf','notification_pdf_url',
  'pdf_url','notice_pdf','advertisement_pdf','official_pdf'
 )
 has_application_evidence=any(str(j.get(k) or '').strip() for k in evidence_fields)
 source_url=str(j.get('url') or j.get('source_url') or j.get('official_website') or '').strip().casefold()
 if source_url.endswith('.pdf') or '.pdf?' in source_url:
  has_application_evidence=True
 # Some official university/department career pages publish only a title
 # such as "Advertisement No. ... for the post of Professor" and expose the
 # PDF behind a button or a detail page. Do not reject these before the AI
 # editor gets a chance to fetch and verify the official source.
 role_terms=(
  'professor','associate professor','assistant professor','lecturer',
  'teacher','faculty','engineer','officer','scientist','technician',
  'research fellow','junior fellow','senior fellow','assistant',
  'कर्मचारी','अधिकारी','शिक्षक','प्रोफेसर','व्याख्याता'
 )
 advertisement_signal=any(x in t for x in (
  'advertisement','advt','advertisement no','notification for the post',
  'विज्ञापन','अधिसूचना'
 ))
 named_post=any(x in t for x in role_terms)
 if not has_application_evidence and not (advertisement_signal and named_post and source_url.startswith(('http://','https://'))):
  return 'NO_APPLICATION_OR_OFFICIAL_DOCUMENT_EVIDENCE'
 return ''

def ai_candidate(j):
 return not ai_candidate_reason(j)

# -------------------- AdSense / Public Quality Gate --------------------
# Keep low-value notification shells out of public pages. These records may
# remain in archive.json for traceability, but they are never rendered.
PUBLIC_BLOCKED = (
    'selection list','selection-list','result of','re-examination result',
    're-examination results','answer key','answer-key','admit card','admit-card',
    'hall ticket','call letter','preference selection','waiting list',
    'qualified candidates','selected candidates','shortlisted candidates',
    'extension of last date','extension of date','date extended','last date extended',
    'stands cancelled','cancelled','cancellation of','refund of fees','refund of fee',
    're-examination','exam schedule','examination schedule','exam date',
    'interview schedule','corrigendum','press release','press-release',
    'appointment of','re-appointed','reappointed','second term','vice chancellor',
    'vice-chancellor','kulapati','कार्यकाल','कुलपति','पुनः नियुक्त',
    'नियुक्त किया गया','चयन सूची','चयनित उम्मीदवार','उत्तर कुंजी','प्रवेश पत्र',
    'परिणाम','अंतिम तिथि बढ़ी','तिथि बढ़ी','रद्द','शुल्क वापसी'
)
RECRUITMENT_SIGNALS = (
    'recruitment','vacancy','vacancies','applications are invited',
    'application invited','apply online','online application','registration',
    'engagement of','walk-in','walk in','apprentice','apprenticeship',
    'भर्ती','रिक्ति','आवेदन आमंत्रित','ऑनलाइन आवेदन','पंजीकरण','अप्रेंटिस',
    'सीधी भर्ती'
)

def public_quality_ok(j):
    """Hide low-value automated pages while preserving manually written posts."""
    if not isinstance(j, dict):
        return False
    if not (j.get('ai_generated') or j.get('ai_model')):
        return True
    try:
        from quality_gate import is_publishable
        return bool(is_publishable(j))
    except Exception:
        log.exception('Public quality gate failed for %s', j.get('title'))
        # Fail closed for AI-generated pages; manual pages are preserved above.
        return False


def split_public_records(live, archived):
    """Move clearly low-value live records to archive and hide them from HTML."""
    clean_live=[]; moved=[]
    for j in live or []:
        if public_quality_ok(j):
            clean_live.append(j)
        else:
            j=dict(j)
            j['status']='Archived - Low Value'
            j['is_expired']=True
            moved.append(j)
    clean_archive=[j for j in (archived or []) if public_quality_ok(j)]
    hidden_archive=[j for j in (archived or []) if not public_quality_ok(j)]
    hidden_archive.extend(moved)
    return unique(clean_live), unique(hidden_archive), unique(clean_archive)

def load_arch():
 try:return json.loads(ARCH.read_text(encoding='utf8')) if ARCH.exists() else []
 except:return []
def save_arch(a):
 ARCH.parent.mkdir(parents=True,exist_ok=True); ARCH.write_text(json.dumps(unique(a),ensure_ascii=False,indent=2),encoding='utf8')
def main():
 try:
  log.info('Education Update Hub | FINAL AI PUBLISHER')
  sources=SourceManager().get_html_sources(); raw,failed=norm(scrape_compat(sources)); parsed=parse_jobs(raw)
  log.info('Links=%d FailedSources=%d Parsed=%d',len(raw),len(failed),len(parsed))
  if not parsed:
   log.error('NO_PARSED_SOURCE_RECORDS | Scraper returned no usable job URLs; no new post can be published.')
   return
  old=unique(load_jobs())
  archive=load_arch()
  # Use ALL existing live + archived records for deduplication. This prevents
  # previously published manual/AI items from being treated as fresh again.
  known=unique(old+archive)
  # Always initialize fresh before optimizer output is inspected.
  # This keeps the publisher safe even if optimizer returns None/list/dict.
  fresh=[]
  try:
   result=run_optimizer(known,parsed)
   if isinstance(result,dict):
    fresh=unique(result.get('new_jobs') or [])
   elif isinstance(result,list):
    fresh=unique(result)
  except Exception:
   log.exception('Optimizer failed; continuing with an empty fresh list')
   fresh=[]
  known_keys={key(j) for j in known if key(j)}
  new=[]; seen=set(); rejected_type=0; rejected_duplicate=0; rejection_reasons={}; rejection_examples=[]
  for j in fresh:
   reason=ai_candidate_reason(j)
   if reason:
    rejected_type += 1
    rejection_reasons[reason]=rejection_reasons.get(reason,0)+1
    if len(rejection_examples)<12: rejection_examples.append((reason,str(j.get('title') or '')[:180]))
    continue
   k=key(j)
   if k and k not in known_keys and k not in seen:
    seen.add(k); new.append(j)
   else:
    rejected_duplicate += 1
   if len(new)>=CANDIDATES: break
  # Rank a larger candidate pool instead of taking only the first five.
  # The previous code selected exactly five sources; if those five failed
  # extraction/quality checks, the whole daily run ended with NewAI=0.
  def rank_candidate(j):
   t=str(j.get('title') or '').casefold()
   score=0
   for x in ('applications are invited','apply online','online application','registration from','recruitment of','recruitment –','recruitment -','भर्ती','आवेदन आमंत्रित'):
    if x in t: score+=4
   if j.get('notification_pdf') or j.get('official_notification_pdf') or j.get('pdf_url'): score+=3
   if j.get('last_date') or j.get('application_start_date'): score+=2
   if j.get('vacancy'): score+=1
   # Prefer sources that already carry useful text; source_text() can still
   # fetch the official page/PDF when this field is short.
   source_len=max(len(str(j.get(k) or '')) for k in
                  ('content','description','notification_text','notification_text_clean'))
   score += min(source_len,5000)/500
   return (-score, -source_len, str(j.get('title') or '').casefold())

  new=sorted(new,key=rank_candidate)[:max(30,MAX_AI*8)]
  max_candidate_attempts=min(len(new), MAX_CANDIDATE_ATTEMPTS)
  log.info('NEW POST SELECTION | Existing=%d | Archived=%d | FreshValid=%d | AIEligible=%d | MaxAttempts=%d | Target=%d | RejectedType=%d | Duplicate=%d',
           len(old),len(archive),len(fresh),len(new),max_candidate_attempts,MAX_AI,rejected_type,rejected_duplicate)
  log.info('AI CANDIDATE REJECTION REASONS | %s', json.dumps(rejection_reasons,ensure_ascii=False,sort_keys=True))
  for reason,title in rejection_examples:
   log.info('AI CANDIDATE SKIPPED | %s | %s',reason,title)
  if len(new)<MAX_AI:
   log.warning('AI_TARGET_LIMITED | Only %d genuinely new eligible source(s) found; will not recycle old posts',len(new))
  from ai_editor import enrich
  made=[]
  candidate_attempts=0
  for raw_job in new:
   if len(made)>=MAX_AI:break
   if candidate_attempts>=max_candidate_attempts:break
   candidate_attempts += 1
   try:
    j=enrich(dict(raw_job))
    j['ai_generated']=True
    j['site_published_at']=datetime.now().strftime('%Y-%m-%d')

    # Only a positively classified recruitment article can enter the public
    # recruitment pipeline. AI-generated Notice/Result/Admit Card items are
    # discarded here rather than being added to archive.json as low-value pages.
    post_type=str(j.get('post_type') or '').strip().casefold().replace('_','-')
    category=str(j.get('category') or '').strip().casefold()
    if post_type not in {'recruitment','recruit'} and 'recruit' not in category:
     log.info('AI REJECTED | NOT_RECRUITMENT | %s | post_type=%s | category=%s',
              raw_job.get('title'),post_type,category)
     continue

    j['status'],j['is_expired']=status(j)
    if j['is_expired']:
     log.info('AI REJECTED | EXPIRED_APPLICATION | %s | last_date=%s',
              raw_job.get('title'),j.get('last_date') or '')
     continue

    made.append(j)
    log.info('AI OK | %s | %s',j.get('title'),j.get('category'))
   except RuntimeError as e:
    if str(e).startswith(('OPENROUTER_RATE_LIMIT','OPENROUTER_DAILY_LIMIT')):log.error('OpenRouter limit -> STOP AI safely: %s',e);break
    log.warning('AI skipped: %s | %s',raw_job.get('title'),e)
   except Exception:log.exception('AI failed: %s',raw_job.get('title'))
  if not made and not old:return
  live=unique(old+made); archive=unique(archive); still=[]
  for j in live:
   j['status'],j['is_expired']=status(j)
   if j['is_expired']:archive.append(j)
   else:still.append(j)
  archive=unique(archive)
  for j in archive:j['status']='Application Closed';j['is_expired']=True
  # Final public-quality pass: keep weak/notification-only records out of
  # homepage, categories and generated post HTML. They remain in archive.json
  # only for internal traceability.
  still, hidden_archive, visible_archive = split_public_records(still, archive)
  archive = unique(hidden_archive + visible_archive)
  save_arch(archive); save_jobs(still)
  clean_output_directory()
  all_public=unique(still + visible_archive)
  generate_all(all_public,category_jobs=still)
  category_generator.build_categories(still); homepage.run(still)
  from archive_generator import build_archive; build_archive(visible_archive)
  try:update_sitemap(all_public)
  except TypeError:update_sitemap()
  log.info('DONE | Live=%d Archived=%d NewAI=%d Target=%d CandidateAttempts=%d',len(still),len(archive),len(made),MAX_AI,candidate_attempts)
 except Exception:log.exception('Fatal Error');sys.exit(1)
if __name__=='__main__':main()
