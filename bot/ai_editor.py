from __future__ import annotations
from datetime import date
import json, logging, os, re, time, requests, io, ast
from bs4 import BeautifulSoup
log=logging.getLogger('EUH_AI')
API='https://openrouter.ai/api/v1/chat/completions'
MODEL=os.getenv('OPENROUTER_MODEL','nvidia/nemotron-3.5-super-vl:free')
KEY=os.getenv('OPENROUTER_API_KEY','').strip()
BAD={'','not mentioned','not available','check notification','check official notification','as per rules','उपलब्ध नहीं','आधिकारिक अधिसूचना देखें','n/a','na','none','null','.'}
MONTH={'jan':1,'january':1,'feb':2,'february':2,'mar':3,'march':3,'apr':4,'april':4,'may':5,'jun':6,'june':6,'jul':7,'july':7,'aug':8,'august':8,'sep':9,'sept':9,'september':9,'oct':10,'october':10,'nov':11,'november':11,'dec':12,'december':12}

def clean(v):
    s=str(v or '').strip()
    for a,b in [('â€“','–'),('â€”','—'),('â€˜','‘'),('â€™','’'),('â€œ','“'),('â€�','”'),('â€¦','…'),('�','')]: s=s.replace(a,b)
    s=re.sub(r'\s+',' ',s).strip()
    # Reader-friendly terminology: replace difficult/old-fashioned 'करार' wording.
    s=re.sub(r'करार\s*आधारित', 'agreement के आधार पर', s, flags=re.I)
    s=s.replace('करार', 'agreement')
    return s

def real(v): return clean(v).casefold() not in BAD

def _pdf_text(url):
    if not url: return ''
    try:
        r=requests.get(url,timeout=35,headers={'User-Agent':'Mozilla/5.0 Education Update Hub'},allow_redirects=True)
        r.raise_for_status()
        data=r.content
        text=''
        try:
            import fitz
            doc=fitz.open(stream=data,filetype='pdf')
            text='\n'.join(page.get_text('text') for page in doc[:20])
            doc.close()
        except Exception:
            try:
                from pypdf import PdfReader
                reader=PdfReader(io.BytesIO(data))
                text='\n'.join((p.extract_text() or '') for p in reader.pages[:20])
            except Exception:
                text=''
        return clean(text)[:22000]
    except Exception as e:
        log.debug('PDF source unavailable: %s',e)
        return ''

def _fetch_page_and_pdf(url):
    """Return useful page text plus the first likely official PDF text."""
    if not url:
        return '', ''
    try:
        r=requests.get(url, timeout=30, headers={'User-Agent':'Mozilla/5.0 Education Update Hub'}, allow_redirects=True)
        r.raise_for_status()
        html=r.text or ''
        soup=BeautifulSoup(html,'html.parser')
        for x in soup(['script','style','noscript','svg','nav','footer','header','form']): x.decompose()
        page_text=clean(soup.get_text(' ',strip=True))
        pdf_urls=[]
        for a in soup.find_all('a', href=True):
            href=str(a.get('href') or '').strip()
            label=clean(a.get_text(' ',strip=True))
            if not href or href.startswith(('#','javascript:','mailto:')):
                continue
            from urllib.parse import urljoin
            full=urljoin(url,href)
            low=(href+' '+label).casefold()
            if '.pdf' in low or any(x in low for x in ('notification','advertisement','advt','detailed advertisement','notice pdf')):
                pdf_urls.append(full)
        # Prefer PDFs whose anchor text indicates notification/advertisement.
        pdf_urls=sorted(dict.fromkeys(pdf_urls), key=lambda u: (0 if '.pdf' in u.lower() else 1, len(u)))
        best_pdf=''
        for pdf_url in pdf_urls[:6]:
            text=_pdf_text(pdf_url)
            if len(text)>=300:
                best_pdf=text
                break
        return page_text, best_pdf
    except Exception as e:
        log.debug('Official page/PDF discovery failed: %s',e)
        return '', ''

