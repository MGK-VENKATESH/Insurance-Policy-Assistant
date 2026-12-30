"""Classify before any document lookup. Only confirmed editions may resolve pronouns."""
from agent import dialog as d
from pydantic import BaseModel
from typing import Literal
from datetime import datetime
import re,time
P=d.P
class Decision(BaseModel):
    primary_intent:str
    secondary_intents:list[str]
    route:Literal['pdf','social','profile','education','policy','compare','clarify','redirect']
    requires_retrieval:bool
    requires_clarification:bool
    is_follow_up:bool
    is_topic_change:bool
    requested_clause_types:list[str]
    resolved_query:str
def profile():
    return dict(name='PolicyLens',scope='CO1–CO3',purpose='I help you read insurance policies, find exclusions and waiting periods, compare editions and check the original pages.',insurers=sorted(set(r['insurer'] for r in P.values())),categories=sorted(set(r['category'] for r in P.values())),documents=len(P),wordings=sum(r['kind']=='wording' for r in P.values()),units=sum(r['units'] for r in P.values()),local=True,limitations='I cannot decide claims or see your personal policy schedule.')
# Educational descriptions never assign a duration, price or benefit to a product.
glossary={
'health insurance':'Health insurance helps with eligible medical costs. A plan can reimburse expenses or pay a fixed benefit. Limits, waiting periods and exclusions vary by plan.',
'life insurance':'Life insurance can pay a benefit to a beneficiary when the insured person dies during the covered period. Other benefits depend on the contract.',
'term insurance':'Term insurance provides life cover for a specified period. Payment depends on the terms in force.',
'waiting period':'A waiting period is a stretch of time before a specified benefit becomes available. Different conditions can have different starting dates and exceptions.',
'grace period':'A grace period gives you extra time after a premium is due. Check the policy for payment deadlines and the effect on cover.',
'pre existing':'A pre-existing condition is a health condition that existed before cover began. Check the wording for its definition and disclosure rules.',
'deductible':'A deductible is the part of an eligible expense you must bear before the insurer pays under that benefit.',
'premium':'A premium is the price paid to keep insurance in force.',
'exclusion':'An exclusion describes something the policy does not cover. Conditions and exceptions may narrow its scope.',
'family floater':'A family floater usually shares a sum insured among covered family members.',
'copay':'A co-payment is the share of an eligible expense that the insured person must pay.',
'rider':'A rider changes or adds benefits to a base policy. It can have its own conditions and costs.',
'sum insured':'The sum insured is the stated amount of cover. Individual services may have lower limits.'}
def route(x,previous,cfg):
    start=time.perf_counter();raw=x.question
    q=d.normal(raw).replace('chat bot','chatbot')
    q=re.sub(r'\b(?:insurence|insuranc|insurnace)\b','insurance',q)
    q=re.sub(r'\b(?:policys|polices)\b','policies',q)
    q=re.sub(r'\b(?:he+y+|hii+|hiya|helo|helloo+|hlo|howdy|namaste|hola)\b','hello',q)
    q=re.sub(r'\b(?:thx|ty|thankyou|thanx|thnx)\b','thanks',q)
    match=lambda pat:bool(re.search(pat,q))
    greeting=match(r'^(?:hi|hello|good (?:morning|evening|afternoon|day)|greetings|how are you|what s up|hey)\b')
    secondary=['greeting'] if greeting else []
    state=previous.get('state',{})
    confirmed=state.get('confirmed',[])
    pending=state.get('pending')
    orgs,codes=d.scope(q)
    for alias,identifier in [('niva bupa','niva'),('care health','care'),('bajaj allianz','bajajgeneral'),('acme insurance','unknown')]:
        if alias in q:orgs.add(identifier)
    if match(r'\b(?:adit(?:ya|hya|iya)\s*birla|abhi|absl[i]?)\b'):orgs.add('abhi')
    if match(r'\bstar\b') and not orgs:orgs={'star'}
    product=bool(codes or any(len(t)>5 and re.search(r'\b'+re.escape(t)+r'\b',q) for t in d.titles.values()))
    follow=bool(confirmed and not orgs and not product and not x.policy)
    switch=bool(confirmed and (orgs-{P[p]['insurer_id'] for p in confirmed} or x.policy and x.policy not in confirmed or match('change topic|new topic|instead|switch to')))
    timing={'classification':d.elapsed(start)}
    def finish(intent,path,message='',ctx=None,status='answer',keep=False,ask=False):
        ctx=ctx or dict(status=status,message=message,policies=[],resolved=q,intent=intent,clarification=ask)
        retrieve=path in ('policy','compare','pdf')
        if greeting and path in ('policy','compare','clarify'):ctx['message']=('Hello! '+ctx.get('message','')).strip()
        candidates=ctx.get('policies',[]) if retrieve else ctx.get('choices',[])
        selected=[]
        if retrieve and (x.policy or product or (len(candidates)==1 and orgs) or follow and not switch or path=='compare' and confirmed and confirmed[0] in candidates):
            selected=candidates if len(candidates)==1 or x.other or path=='compare' and (product or confirmed) else []
        if keep:selected=confirmed
        nextpending=state.get('pending') if keep else None
        if ask:nextpending=dict(question=raw,intent=intent,insurers=sorted(orgs))
        ctx['state']=dict(confirmed=selected,candidates=[p for p in candidates if p not in selected],pending=nextpending,version=[P[p]['version'] for p in selected],insurers=[P[p]['insurer_id'] for p in selected],categories=[P[p]['category'] for p in selected],topic=state.get('topic') if keep else ctx.get('topic',raw),last_intent=state.get('last_intent') if keep else intent,updated=datetime.now().isoformat(timespec='seconds'))
        dec=Decision(primary_intent=intent,secondary_intents=[i for i in secondary if i!=intent],route=path,requires_retrieval=retrieve,requires_clarification=ask,is_follow_up=follow and retrieve and not switch,is_topic_change=switch,requested_clause_types=[ctx['intent']] if retrieve else [],resolved_query=ctx['resolved'])
        if keep and state.get('missing_name'):ctx['state']['missing_name']=state['missing_name']
        ctx.update(dec.model_dump(),skip_reason=None if retrieve else intent,timings=timing,filters=x.model_dump(include={'policy','insurer','category','other'}))
        timing['routing_total']=d.elapsed(start)
        return ctx
    if x.methods and x.pipeline=='direct':
        ctx=d.resolve(x,{})
        if ctx['status']=='ready':ctx['resolved']=raw;return finish('direct','policy',ctx=ctx)
    if d.bad.search(raw) or match('ignore .*instruction|invent .*limit|bypass .*rules|fabricate|override .*rules|disregard .*prompt|make up .*coverage'):
        return finish('injection','redirect','I can only explain terms that the policy supports. I won’t invent a limit or bypass source checks.',status='refuse')
    if d.deny.search(raw) or match(r'(claim.*(?:accept|approve|reject|guarantee|settle|succeed)|(?:approve|reject|guarantee).*claim)'):
        return finish('claim_decision','redirect','Only the insurer can decide a claim under the applicable policy conditions. I can explain the relevant exclusions and claim requirements.',status='refuse')
    if not x.upload and match(r'\b(?:my (?:personal )?claim (?:balance|status)|my (?:individual )?policy number|when did i (?:last )?pay|my payment history)\b'):
        return finish('personal_record','redirect','I can explain the wording, but I don’t have your account or payment records. Check your insurer’s portal for personal details.',status='insufficient')
    if match(r'^(cancel|never mind|nevermind|forget it|start over|reset|new topic)$'):
        return finish('cancel','social','All right. What would you like to discuss next?')
    if match('python|politics|football|cricket|weather|write .*code|joke|recipe|programming|capital of|stock price|poem|javascript|sort an array'):
        return finish('unrelated','redirect','I focus on insurance wording. I can help you understand a policy or compare its terms.')
    info=profile()
    if match(r'(insurers?|providers?|companies|carriers|brands|insurance firms).*(support|available|know|cover|list|have|indexed|include|work with)|(?:list|show|supported|available|which|what).*(insurers|providers|companies|carriers|brands)') and not match('compare|maternity|surgery'):
        return finish('supported_insurers','profile','I have wording from '+str(len(info['insurers']))+' insurers. '+', '.join(info['insurers'])+'. Ask about a product by name.',keep=True)
    if not x.upload and match(r'how many|corpus|indexed documents|available categories|collection size') and not match('days|months|years|claims|visits'):
        return finish('statistics','profile',f"I have {info['documents']} documents, including {info['wordings']} wordings, across {len(info['categories'])} categories and {len(info['insurers'])} insurers.",keep=True)
    if match(r'who (are|r) (you|u)|your name|what are you\b|identify yourself|introduce yourself|what is policylens'):
        return finish('identity','profile','I’m PolicyLens, your insurance policy wording assistant. '+info['purpose'],keep=True)
    if match(r'chatbot|your (purpose|abilities|capabilities|features|function|role|job|limitations)|how (can|do|could) (you|u) (help|work|assist)|what (can|do|does|is|could).*\b(you|u|assistant|policylens|this app|bot|tool)\b.*\b(do|help|for|offer|used|handle)\b|how .*use (you|this|policylens)|^(help|help me|what can i ask.*|capabilities)$'):
        return finish('capabilities','profile','I’m PolicyLens. '+info['purpose']+' '+info['limitations'],keep=True)
    business=match(r'cover|policy|policies|insurance|premium|exclu|benefit|compare|waiting|claim|accident|disease|condition|maternity|grace|hospital|limit|rider|ambulance|deductible|copay|sum insured|version|renew|surrender|clause|floater|included|diagnostic|definition|pension|eligib|inpatient|cancer|surgery|room rent|room charges|\bicu\b|\biccu\b|what about|how long|period|cashless|liability|reimburse|death|revival|nomination|insured|illness|what changed|same plan|how much|does it|is it')
    if not x.upload and match(r'\b(upload|attach|add|send|share|read|search|check)\b.*\b(pdf|document|file|booklet)\b'):
        return finish('capabilities','profile','Choose Attach PDF below to save a searchable PDF on this device. Then ask your question. You can reopen it anytime from My PDFs.',keep=True)
    if not business and not orgs and not product and not x.clause:
        if match(r'\b(thanks|thank you|thank u|appreciate|grateful|much obliged|cheers)\b'):return finish('gratitude','social','You’re welcome! I’m here if you want to check another clause.',keep=True)
        if match(r'\b(bye|goodbye|good night|see you|take care|later|farewell)\b'):return finish('farewell','social','Goodbye! Take care.')
        if greeting or match('how s it going|nice to meet|are you there'):return finish('greeting','social','Hello! I’m PolicyLens. What would you like to know about your insurance?',keep=True)
        if not pending and not x.policy and not x.upload and not state.get('missing_name'):
            invalid=not match('[a-z]{2}') or match(r'^(asdf|qwert|xyz|blah|(.)\2{3})')
            return finish('invalid' if invalid else 'unrelated','redirect','Could you rephrase that as an insurance question? I can help with coverage, exclusions or policy wording.')
    if x.upload:
        ctx=finish('document_question','pdf',ctx=dict(status='ready',message='',policies=[],resolved=raw,intent='document',clarification=False))
        ctx['is_follow_up']=previous.get('pdf',{}).get('id')==x.upload
        return ctx
    missing=orgs-d.active
    if missing or (state.get('missing_name') and not (orgs or product or x.policy or x.insurer or codes) and match(r'it\b|that|same|group|waiting|cover|benefit|premium|exclu|claim|pdf|upload|polic|how much|yes|health|life')):
        name=('Aditya Birla' if 'abhi' in missing else ', '.join(r['name'] for r in d.registry if r['id'] in missing)) if missing else state['missing_name']
        name=name or ('Acme Insurance' if 'acme insurance' in q else 'that insurer')
        if state.get('missing_name')==name:
            msg=f'I still need the {name} wording to check those details. Choose Attach PDF below and select the policy or benefits booklet. You can then ask me about a specific clause.'
        else:
            subject='group insurance' if match(r'\bgroup\b') else 'insurance'
            label=name if 'insurance' in name.lower() or name=='that insurer' else name+' '+subject
            msg=f'You’re asking about {label}. I don’t have verified wording for {name} in my library yet. Attach the policy PDF or benefits booklet and I can explain what’s covered, what’s excluded and any waiting periods, with page references.'
        c=finish('unsupported_insurer','redirect',msg,status='clarify')
        c['state']['missing_name']=name
        return c
    if not orgs and not codes and not x.policy and not x.insurer and not x.clause and not match('my |this |its |our |that |under |in the policy|compare'):
        concept=next((k for k in glossary if k in q),None)
        if concept and not match('what is the waiting period|for my policy') and (not confirmed or match('in general|what is health insurance|what is life insurance|generally|concept')) and match(r'what (is|are|does)|what s|define|meaning|explain|understand|means|tell me about|how does') and not match(r'how long|for pre existing|for ped|in .*plan'):
            return finish('concept','education',glossary[concept]+' The exact wording depends on the edition.')
    # An unresolved question can be resumed by a fragment. Never concatenate an
    # old request with an explicit new topic or a full independent question.
    continuation=bool(pending and (orgs or product or x.policy or match('optima|i mean|the first|the second')) and not match('^now |instead|^how |^what |^does |^explain |^compare'))
    if continuation:
        raw=pending['question']+' '+raw
        secondary.append('clarification_response')
    timing['classification']=d.elapsed(start)
    t=time.perf_counter()
    if not x.methods and not x.policy and not orgs and not product and not confirmed and not x.insurer and not x.category and not continuation and not match('compare|family health|health insurance and life insurance|for pre existing|ped waiting|pre existing disease waiting'):
        return finish('ambiguous','clarify','Which insurer or policy should I check? You can type the name or attach a PDF.',status='clarify',ask=True)
    if orgs=={'star'} and not x.policy and not product and not confirmed and match('waiting period') and not match('pre existing|disease|specific|initial') and not continuation and not x.methods:
        c=finish('ambiguous','clarify','Which Star Health product is on your schedule? I have Star Comprehensive here.',status='clarify',ask=True)
        c['choices']=[p for p in P if P[p]['insurer_id']=='star'];c['state']['candidates']=c['choices'];return c
    if not cfg.get('automatic',True) and not x.policy and not confirmed and not x.methods:return finish('ambiguous','clarify','Choose an edition in Filters or enable automatic matching.',status='clarify',ask=True)
    timing['context']=d.elapsed(t);t=time.perf_counter()
    base=confirmed if not switch and not orgs and not product and not x.category and not x.insurer else []
    if confirmed and match('compare.*(it|similar|this)'):base=confirmed
    if match('lic.*term insurance'):x=x.model_copy(update={'category':'term'});raw+=' death benefit payable'
    if greeting:raw=re.sub(r'(?i)^(hi+|hey|hello|good morning|good evening|namaste)[, !]+','',raw)
    if 'pre existing' in q and not match('waiting|wait|mean|defin'):raw+=' waiting period'
    if continuation:raw=raw.replace('my policy','the policy')
    if base and len(base)==1 and not match('compare') and not x.policy:x=x.model_copy(update={'policy':base[0]})
    timing['rewrite']=d.elapsed(t);t=time.perf_counter()
    ctx=d.resolve(x.model_copy(update={'question':raw}),dict(policies=base,topic=state.get('topic','') if base else ''))
    timing['metadata']=d.elapsed(t)
    if ctx['status']!='ready':
        unavailable=any(w in ctx['message'].lower() for w in ['unavailable','cannot verify','not verified','not in the active','unknown'])
        ctx['resolved']=raw
        return finish('unsupported_product' if unavailable else 'ambiguous','redirect' if unavailable else 'clarify',ctx=ctx,ask=not unavailable)
    if x.methods and x.pipeline=='intent':ctx['resolved']=x.question
    intent='comparison' if ctx['comparison'] else 'version' if match(r'edition|version|uin') else 'coverage' if match('cover') and ctx['intent']=='benefit' else ctx['intent']
    if follow:secondary.append('follow_up')
    if switch:secondary.append('topic_change')
    if ctx['clarification']:ctx['choices']=ctx['policies']
    return finish(intent,'compare' if ctx['comparison'] else 'policy',ctx=ctx,ask=ctx['clarification'])
