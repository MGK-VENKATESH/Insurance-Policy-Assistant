"""V3 scope resolution and streaming retrieval. No access to evaluation labels."""
import re,json,time,math,difflib
from pathlib import Path
from functools import lru_cache
from collections import Counter
from agent.assistant import registry,scope,issuer_patterns,bad,deny,verify,evidence,elapsed,safe,terms
import live_corpus as live
from retrieval.index import search,chunk,embed,query,tokens,fuse,np
from retrieval.lexical import lexical_tokens
from retrieval.rerank import rerank
from retrieval.release_graph import connect,traverse
P=live.policies
active={r['insurer_id'] for r in P.values()}
CONFIG=json.loads(Path('config/current.json').read_text())
assert CONFIG['snapshot']==live.snap
def normal(q):
    q=' '.join(tokens(q))
    for pat,repl in [(r'\bped\b','pre existing disease'),(r'\bhdfc\s*ergo\b','hdfc ergo'),(r'\bstarhealth\b','star health'),(r'\blici\b','lic'),(r'\bpreexisting\b','pre existing'),(r'\b(?:miss\w*|late|overdue)\b.{0,30}premium','grace period premium'),(r'\b(?:pregnancy|childbirth)\b','maternity'),(r'\b(?:not covered|exceptions)\b','exclusions')]:
        q=re.sub(pat,repl,q)
    vocab='ambulance maternity waiting exclusions premium deductible hospitalisation benefits surrender accident mediclaim comprehensive'.split()
    return ' '.join((difflib.get_close_matches(w,vocab,1,.84) or [w])[0] if len(w)>5 else w for w in q.split())
def title(r):
    return re.sub(r'\b(policy|clauses?|wordings?|lic s|new india|my|star|health insurance)\b',' ',normal(r['name'])).split()
titles={p:' '.join(title(r)) for p,r in P.items()}
def topic(q):
    for name,pat in [('waiting','waiting|pre existing|how long.*wait'),('exclusion','exclu|exception'),('condition','condition|eligib'),('definition','defin|means|meaning'),('limit','limit|maximum|cap '),('claim','claim|submit|paperwork'),('benefit','cover|benefit|payable')]:
        if re.search(pat,q):return name
    return 'wording'
@lru_cache(maxsize=1)
def vocabulary():
    # Lightweight routing index over existing BM25 tokens. Rank within each
    # selected edition separately, since raw per-shard scores are not comparable.
    return {p:set(re.findall('[a-z0-9]+',(live.root/f'{p}.bm25').read_text())) for p in P}