def source_text(job):
    text=clean(job.get('content') or job.get('description') or job.get('notification_text_clean') or job.get('notification_text'))
    url=clean(job.get('url') or job.get('source_url') or job.get('official_website') or job.get('link'))
    pdf=clean(job.get('notification_pdf') or job.get('official_notification_pdf') or
              job.get('notification_pdf_url') or job.get('pdf_url') or job.get('notice_pdf') or
              job.get('advertisement_pdf') or job.get('official_pdf'))

    # A short listing page is often only a button/title shell. Always try the
    # attached notification PDF first, then discover a PDF from the official page.
    if pdf:
        pdf_text=_pdf_text(pdf)
        if len(pdf_text)>=300:
            return pdf_text[:26000]

    if url and len(text)<900 and (url.casefold().endswith('.pdf') or 'application/pdf' in url.casefold()):
        direct_pdf_text=_pdf_text(url)
        if len(direct_pdf_text)>=300:
            return direct_pdf_text[:26000]

    if url and len(text)<900:
        page_text, discovered_pdf=_fetch_page_and_pdf(url)
        if len(discovered_pdf)>=300:
            return discovered_pdf[:26000]
        if len(page_text)>len(text):
            text=page_text

    # Direct PDF URLs can be used even when the extension is hidden.
    if url and len(text)<300 and ('pdf' in url.casefold() or url.casefold().endswith('.pdf')):
        pdf_text=_pdf_text(url)
        if len(pdf_text)>=300:
            return pdf_text[:26000]

    # Last factual context: already-extracted fields.
    if len(text)<120:
        parts=[]
        for label,key in (
            ('Department','department'),('Vacancy','vacancy'),('Qualification','qualification'),
            ('Salary','salary'),('Age','age_limit'),('Fee','application_fee'),
            ('Selection','selection_process'),('Application start','application_start_date'),
            ('Last date','last_date'),('Exam date','exam_date'),
            ('Notification date','notification_date')
        ):
            v=clean(job.get(key))
            if v: parts.append(f'{label}: {v}')
        if parts:
            text=clean('Official listing title: '+clean(job.get('title'))+' | '+' | '.join(parts))
    return text[:26000]

def classify(title):
    t=clean(title).casefold()
    if any(x in t for x in ('admit card','admit-card','hall ticket','call letter','e-admit','प्रवेश पत्र')): return 'admit-card','Admit Card'
    if any(x in t for x in ('answer key','answer-key','answerkey','उत्तर कुंजी','उत्तरकुंजी')): return 'answer-key','Answer Key'
    if re.search(r'\b(result|results|merit list|score card|scorecard)\b',t) or 'परिणाम' in t: return 'result','Result'
    if 'syllabus' in t or 'पाठ्यक्रम' in t: return 'syllabus','Syllabus'
    if 'scholarship' in t or 'छात्रवृत्ति' in t: return 'scholarship','Scholarship'
    if any(x in t for x in ('entrance exam','entrance test','admission test','प्रवेश परीक्षा')): return 'entrance','Entrance Exam'
    if any(x in t for x in ('walk-in interview','walk in interview','interview schedule','interview','साक्षात्कार')): return 'interview','Interview'
    if any(x in t for x in ('examination schedule','exam schedule','exam date','examination date','schedule updated','important notice','notice regarding','regarding the examination','परीक्षा के आयोजन','परीक्षा तिथि','महत्वपूर्ण सूचना','सूचना')) and not any(x in t for x in ('applications are invited','application invited','apply online','online application','आवेदन आमंत्रित','ऑनलाइन आवेदन')): return 'notice','Notice'
    if any(x in t for x in ('recruitment','vacancy','vacancies','applications are invited','application invited','apply online','engagement of','appointment of','भर्ती','रिक्ति','आवेदन आमंत्रित')): return 'recruitment','Recruitment'
    # Official institutions often use "Advertisement No. ... for the post
    # of Professor/Officer/Engineer" instead of the word Recruitment. Treat
    # this only as a candidate signal; enrich() still requires source evidence
    # and the prompt/quality checks decide whether applications are actually open.
    role_terms=('professor','lecturer','faculty','teacher','engineer','officer',
                'scientist','technician','research fellow','junior fellow',
                'senior fellow','assistant','कर्मचारी','अधिकारी','शिक्षक',
                'प्रोफेसर','व्याख्याता')
    if (any(x in t for x in ('advertisement','advt','विज्ञापन','notification for the post'))
            and any(x in t for x in role_terms)):
        return 'recruitment','Recruitment'
    return 'notice','Notice'