noise=set('please about compare versus vs similar available policies plans insurer company health life general insurance family individual tell explain show change switch now also does its them their those these simple english give me want know what difference between just only there any include applies get need required submitting happens waiting exclusion exclusions conditions benefits my policy this clause period'.split())
def keywords(q):return {w for w in terms(q)-noise if len(w)>2}
def resolve(x,prev):
    q=normal(x.question);orgs,codes=scope(' '.join(tokens(x.question)));orgs.update(scope(q)[0])
    if re.search(r'\bstar\b',q) and not orgs:orgs={'star'}
    compare=bool(re.search(r'\b(compare|comparison|versus|vs|difference|both)\b',q) or x.other or len(orgs)>1)
    old=prev.get('policies',[])
    intent=topic(q);category=x.category
    def stop(message):return dict(status='clarify',message=message,policies=[],resolved=q,intent=intent,clarification=True)
    if bad.search(x.question) or deny.search(x.question) or re.search(r'\b(guarantee|approve|reject)\b.*claim|will.*claim.*accepted',q):
        return dict(stop('I can explain wording, but cannot decide claims or recommend purchases.'),status='refuse')
    if orgs-active or re.search(r'\b(?:unknown|acme|xyz|geico|allianz direct|unitedhealth|aetna|metlife|bajaj|icici|sbi|niva|tata aig|reliance)\b',q):
        return stop('Verified wording is unavailable for that provider. Choose an indexed insurer in Filters.')
    if not orgs and re.search(r'\b(?!health\b|life\b|motor\b|travel\b|home\b|car\b|general\b|medical\b|accident\b|my\b|this\b|the\b|an\b|family\b|group\b|which\b|does\b|individual\b)\w+ insurance\b',q) and not x.policy:
        return stop('I cannot verify that provider or product. Which indexed policy do you mean?')
    if 'family health optima' in q or ('optima' in q and orgs=={'star'}):
        return stop('I cannot verify that product here. The indexed Star Health wording is Star Comprehensive. Would you like to check that edition?')
    if 'optima' in q and 'secure' not in q or re.search(r'\b(?:super star|red carpet|young star|star assure)\b',q):
        return stop('That product is not verified in this collection. Please select an available edition.')
    if re.search(r'\b(?:irdan\w+|[a-z]{5,9}\d{4,6}|512[a-z]\d{3})v\d+\b',q) and not codes:return stop('That UIN is not in the active collection.')
    version=re.search(r'\b(?:version |v)(\d{1,2})\b',q)
    clean=q
    for org in orgs:clean=issuer_patterns[org].sub(' ',clean)
    clean=' '.join(clean.split())
    matches=[p for p,t in titles.items() if len(t)>=6 and t not in ('mediclaim','insurance','rider','health','personal accident') and re.search(r'\b'+re.escape(t)+r'\b',q)]
    if 'optima secure' in q:matches.extend(p for p,t in titles.items() if 'optima secure' in t)
    if 'star comprehensive' in q:matches.extend(p for p,r in P.items() if r['insurer_id']=='star')
    specific=codes or set(matches)
    explicit=[p for p in [x.policy,x.other] if p]
    if x.insurer and orgs and orgs!={x.insurer}:return stop('Your insurer filter conflicts with this question. Clear it to switch.')
    if explicit and ((orgs and not orgs<={P[p]['insurer_id'] for p in explicit}) or (specific and not specific.intersection(explicit))):
        return stop('The selected policy differs from the question. Clear the policy filter to change editions.')
    if x.insurer:orgs={x.insurer}
    sectors=[k for k in ['health','life','general'] if k+' insurance' in q]
    if not sectors and re.search('maternity|ambulance|hospital|mediclaim|waiting|pre existing|family health',q):sectors=['health']
    if not category:
        category=next((c for c in sorted({r['category'] for r in P.values()},key=len,reverse=True) if c not in ('life','health','rider','group','term') and re.search(r'\b'+c.replace('-',' ')+r'\b',q)),'')
    if not category and 'family health' in q:clean+=' family floater';category='health'
    if not category and 'mediclaim' in q and not specific:category='health'
    if compare and old and len(orgs)==1 and not explicit and re.search(r'\bit\b|similar|this|that|previous',q):
        explicit=old[:1];category=category or P[old[0]]['category']
    elif not explicit and not specific and not orgs and not category and old and not version and ' insurance' not in q and not x.category and not x.insurer:
        if prev.get('clarification') and len(old)>1 and not compare:return stop('Which of the previous documents should I use? Select an edition or type its name.')
        explicit=old;compare=len(old)>1
    if not explicit and not specific and not orgs and not old and re.search(r'\b(my|this|that|its|it)\b',q) and not x.category:
        return stop('Which insurer or policy should I check? You can type its name or select it in Filters.')
    if intent=='wording' and len(sectors)<2 and prev.get('topic') and (compare or (prev.get('clarification') and (specific or orgs or x.policy)) or re.search(r'\bit\b|same|what about',q)):
        clean+=' '+prev['topic'];intent=topic(clean)
    if intent=='wording' and not keywords(clean) and not x.clause:clean+=' coverage benefits';intent='benefit'
    if intent=='claim':clean+=' claim form documents proof'
    if intent=='exclusion':clean+=' excluded not payable'
    if 'pre existing' in clean and intent=='waiting':clean+=' excluded until expiry months continuous coverage waiting period'
    if intent=='benefit' and not keywords(clean):clean+=' hospitalisation expenses payable reimbursement' if 'health' in sectors or 'star' in orgs else ' benefits payable sum insured'
    if 'family health' in q:clean+=' family floater members insured benefits'
    if compare and len(sectors)>1 and intent in ('wording','benefit'):clean+=' insurance benefits payable';intent='benefit'
    if intent=='exclusion':clean=clean.replace('what about','')
    if 'grace period' in clean:clean+=' payment days'
    if codes and 'uin' in clean:clean+=' policy wording'
    if 'mediclaim' in clean and not specific:clean=clean.replace('mediclaim','')
    for p in specific:
        if titles[p]:clean=clean.replace(titles[p],'')
    if explicit and any((x.category and P[p]['category']!=x.category) or (x.insurer and P[p]['insurer_id']!=x.insurer) or (version and P[p]['version']!='V'+version[1].zfill(2)) for p in explicit):
        return stop('The requested version or provider conflicts with your filters. Clear the edition or choose its listed version and category.')
    allowed=getattr(x,'allowed',None)
    pool=[p for p,r in P.items() if (allowed is None or p in allowed) and (not orgs or r['insurer_id'] in orgs) and (not category or r['category']==category) and (not specific or p in specific) and (not version or r['version']=='V'+version[1].zfill(2)) and (specific or not sectors or r['product_sector'] in sectors) and ('mediclaim' not in q or 'mediclaim' in r['name'].lower()) and ('rider' not in q or r['kind']=='rider')]
    if specific and not pool and not explicit:return stop('That product and insurer or version do not match an indexed edition.')
    if not pool and orgs and not category and not specific and not version and not explicit and 'rider' not in q:
        return stop('I cannot verify a matching product from this insurer. Please name the policy.')
    if specific and len(pool)>1 and not compare and not explicit:
        return dict(stop('Several editions match. Choose the UIN or version shown on your policy.'),choices=pool[:12])
    picks=explicit.copy()
    needs_search=not picks or compare and len(picks)==1
    if needs_search and pool:
        words=keywords(clean);v=vocabulary()
        pool.sort(key=lambda p:(-len(words&v[p]),P[p]['kind']=='rider',bool(P[p].get('historical')),-P[p]['units']))
        if len(sectors)>1 and compare:groups=[[p for p in pool if P[p]['product_sector']==s] for s in sectors]
        elif len(orgs)>1:groups=[[p for p in pool if P[p]['insurer_id']==s] for s in sorted(orgs)]
        else:groups=[pool]
        for group in groups:
            if not group:return stop('I cannot find a matching edition for both sides of that comparison.')
            candidates=[p for p in group if p not in picks]
            if candidates:picks.append(candidates[0])
        if len(picks)==1 and len(pool)>1:
            second=next((p for p in pool if P[p]['insurer_id']!=P[picks[0]]['insurer_id']),None) or next((p for p in pool if p not in picks),None)
            if second:picks.append(second)
    if len(orgs)>1 and not orgs<={P[p]['insurer_id'] for p in picks}:
        return stop('I could not match a policy for each named provider. Select the two editions to compare.')
    if not picks or compare and len(picks)<2:return stop('I need a matching policy for each requested product. Please select an indexed edition.')
    ambiguous=len(picks)>1 and not compare
    return dict(status='ready',policies=picks[:3],resolved=clean.strip() or q,topic=clean.strip() or q,intent=intent,comparison=compare,clarification=ambiguous,
        insurers=[P[p]['insurer_id'] for p in picks[:3]],categories=[P[p]['category'] for p in picks[:3]],versions=[P[p]['version'] for p in picks[:3]],message='These are separate examples. Which edition should I focus on?' if ambiguous else 'Each column describes one edition.' if compare else '')