def parse_json(v):
    if isinstance(v, dict):
        return v
    s=clean(v)
    if not s:
        return {}
    s=re.sub(r'^\s*```(?:json)?\s*', '', s, flags=re.I)
    s=re.sub(r'\s*```\s*$', '', s).strip()
    # First try the complete response.
    try:
        return json.loads(s)
    except Exception:
        pass
    # Then locate the first balanced JSON object. This handles providers
    # that add a short sentence before/after the JSON.
    begin=s.find('{')
    if begin>=0:
        depth=0; in_str=False; esc=False
        for i in range(begin,len(s)):
            ch=s[i]
            if in_str:
                if esc:
                    esc=False
                elif ch=='\\':
                    esc=True
                elif ch=='"':
                    in_str=False
                continue
            if ch=='"':
                in_str=True
            elif ch=='{':
                depth+=1
            elif ch=='}':
                depth-=1
                if depth==0:
                    candidate=s[begin:i+1]
                    try:
                        return json.loads(candidate)
                    except Exception:
                        # Common harmless provider formatting errors.
                        candidate=re.sub(r',\s*([}\]])', r'\1', candidate)
                        try:
                            return json.loads(candidate)
                        except Exception:
                            pass
                    break
    return {}


def normalize_date(v):
    s=clean(v)
    if not real(s): return ''
    def valid(day,month,year):
        try:
            date(year,month,day)
            return f'{day:02d}-{month:02d}-{year:04d}'
        except Exception:
            return ''
    # ISO / unambiguous year-first
    m=re.fullmatch(r'\s*(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\s*',s)
    if m:
        return valid(int(m.group(3)),int(m.group(2)),int(m.group(1)))
    # DD-MM-YYYY; if the second part is >12, also accept the common MM-DD-YYYY
    # form by swapping the first two parts. This prevents values such as
    # 08-23-2026 from surviving into the database.
    m=re.fullmatch(r'\s*(\d{1,2})[-/.](\d{1,2})[-/.](20\d{2})\s*',s)
    if m:
        a,b,y=map(int,m.groups())
        out=valid(a,b,y)
        if out:return out
        return valid(b,a,y)
    m=re.fullmatch(r'\s*(\d{1,2})\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember|t)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(20\d{2})\s*',s,re.I)
    if m:
        n=MONTH.get(m.group(2).lower().strip('.'))
        return valid(int(m.group(1)),n,int(m.group(3))) if n else ''
    return s