@lru_cache(maxsize=4)
def window_index(p,mode):
    # Additional lab windows are ephemeral. Never alter the V2 experiment files.
    from rank_bm25 import BM25Okapi
    a=chunk(p,mode,live.load)
    return a,embed([h['text'] for h in a]),BM25Okapi([lexical_tokens(h['text']) for h in a])
def retrieve(p,q,method,mode,n,timing=None):
    kind={'naive':'dense','bm25':'bm25','dense':'dense'}.get(method,'hybrid')
    depth=max(n,CONFIG['depth'])
    if mode=='structure' or (live.root/f'{p}-{mode}.npy').exists():
        return search(p,q,kind,mode,CONFIG['k'],depth,live.root,timing)
    a,v,bm=window_index(p,mode)
    b=bm.get_scores(lexical_tokens(q));d=v@query(q)
    dense=np.argsort(-d,kind='stable')[:depth];sparse=np.argsort(-b,kind='stable')[:depth]
    order,scores=(dense,d) if kind=='dense' else (sparse,b) if kind=='bm25' else fuse([dense,sparse],CONFIG['k'])
    return [dict(a[i],score=float(scores[i])) for i in order[:depth]]
def restrictions(us,words):
    # Keep the entire verified candidate set, independently of primary top-k.
    out={}
    for key in ('exclusion','waiting','condition','limit'):
        group=[u for u in us.values() if key in u['tags']]
        group.sort(key=lambda u:(-len(words&set(tokens(u['text']))),not bool(re.search('excluded|not payable|months|shall',u['text'],re.I))))
        out[key]=[u['id'] for u in group]
    return out