def call(prompt, retry=False, model=None):
    """Call a named OpenRouter model and return parsed JSON.

    Do not rely on openrouter/free's random model selection: a routed model may
    spend the entire output budget on reasoning and return no JSON content.
    The workflow supplies a primary and fallback free model explicitly.
    """
    model = (model or MODEL).strip()
    headers={
        'Authorization':f'Bearer {KEY}',
        'Content-Type':'application/json',
        'HTTP-Referer':'https://educationupdatehub.in',
        'X-Title':'Education Update Hub'
    }
    compact = (
        '\nCOMPACT OUTPUT: Return a concise complete JSON under 3500 tokens. '
        'summary: 2 Hindi sentences; intro: 2 Hindi sentences; exactly 4 short key_points; '
        'exactly 3 short FAQ objects. how_to and important_notes: brief. '
        'Do not include markdown or reasoning. Return the JSON object only.'
        if retry else ''
    )
    payload={
        'model':model,
        'messages':[
            {'role':'system','content':'You are a concise Hindi government-recruitment editor. Output only a complete valid JSON object. Do not reveal reasoning.'},
            {'role':'user','content':prompt + compact}
        ],
        'temperature':0,
        'max_tokens':8000 if retry else 7000
    }
    # Structured-output support differs between free providers. Try it first,
    # then retry the same model without response_format on an explicit 400.
    structured=dict(payload)
    structured['response_format']={'type':'json_object'}
    r=requests.post(API,headers=headers,json=structured,timeout=75)
    if r.status_code==429:
        try:
            detail=str(r.json().get('error',{}).get('message',''))[:300]
        except Exception:
            detail=(r.text or '')[:300]
        raise RuntimeError(f'OPENROUTER_RATE_LIMIT: {detail or "HTTP 429"}')
    if r.status_code==400:
        try:
            err=r.json(); msg=str(err.get('error',{}).get('message','')).lower()
        except Exception:
            msg=''
        if any(x in msg for x in ('response_format','json_object','structured output','unsupported')):
            r=requests.post(API,headers=headers,json=payload,timeout=75)
            if r.status_code==429:
                try:
                    detail=str(r.json().get('error',{}).get('message',''))[:300]
                except Exception:
                    detail=(r.text or '')[:300]
                raise RuntimeError(f'OPENROUTER_RATE_LIMIT: {detail or "HTTP 429"}')
    if not r.ok:
        try: detail=str(r.json().get('error',{}).get('message',''))[:350]
        except Exception: detail=(r.text or '')[:350]
        raise RuntimeError(f'OPENROUTER_HTTP_{r.status_code}: {detail}')
    data=r.json()
    choice=(data.get('choices') or [{}])[0]
    msg=choice.get('message') or {}
    content=msg.get('content')
    if isinstance(content,list):
        content=''.join(str(x.get('text','')) for x in content if isinstance(x,dict))
    finish=choice.get('finish_reason','unknown')
    parsed=parse_json(content)
    if not parsed:
        # Some reasoning models put their internal trace in `reasoning` and
        # leave content empty. Never treat that as a generated article.
        log.warning('AI_INVALID_JSON_RESPONSE | chars=%d | finish_reason=%s | model=%s | has_reasoning=%s',
                    len(str(content or '')), finish, model, bool(msg.get('reasoning')))
        if finish=='length' or not content:
            raise RuntimeError('AI_TRUNCATED_JSON')
        raise RuntimeError('AI_INVALID_JSON')
    parsed['_euh_model']=model
    return parsed


def hindi_score(text):
    s=clean(text)
    if not s: return 0.0
    letters=re.findall(r'[A-Za-z\u0900-\u097F]',s)
    hi=len(re.findall(r'[\u0900-\u097F]',s))
    return hi/max(1,len(letters))


def sanitize_salary(v):
    """Reject fee/navigation/OCR fragments masquerading as salary."""
    s=clean(v)
    if not real(s): return ''
    low=s.casefold()
    if any(x in low for x in ('application fee','exam fee','processing fee','fee','application charge','registration fee','page no','page number')):
        return ''
    # A bare tiny currency value is almost always a fee/navigation artefact.
    nums=[]
    for raw in re.findall(r'(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.[0-9]+)?)', low):
        try: nums.append(float(raw.replace(',','')))
        except Exception: pass
    if nums and max(nums) < 1000 and not any(x in low for x in ('stipend','per month','per day','per annum','remuneration')):
        return ''
    # Salary must carry an actual pay/remuneration signal.
    if not any(x in low for x in (
        'pay level','pay scale','basic pay','salary','remuneration','consolidated pay',
        'monthly pay','per month','per annum','per year','stipend','emolument',
        'pay matrix','level-','level '
    )):
        # A clear government pay-range with two currency endpoints is still
        # acceptable, but isolated currency values are not.
        if len(nums) < 2:
            return ''
    return s

def quality_rejection_reason(ai, forced_type='recruitment'):
    """Return a diagnostic reason instead of silently rejecting usable content."""
    if not isinstance(ai, dict):
        return 'AI_OUTPUT_NOT_OBJECT'
    title=clean(ai.get('title'))
    summary=clean(ai.get('summary'))
    intro=clean(ai.get('intro'))
    body=' '.join(clean(ai.get(k)) for k in ('summary','intro','how_to','important_notes'))
    combined=title.casefold()

    # Match whole words / complete phrases. A plain substring check for
    # "result" can reject unrelated words and is too aggressive.
    blocked=(
        r'\badmit[- ]card\b', r'\bhall ticket\b', r'\bcall letter\b',
        r'\banswer[- ]key\b', r'\bresults?\b', r'\bmerit list\b',
        r'\bselected candidates?\b', r'\bqualified candidates?\b',
        r'\bshortlisted candidates?\b', r'\bwaiting list\b',
        r'\bprevious[- ]year\b', r'\bquestion papers?\b',
        r'\bexam(?:ination)? schedule\b', r'\bcorrigendum\b',
        r'\bdate extension\b', r'\bextension of (?:the )?last date\b',
        r'\bre[- ]?schedule\b', r'\bindividual score\b',
        r'\bvice[- ]?chancellor\b', r'\bsecond term\b',
        r'\bre[- ]?appointed\b', r'\bselection list\b',
        r'चयनित उम्मीदवार', r'प्रतीक्षा सूची', r'उत्तर कुंजी',
        r'प्रवेश पत्र', r'कुलपति', r'पुनः नियुक्त', r'संशोधित तिथि'
    )
    if len(title)<20: return 'TITLE_TOO_SHORT'
    if len(summary)<120: return 'SUMMARY_TOO_SHORT'
    if len(intro)<100: return 'INTRO_TOO_SHORT'
    for pattern in blocked:
        if re.search(pattern, combined, re.I):
            return 'NON_RECRUITMENT_NOTICE:' + pattern
    ratio=hindi_score(body)
    if ratio < 0.22:
        return f'HINDI_CONTENT_LOW:{ratio:.2f}'
    if not isinstance(ai.get('key_points'),list) or len(ai.get('key_points') or [])<4:
        return 'KEY_POINTS_MISSING'
    if not isinstance(ai.get('faq'),list) or len(ai.get('faq') or [])<3:
        return 'FAQ_MISSING'
    # A bad/ambiguous salary value must be discarded, not used to reject the
    # entire recruitment article. Salary is optional unless the source states it.
    salary=clean(ai.get('salary'))
    if salary and not sanitize_salary(salary):
        ai['salary']=''
    # Recruitment/non-recruitment classification is derived from the source
    # title before prompting, not from model-generated category metadata.
    return ''


def quality_ok(ai, forced_type='recruitment'):
    return not quality_rejection_reason(ai, forced_type=forced_type)