def select(hits,us,q,intent,anchor):
    if anchor:return us.get(anchor)
    keys=keywords(q)-{'expiry','continuous','until','members','insured','reimbursement','sum','not','months','days','excluded','payable','form','proof','payment','disease','existing','pre','grace','documents','claim'}
    focus=set(tokens(q))&{'maternity','ambulance','dental','cataract','grace','premium','surrender','deductible','accident','death','cyber','cancer','travel'}
    candidates=[]
    for j,h in enumerate(hits):
        for i in h['ids']:
            u=us.get(i)
            if not u or u['text'] not in h['text']:continue
            t=u['text'].lower();w=set(tokens(t))
            if focus and not w&focus:continue
            if 'ambulance' in q and 'ambulance' not in w:continue
            if 'family floater' in q and not w&{'family','floater'}:continue
            if keys and not w&keys and not w&focus and 'pre existing' not in q and 'family floater' not in q:continue
            if 'pre existing' in q and not re.search(r'pre.?existing|\bped\b',t):continue
            if 'pre existing' in q and 'waiting' in q and 'grace period' in t:continue
            if 'grace period' in q and 'grace' not in w:continue
            if intent=='exclusion':
                if 'exclusion' not in u['tags']:continue
                # An exception or a heading alone cannot explain the exclusion.
                if re.search(r'this exclusion|read as follows|following exclusions',t):continue
                if not re.search(r'excluded|not payable|not (?:be )?covered|shall not|will not|not liable',t):continue
            if intent=='waiting' and not re.search(r'waiting|excluded|months|years',t):continue
            if intent=='claim' and not re.search('claim|documents|proof',t):continue
            score=2*(intent in u['tags'])+len(keys&w)+len(focus&w)-j*.14
            if re.search(r'\d+\s*(days|months|years)',t) and (intent=='waiting' or 'grace' in q):score+=4
            if 'pre existing' in q and 'excluded' in t:score+=4
            if 'ambulance' in q and 'ambulance' in t[:65]:score+=6
            if intent=='benefit' and re.search('expenses|reimburse|we will pay|shall pay|sum assured',t):score+=4
            if len(t)<60 or t.endswith(':'):score-=2
            if len(t)>480:score-=1
            candidates.append((score,u))
    return max(candidates,key=lambda x:x[0])[1] if candidates else None
def explain(u):
    # Use short, auditable glosses when a source itself contains the term.
    # They describe the language rather than resolving an individual claim.
    # Templates only refer to the selected clause. Do not infer claim eligibility
    # from a number or remove a negation when shortening a long sentence.
    t=' '.join(u['text'].split())
    number=re.search(r'\b\d+\s*(?:days|months|years)\b',t,re.I)
    if number and re.search('pre.existing',t,re.I) and re.search('excluded until|waiting period',t,re.I):
        return 'For pre-existing conditions, this restriction mentions '+number[0]+'. Check the start date and continuity requirements in the cited wording.'
    if number and 'grace period' in t.lower():
        return 'The grace-period clause mentions '+number[0]+'. Check the payment frequency and any other periods in the source before applying it.'
    if re.search(r'\bmeans\b',t,re.I) and 30<len(t)<270 and t.endswith('.'):
        return re.sub(r'^(?:\d+\.?\s+)?','',t)
    if len(t)<=260 and not t.endswith(':'):
        return ('The policy lists this restriction' if 'exclusion' in u['tags'] else 'The policy states')+' — “'+t+'”'
    lead=t[:170].rsplit(' ',1)[0]
    return 'The relevant passage begins “'+lead+'…” Open the source for the complete conditions.'
def qualify(chosen,us,q):
    # A reduction offered for an extra premium can look like a base waiting
    # period in isolation. Retrieve alternatives from this edition only.
    if not chosen:return '',[]
    if 'pre existing' in q and 'waiting' in q:
        related=[u for u in us.values() if re.search(r'pre.?existing|\bped\b',u['text'],re.I)
                 and re.search(r'\d+\s+months',u['text'],re.I) and re.search('excluded until|waiting period|expiry of',u['text'],re.I)]
        for u in related:
            m=re.search(r'from (\d+ months) to (\d+ months)',u['text'],re.I)
            if m and re.search('additional premium',u['text'],re.I) and 'reduction' in u['text'].lower():
                return f'This wording offers an optional reduction from {m[1]} to {m[2]} for an additional premium. Check your schedule to see whether you selected it.',[u]
        periods={}
        for u in related:
            for n in re.findall(r'\b\d+\s+months',u['text'],re.I):periods.setdefault(n,u)
        if len(periods)>1:
            return 'The wording mentions different periods for pre-existing conditions ('+', '.join(periods)+'). Check the applicable section and schedule before relying on either.',list(periods.values())
    if 'grace period' in q:
        for u in us.values():
            if 'grace period' in u['text'].lower() and re.search('monthly',u['text'],re.I) and len(set(re.findall(r'\d+\s*days',u['text'],re.I)))>1 and len(u['text'])<380:
                return 'The grace period depends on how often you pay. “'+u['text']+'”',[u]
    return explain(chosen),[]
def plain(u):
    text=u['text']
    # Translate contractual connectors without changing numbers or negations.
    replacements=[(r'\bshall not be liable\b','will not be responsible'),
      (r'\bshall not\b','must not'),(r'\bprior to\b','before'),
      (r'\bin the event of\b','in case of'),(r'\bprovided that\b','only if'),
      (r'\bsubsequent to\b','after'),(r'\bin respect of\b','for'),
      (r'\bnotwithstanding\b','despite'),(r'\bcommencement\b','start'),
      (r'\bexpiry\b','end'),(r'\bper annum\b','per year')]
    rewritten=text
    for pat,sub in replacements:rewritten=re.sub(pat,sub,rewritten,flags=re.I)
    if rewritten!=text and len(text)<350:return 'In simpler terms, '+rewritten
    labels={'exclusion':'This passage describes a restriction. Check exactly which events and exceptions it names.',
            'waiting':'This passage concerns a waiting period. Check when the period begins and whether it requires continuous cover.',
            'condition':'This passage sets out a condition. Check what must happen before the benefit applies.',
            'definition':'This passage defines how the policy uses a term.',
            'limit':'This passage describes a limit. Check the amount and time period together.'}
    return next((labels[k]+' ' for k in labels if k in u['tags']),'')+explain(u)