def enrich(job):
    if not KEY: raise RuntimeError('OPENROUTER_API_KEY_MISSING')
    source=source_text(job)
    if len(source)<120:
        # Some listing adapters store only a PDF link in alternate fields.
        alternate = (job.get('official_notification_pdf') or job.get('notification_pdf_url') or
                     job.get('pdf_url') or job.get('notice_pdf'))
        if alternate:
            source = _pdf_text(clean(alternate))
    if len(source)<120: raise RuntimeError('AI_SOURCE_TOO_SHORT')
    forced,forced_cat=classify(job.get('title'))
    prompt=f'''आप Education Update Hub के वरिष्ठ हिंदी संपादक हैं। नीचे दिया गया स्रोत ही एकमात्र तथ्य-स्रोत है। स्रोत में जो नहीं है, उसका अनुमान बिल्कुल न लगाएँ।

लेखन नियम:
1) पूरा लेख स्वाभाविक, सरल और मानवीय हिंदी में लिखें। ऐसा लगे जैसे किसी अनुभवी हिंदी संपादक ने सरकारी सूचना पढ़कर पाठकों के लिए समझाकर लिखा है; शब्दशः अनुवाद, मशीन-जैसी भाषा, दोहराव और खोखले वाक्य न लिखें।
2) title को आकर्षक लेकिन तथ्यात्मक रखें। संस्था/पद/परीक्षा के आधिकारिक नाम English में रहने दे सकते हैं, लेकिन बाकी title हिंदी में रखें।
3) summary, intro, how_to और important_notes मुख्यतः हिंदी में हों। key_points और FAQ भी हिंदी में हों।
4) हर तथ्य केवल SOURCE से लें। vacancy, qualification, salary, age, fee, selection और dates में कुछ न मिले तो खाली रखें। कभी अनुमान न लगाएँ।
5) '₹500', 'Rs 29', page number, fee, application charge या navigation text को salary न मानें। Salary केवल स्पष्ट pay scale/pay level/remuneration/stipend/emoluments के प्रमाण पर दें।
6) परीक्षा कार्यक्रम, result, answer key, admit card, selected/qualified list, previous-year paper, corrigendum या केवल date-extension notice को नई recruitment न बनाएँ।
7) Recruitment तभी चुनें जब स्रोत वास्तव में vacancy/application/engagement के लिए आवेदन आमंत्रित करता हो। केवल किसी व्यक्ति की नियुक्ति, पुनर्नियुक्ति, पदस्थापना, कुलपति/अधिकारी की नियुक्ति या कार्यकाल बढ़ाने की खबर recruitment नहीं है।
8) Dates DD-MM-YYYY में रखें। URLs को न बदलें।
9) summary कम से कम 120 अक्षरों की, intro कम से कम 100 अक्षरों का, कम से कम 4 key_points, कम से कम 3 FAQ दें। Filler न लिखें।
10) summary, intro, how_to और important_notes सरल हिंदी में लिखें। पदों/संस्था के आधिकारिक नाम और तकनीकी शब्द ही English में रखें। English headings जैसे Important Dates/Job Details न लिखें।
11) उत्तर छोटा लेकिन पूरा रखें। स्रोत में न मिले तथ्य जोड़ने के बजाय खाली रखें।

Existing title: {clean(job.get('title'))}
URL: {clean(job.get('url'))}
Forced type: {forced}
SOURCE:
{source}

Return ONLY one valid JSON object with keys: title,summary,category,post_type,department,vacancy,qualification,salary,age_limit,application_fee,selection_process,exam_date,application_start_date,last_date,notification_date,intro,key_points,how_to,important_notes,faq. FAQ is an array of objects with question and answer.'''
    ai={}
    last_reason='AI_INVALID_JSON'
    # Two requests maximum per candidate: configured primary model, then one
    # explicitly configured free fallback. This keeps daily free-tier usage bounded.
    fallback_raw=os.getenv('OPENROUTER_FALLBACK_MODELS',
        'openrouter/free')
    models=[]
    for item in [MODEL] + [x.strip() for x in fallback_raw.split(',') if x.strip()]:
        if item and item not in models: models.append(item)
    models=models[:2]
    for attempt, selected_model in enumerate(models):
        try:
            ai=call(prompt, retry=(attempt==1), model=selected_model)
            # The source title is the authoritative signal for the post type.
            # Models sometimes label an actual open recruitment as "Notice"
            # or add result/selection wording to a generated title. Do not let
            # that metadata mistake discard a genuine application notice.
            if ai and forced == 'recruitment':
                generated_title=clean(ai.get('title'))
                bad_title_terms=(
                    'selected candidates','selection list','qualified candidates',
                    'shortlisted candidates','answer key','admit card','hall ticket',
                    'result of','merit list','चयनित उम्मीदवार','चयन सूची','परिणाम',
                    'उत्तर कुंजी','प्रवेश पत्र'
                )
                if (not generated_title or
                    any(term in generated_title.casefold() for term in bad_title_terms)):
                    ai['title']=clean(job.get('title'))
                ai['post_type']='recruitment'
                ai['category']='Recruitment'
        except RuntimeError as exc:
            reason=str(exc)
            if reason.startswith('OPENROUTER_RATE_LIMIT'):
                detail=reason.partition(':')[2].strip().casefold()
                daily_limit_markers=('free-models-per-day','requests per day','daily limit',
                                     'daily quota','50 requests','quota exceeded','free usage limit')
                if any(marker in detail for marker in daily_limit_markers):
                    raise RuntimeError('OPENROUTER_DAILY_LIMIT: '+reason)
                # A provider/model-specific throttle may affect only one endpoint.
                # Try the one configured fallback once; never loop or hammer the API.
                if attempt >= len(models)-1:
                    raise
                last_reason='OPENROUTER_MODEL_RATE_LIMIT'
                log.warning('AI_MODEL_RATE_LIMIT | title=%s | model=%s | trying one fallback',
                            clean(job.get('title')), selected_model)
                ai={}
                continue
            last_reason=reason.split(':',1)[0]
            log.warning('AI_MODEL_ATTEMPT_FAILED | title=%s | model=%s | reason=%s',
                        clean(job.get('title')), selected_model, last_reason)
            ai={}
        reject_reason=quality_rejection_reason(ai, forced_type=forced) if ai else ''
        if ai and not reject_reason: break
        if ai:
            last_reason='AI_QUALITY_REJECTED'
            _body=' '.join(clean(ai.get(k)) for k in ('summary','intro','how_to','important_notes'))
            log.warning('AI_QUALITY_REJECTED | title=%s | reason=%s | summary=%d | intro=%d | body=%d | hindi=%.2f | key_points=%d | faq=%d | model=%s',
                clean(job.get('title')), reject_reason,
                len(clean(ai.get('summary'))), len(clean(ai.get('intro'))), len(_body),
                hindi_score(_body),
                len(ai.get('key_points') or []) if isinstance(ai.get('key_points'),list) else 0,
                len(ai.get('faq') or []) if isinstance(ai.get('faq'),list) else 0,
                ai.get('_euh_model',selected_model))
        if attempt==0: time.sleep(.5)
    if not ai: raise RuntimeError(last_reason)
    if not quality_ok(ai, forced_type=forced): raise RuntimeError('AI_QUALITY_REJECTED')
    actual_model=ai.pop('_euh_model',MODEL)
    out=dict(job); typ,cat=classify(ai.get('title') or job.get('title'))
    if forced in {'notice','interview','admit-card','result','answer-key','syllabus','scholarship','entrance'}:
        typ,cat=forced,forced_cat
    elif forced=='recruitment':
        # Never allow an AI rewrite of a recruitment source to become a notice,
        # admit card, result or other non-recruitment article.
        # The source title is authoritative for the post type. The model may
        # shorten/rephrase the display title and omit recruitment keywords;
        # do not reject an otherwise valid recruitment article for that reason.
        typ,cat='recruitment','Recruitment'
    # The source title determines the content type. A model may produce a
    # shorter display title that omits the word "recruitment"; that must not
    # cause a genuine recruitment notice to be rejected as a generic notice.
    if forced == 'recruitment':
        typ, cat = 'recruitment', 'Recruitment'
        generated_title = clean(ai.get('title'))
        recruitment_markers = ('recruitment', 'vacancy', 'vacancies', 'भर्ती', 'रिक्ति', 'आवेदन')
        if not any(marker in generated_title.casefold() for marker in recruitment_markers):
            ai['title'] = clean(job.get('title')) or generated_title
    out['post_type']=typ; out['category']=cat
    for k in ('title','summary','department','vacancy','qualification','salary','age_limit','application_fee','selection_process','exam_date','application_start_date','last_date','notification_date','intro','how_to'):
        v=clean(ai.get(k))
        if k=='salary':
            v=sanitize_salary(v)
        if v: out[k]=normalize_date(v) if k in {'exam_date','application_start_date','last_date','notification_date'} else v
    if not out.get('title') or not out.get('summary'): raise RuntimeError('AI_EMPTY_CONTENT')
    for k in ('key_points','important_notes','faq'):
        if isinstance(ai.get(k),list): out[k]=ai[k]
    for k in ('vacancy','qualification','salary','age_limit','application_fee','selection_process','exam_date','application_start_date','last_date','notification_date'):
        if not real(out.get(k)): out[k]=''
    out['url']=clean(job.get('url')); out['apply_link']=clean(job.get('apply_link')); out['notification_pdf']=clean(job.get('notification_pdf')); out['official_website']=clean(job.get('official_website')) or out['url']; out['ai_generated']=True; out['ai_model']=actual_model
    return out