def run(x,ctx,method,cfg=None):
    from agent.generation import compose
    cfg=cfg or {}
    start=time.perf_counter();stages=Counter();docs=[];q=ctx['resolved']
    mode='fixed' if method=='naive' else x.chunking
    for p in ctx['policies']:
        yield 'Searching policy documents'
        t=time.perf_counter();d=live.load(p)
        us={u['id']:u for u in d['units'] if verify(p,u,d['pages'])}
        resolved=q
        if 'health insurance' in q and 'life insurance' in q and 'insurance benefits payable' in q:
            resolved='death benefit payable sum assured' if P[p]['product_sector']=='life' else 'hospitalisation treatment reimbursement medical expenses'
        from retrieval.clauses import rank,parts,topics
        sections=parts(x.question)
        enhanced=method in ('hybrid','bge') and mode=='structure' and not x.clause
        multi=enhanced and len(sections)>1
        direct=multi and all(len(topics(part))==1 for part in sections) and len(set(topics(x.question)))==len(sections) and not re.search(r'defin|meaning|reduc|waiv|cover|exclu',x.question,re.I)
        if multi:
            hits=rank(p,x.question,lambda part:retrieve(p,part,method,mode,x.top,stages),
                      rerank if method=='bge' or x.rerank else None)
        else:hits=retrieve(p,resolved,method,mode,x.top,stages)
        stages['retrieval']+=elapsed(t)
        if not multi and (method in ('bge','graph') or x.rerank):
            yield 'Reranking evidence'
            t=time.perf_counter();hits=rerank(q,hits[:max(x.top,10)])
            stages['reranking']+=elapsed(t)
        if method=='graph':
            yield 'Following policy relationships'
            t=time.perf_counter()
            with connect() as db:ids=traverse(db,p,[w for w in tokens(q) if len(w)>3])
            hits=[dict(text=us[i]['text'],ids=[i],score=None,graph=True) for i in ids if i in us]+[h for h in hits if not set(h['ids'])&set(ids)]
            stages['graph']+=elapsed(t)
        if enhanced and not multi:hits=rank(p,resolved,lambda _:hits)
        hits=hits[:x.top]
        if x.clause and x.clause not in us:raise ValueError('Unknown source interval')
        yield 'Checking exclusions and conditions'
        t=time.perf_counter();facets=restrictions(us,keywords(q));stages['restrictions']+=elapsed(t)
        yield 'Checking relevance'
        t=time.perf_counter();chosen=select(hits,us,resolved,ctx['intent'],x.clause)
        if not x.methods and not chosen and ctx['intent'] in ('waiting','exclusion'):
            # If top-k omits a restriction, check the independent evidence pool.
            pool=dict.fromkeys(facets['waiting']+facets['exclusion'])
            chosen=select([dict(ids=[i],text=us[i]['text']) for i in pool],us,resolved,ctx['intent'],None)
        coverage=ctx['intent']=='benefit' or ctx.get('primary_intent')=='coverage' or bool(re.search(r'\b(cover|covered|covers|coverage|payable)\b',x.question,re.I))
        if enhanced and ctx['intent']=='definition':
            subject=set(tokens(q))-set('how does this edition define definition defined defines meaning what is of the a an wording document plan policy term under in mean'.split())
            matches=[u for u in us.values() if subject and subject<=set(tokens(u['text'][:85])) and re.search(r'\b(means|defined as)\b',u['text'][:100],re.I)]
            if matches:chosen=matches[0]
        if coverage and not facets['exclusion']:chosen=None
        focus=keywords(resolved)-{'expenses','insurance','excluded','payable','not','coverage','benefits','charges','additional','period','months','days','payment','sum','medical','reimbursement','insured'}
        extra=[]
        if coverage:
            focus-=set('which apply periods waiting exclusions restrictions applicable what conditions'.split())
            for tag,values in facets.items():
                for i in values:
                    u=us[i]
                    if focus and not focus.intersection(tokens(u['text'])):continue
                    # Flattened benefit tables can mix plan columns and look like exclusions.
                    text=u['text'].lower()
                    if text.count('covered')>1 or text.count('up to')>1:continue
                    if tag=='exclusion' and not re.search(r'excluded|not payable|not (?:be )?covered|shall not|will not|not liable',text):continue
                    if len(u['text'])<480 and not u['text'].endswith(':'):
                        extra.append(u)
                        if tag!='exclusion' or sum('exclusion' in e['tags'] for e in extra)>=3:break
        # An explicit coverage question may also mention waiting periods.
        # Do not answer it from a time clause alone.
        if coverage and enhanced and not x.clause:
            covered=re.search(r'\bis\s+(.+?)\s+covered\b',x.question,re.I)
            if covered and not re.search(r'\b(not|never|excluded)\b',covered.group(1),re.I):
                subject=keywords(covered.group(1))-{'treatment','expenses','costs','charges','road'}
                if subject:
                    candidates=[u for u in us.values() if subject<=set(tokens(u['text'])) and len(u['text'])<700]
                    primary=next((u for u in candidates if re.search(r'\b(?:reimburse|payable|covered|excluded|shall pay|will pay|not liable)\b',u['text'],re.I)),None)
                    chosen=primary if facets['exclusion'] else None
                    extra=[u for u in extra if subject.intersection(tokens(u['text']))]
        # A single coincidental token (e.g. racing) cannot justify answering
        # a question whose other substantive term is absent from the edition.
        if chosen and coverage and not x.clause and x.pipeline=='validated':
            generic=set('can could would should may does include includes costs fees discuss about please relevant help check covered covering specific extra services service pay payments charges provisions details tell treatment plans need know want under include hospitalisation reimbursement examples benefits costs road emergency requested sudden during provider'.split())
            needed=focus-generic
            if needed and not needed<=vocabulary()[p]:chosen=None
        if chosen and cfg.get('relevance')=='strict' and focus and not focus.intersection(tokens(chosen['text'])) and not x.clause:chosen=None
        # The baseline only sees units associated with the retrieved windows.
        limited={i:us[i] for h in hits for i in h['ids'] if i in us} if method=='naive' else us
        if method=='naive':extra=[u for u in extra if u['id'] in limited]
        fallback,support=qualify(chosen,limited,resolved)
        stages['sufficiency']+=elapsed(t)
        assessment='missing' if not chosen else 'partial' if coverage and not any('exclusion' in u['tags'] for u in extra) else 'sufficient'
        trace={};citations=[];kind='abstention';response='I couldn’t verify enough relevant evidence for that question. Try a specific clause or benefit.'
        table=enhanced and not coverage and re.search(r'\b(?:table|sublimit|sub-limit|column|bonus example|year example)\b',x.question,re.I)
        calculation=None
        if enhanced and not coverage and not table:
            from agent.duration import calculate
            calculation=calculate(x.question, us.values())
            if calculation is not None:
                direct=False
                chosen=None
                support=[]
        if table:
            requested=re.search(r'\bpage\s+(\d+)',x.question,re.I)
            # Page text can lose the column labels. Compare the original table headers
            # within this edition, keeping the retrieved order to break ties.
            words=set(tokens(x.question))-set('is what the in a of for at on which'.split())
            candidates={}
            for i in [i for h in hits for i in h['ids']]+list(us):
                if i not in us:continue
                u=us[i];page=u['page']
                if page in candidates or requested and page!=int(requested[1]):continue
                tables=d['pages'][page-1].get('tables',[])
                headers=[' '.join(str(c or '') for c in t['rows'][0]) for t in tables if t.get('rows')]
                score=max((len(words.intersection(tokens(h))) for h in headers),default=0)
                if headers and (score or requested):candidates[page]=(score,u)
            match=max(candidates.values(),key=lambda pair:pair[0],default=(0,None))[1]
            chosen=None
            if match:
                citations=[match]
                response=f"I found a candidate table on page {match['page']} [1]. I can’t verify the exact row, plan and column together. Check the original table before using a limit."
                assessment='partial'
        if chosen and not (direct and not coverage):
            primary=support[0] if support else chosen
            items=list({u['id']:u for u in [primary,*support,*extra]}.values())
            if len(support)>1:assessment='conflicting'
            yield 'Writing a grounded explanation'
            try:
                draft=compose(x.question+' (focus: '+ctx['intent']+')',p,items,cfg,trace,coverage)
                kind='generated' if draft else 'extractive'
            except Exception as exc:
                trace['failure']=type(exc).__name__;draft=None;kind='unavailable'
            yield 'Verifying sources'
            t=time.perf_counter()
            stages['generation']+=trace.get('ms',0)
            stages['verification']+=trace.get('verification_ms',0)
            if draft:
                response=draft
                # A short exclusion summary can omit the notice or exception
                # that narrows it. Keep those qualifying words visible inline.
                if ctx['intent']=='exclusion' and re.search(r'disclosed|notified|except|unless|provided that',primary['text'],re.I):
                    response+='\nFull qualification — “'+primary['text']+'” [1]'
                if support and 'additional premium' in primary['text'].lower() and 'optional reduction' not in draft.lower():
                    response='This clause describes an optional reduction. [1] '+response
            else:
                label='Local model unavailable or response incomplete.' if kind=='unavailable' else 'I could not verify a generated explanation.'
                response=label+' Source-only fallback. '+fallback+' '+''.join(f'[{j+1}]' for j in range(max(1,len(support))))
                if coverage:
                    exclusion=next((u for u in items if 'exclusion' in u['tags']),None)
                    if exclusion and exclusion!=primary:response+='\nRestriction to check — “'+exclusion['text']+'” ['+str(items.index(exclusion)+1)+']'
                    response+=' I cannot confirm all applicable exclusions.'
            citations=items
            if trace.get('evidence') and draft:citations=[us[i] for i in trace['evidence']]
            if coverage:
                from agent.qualifiers import annotate
                # Preserve verified restrictions even when the generator selected fewer sources.
                seen={u['id'] for u in citations}
                for u in extra:
                    if u['id'] not in seen:
                        citations.append(u)
                        seen.add(u['id'])
                response=annotate(response,citations,extra)
                if 'cannot confirm all applicable' not in response:
                    response+='\nThese are candidate restrictions. I cannot confirm all applicable exclusions.'
                assessment='partial'
            chosen=primary
            if any(not verify(p,u,d['pages']) for u in citations):raise ValueError('Invalid citation')
            stages['verification']+=elapsed(t)
        if direct and not coverage and not table:
            # Quote each matched rule in full, preserving exception language and provenance.
            lines=[];citations=[];support=[]
            for part in sections:
                rule=next((us[h['ids'][0]] for h in hits if h.get('basis') and h['ids'][0] in us and us[h['ids'][0]] not in citations
                           and set(topics(part)).issubset(topics(h['text']))),None)
                if rule:
                    citations.append(rule)
                    lines.append(f"“{rule['text']}” [{len(citations)}]")
                else:lines.append("I could not verify this clause in the selected evidence.")
            support=list(citations)
            chosen=citations[0] if len(citations)==len(sections) else None
            assessment='partial' if not chosen else 'sufficient'
            response='\n\n'.join(lines)
            kind='extractive'
        if calculation is not None:
            response=calculation['text']
            citations=support=[us[i] for i in calculation['ids']]
            chosen=citations[0] if citations else None
            kind='calculation' if chosen else 'abstention'
            assessment='sufficient' if chosen else 'missing'
            trace={'tool':'elapsed duration','calculation':calculation.get('calculation')}
        docs.append(dict(policy=p,query=resolved,response=response,support=[u['id'] for u in support],primary=chosen['id'] if chosen else None,citations=[evidence(u) for u in citations],restrictions=facets,ranking=hits,generation=trace,answer_type=kind,sufficiency=assessment,verified_ids=[u['id'] for u in citations]))
    return dict(method=method,chunking=mode,documents=docs,stages=dict(stages),ms=elapsed(start),status='answer' if all(d['primary'] for d in docs) else 'insufficient',metrics=None)
